# mailer.py: sends one email of the outbox through Amazon SES, when HR presses Send. Nothing is sent by itself, and nothing anywhere but on the
# production server (HRM_ENV=production and HRM_MAIL_FROM): not from a developer's machine, the tests or the evals.
#   - never twice: the message is claimed in the database first, so two clicks (or two copies of the app) send it once, and the call to SES is
#     never repeated. A clear refusal frees the message. No clear answer (a timeout, a crash) keeps it as "may have been sent": HR decides.
#   - a password or welcome link that no longer works is not sent. Once sent, the link leaves the database.
#   - one person per email, plain text, no open or click tracking. The server's role gives access: there is no key. Nothing about an email is logged.
# Replies and bounces go to HRM_MAIL_REPLY_TO. No AI; boto3 is imported only when an email is sent.
import os
import re
import threading
import time

import db
import rate_limits

CLIENT = None                # tests put a fake SES client here
DAILY = rate_limits.Throttle("mail", 100, 86400)          # SES's sandbox allows 200 a day
WAIT = 60                    # seconds: longer than a call can take, so after it nobody is still sending
TABLES = ("outbox", "candidate_outbox")
_ADDRESS = re.compile(r"[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
_LINK = re.compile(r"(/(?:welcome|set-password)/)([A-Za-z0-9_-]+)")
_lock = threading.Lock()

NO_MESSAGE = "No such message."
ALREADY = "This message is already marked as sent."
SENDING = "This email is being sent right now. Look again in a minute."
UNCLEAR = "This email may have been sent: the email service did not answer clearly. Ask the person if they got it, then mark it as sent or send it again."
DEAD_LINK = "The link in this email no longer works (used, replaced or expired). Create a new one from the person's page."
LIMIT = "The app has sent its 100 emails for today. Copy this one, or send it tomorrow."
REFUSED = {
    "MessageRejected": "The email service refused this email. While the app is in its test period, it can only write to addresses checked beforehand. Copy the email instead.",
    "BadAddress": "The address doesn't look right. Correct it, or copy the email.",
}


def enabled():
    return db.production() and bool(os.environ.get("HRM_MAIL_FROM"))


def scrub(body):
    return _LINK.sub(r"\1[link removed after sending]", body)


def view(row):
    """What the Outbox page shows about sending: adds state and can_send, takes out the columns only this file uses."""
    row = dict(row)
    since, error = row.pop("sending_since"), row.pop("send_error")
    row.pop("provider_id", None)
    row["state"] = ("sent" if row["sent_at"] else "waiting" if since is None else "unclear" if error == "unknown" or time.time() - since > WAIT else "sending")
    row["can_send"] = enabled() and row["state"] in ("waiting", "unclear")
    row["problem"] = UNCLEAR if row["state"] == "unclear" else _reason(error) if error and row["state"] == "waiting" else None
    return row


def _reason(code):
    return REFUSED.get(code, f"The email service refused this email ({code}). Try again later, or copy it.")


def _dead_link(body):
    import accounts                # here, not at the top: they import outbox, which imports this file
    import welcome
    now = accounts._now(None)
    for path, token in _LINK.findall(body):
        state = welcome._state(welcome._link(token), now) if "welcome" in path else accounts._link_state(accounts._link(token), now)
        if state != "ready":
            return True
    return "[link removed after sending]" in body


def _client():
    global CLIENT
    with _lock:
        if CLIENT is None:
            import boto3
            from botocore.config import Config
            CLIENT = boto3.client("sesv2", config=Config(connect_timeout=3, read_timeout=10, retries={"total_max_attempts": 1, "mode": "standard"}))
        return CLIENT


def _call(to, subject, body):
    """(SES's number, None), or (None, why). 'unknown' when it may have left: never for a refusal, an unreachable server or a bad setting."""
    reply_to = os.environ.get("HRM_MAIL_REPLY_TO")
    more = {"ReplyToAddresses": [reply_to], "FeedbackForwardingEmailAddress": reply_to} if reply_to else {}
    try:
        client = _client()
    except Exception as e:
        return None, type(e).__name__
    try:
        done = client.send_email(FromEmailAddress=f"CognivexAI HR <{os.environ['HRM_MAIL_FROM']}>", Destination={"ToAddresses": [to]},
                                 Content={"Simple": {"Subject": {"Data": " ".join(subject.split()), "Charset": "UTF-8"},
                                                     "Body": {"Text": {"Data": body, "Charset": "UTF-8"}}}}, **more)
        return done["MessageId"], None
    except Exception as e:
        answer = getattr(e, "response", None) or {}
        status = (answer.get("ResponseMetadata") or {}).get("HTTPStatusCode") or 0
        if 400 <= status < 500:
            return None, str((answer.get("Error") or {}).get("Code") or status)
        if type(e).__name__ in ("ConnectTimeoutError", "EndpointConnectionError", "NoCredentialsError", "ParamValidationError", "NoRegionError"):
            return None, type(e).__name__          # nothing had left yet
        return None, "unknown"


def _claim(table, message_id, again):
    """(row, None) when this call, and no other, may send the message; (None, why not)."""
    conn = db.get_conn()
    try:
        with conn:
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ? FOR UPDATE", (message_id,)).fetchone()
            if row is None:
                return None, NO_MESSAGE
            state = view(row)["state"]
            if state == "sent":
                return None, ALREADY
            if state == "sending":
                return None, SENDING
            if state == "unclear" and not again:
                return None, UNCLEAR
            if _dead_link(row["body"]):
                return None, DEAD_LINK
            if not _ADDRESS.fullmatch(row["to_email"]):
                conn.execute(f"UPDATE {table} SET send_error = 'BadAddress' WHERE id = ?", (message_id,))
                return None, REFUSED["BadAddress"]
            if not DAILY.allow("all"):
                return None, LIMIT
            since = time.time()
            conn.execute(f"UPDATE {table} SET sending_since = ?, send_error = NULL WHERE id = ?", (since, message_id))
            return {**dict(row), "sending_since": since, "unclear": state == "unclear"}, None
    finally:
        conn.close()


def send(table, hr_id, message_id, again=False, note=None):
    """HR's Send. `note(conn, row)` is saved with "sent". Who may call is checked by the caller (outbox.py, interviews.py)."""
    assert table in TABLES
    if not enabled():
        return {"error": "The app doesn't send email here. Copy the email and send it from your own mailbox."}
    row, problem = _claim(table, message_id, again)
    if problem:
        return {"error": problem}
    provider_id, why = _call(row["to_email"], row["subject"], row["body"])
    conn = db.get_conn()
    try:
        with conn:
            if provider_id:
                done = conn.execute(f"""UPDATE {table} SET sent_at = now_text(), sent_by = ?, sent_how = 'app', provider_id = ?, body = ?, sending_since = NULL,
                                        send_error = NULL WHERE id = ? AND sent_at IS NULL""", (hr_id, provider_id, scrub(row["body"]), message_id)).rowcount
                if done and note:
                    note(conn, row)
            elif why == "unknown" or row["unclear"]:          # a second try that is refused does not say the first one did not arrive
                conn.execute(f"UPDATE {table} SET send_error = 'unknown' WHERE id = ? AND sending_since = ?", (message_id, row["sending_since"]))
            else:
                conn.execute(f"UPDATE {table} SET sending_since = NULL, send_error = ? WHERE id = ? AND sending_since = ?", (why, message_id, row["sending_since"]))
    finally:
        conn.close()
    if provider_id:
        return {"success": True, "id": message_id}
    return {"error": UNCLEAR if why == "unknown" else _reason(why) + (" The first try may still have arrived." if row["unclear"] else "")}


def mark_by_hand(table, hr_id, message_id, note=None):
    """HR copied the email and sent it, or knows that an unclear one arrived."""
    assert table in TABLES
    conn = db.get_conn()
    try:
        with conn:
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ? FOR UPDATE", (message_id,)).fetchone()
            if row is None:
                return {"error": NO_MESSAGE}
            state = view(row)["state"]
            if state in ("sent", "sending"):
                return {"error": ALREADY if state == "sent" else SENDING}
            conn.execute(f"UPDATE {table} SET sent_at = now_text(), sent_by = ?, sent_how = 'hand', body = ?, sending_since = NULL, send_error = NULL WHERE id = ?",
                         (hr_id, scrub(row["body"]), message_id))
            if note:
                note(conn, row)
    finally:
        conn.close()
    return {"success": True, "id": message_id}
