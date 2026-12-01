# outbox.py: the emails to staff and new hires. Each one waits here until HR reads it and presses Send (mailer.py, on the production server
# only), or copies it and marks it as sent. A message that carries a welcome link or a sign-in link is scrubbed of the link once it is
# marked as sent, so the database stops holding a working link. Only HR can see or change the outbox.
import db
import mailer
import onboarding


def queue(conn, emp_id, to_email, subject, body, kind, created_by):
    # called inside the caller's transaction (the link and its email are saved together)
    return conn.execute("""INSERT INTO outbox (emp_id, to_email, subject, body, kind, created_by)
                           VALUES (?, ?, ?, ?, ?, ?)""", (emp_id, to_email, subject, body, kind, created_by)).lastrowid


def scrub_links(conn, emp_id):
    # a cancelled hire: no email of theirs keeps a working link
    for row in conn.execute("SELECT id, body FROM outbox WHERE emp_id = ?", (emp_id,)).fetchall():
        conn.execute("UPDATE outbox SET body = ? WHERE id = ?",
                     (mailer.scrub(row["body"]), row["id"]))


def messages(hr_id, unsent_only=False, limit=100):
    if not onboarding.is_hr(hr_id):
        return {"error": "Only HR can see the outbox."}
    where = "WHERE o.sent_at IS NULL" if unsent_only else ""
    conn = db.get_conn()
    rows = conn.execute(f"""SELECT o.id, o.emp_id, e.name AS employee_name, o.to_email, r.name AS to_name, o.subject, o.body, o.kind,
                                   o.created_at, o.sent_at, o.sent_how, o.sending_since, o.send_error, s.name AS sent_by_name
                            FROM outbox o JOIN employees e ON e.id = o.emp_id
                            LEFT JOIN employees r ON lower(r.email) = lower(o.to_email)
                            LEFT JOIN employees s ON s.id = o.sent_by
                            {where} ORDER BY o.id DESC LIMIT ?""", (limit,)).fetchall()
    conn.close()
    return [mailer.view(r) for r in rows]


def _note(hr_id, how):
    return lambda conn, row: onboarding._log(conn, row["emp_id"], hr_id, "outbox", None, f"{'sent' if how == 'Sent by the app' else 'marked as sent'}: {row['subject']}", how)


def mark_sent(hr_id, message_id):
    if not onboarding.is_hr(hr_id):
        return {"error": "Only HR can change the outbox."}
    return mailer.mark_by_hand("outbox", hr_id, message_id, _note(hr_id, "Copied and sent by HR"))


def send(hr_id, message_id, again=False):
    if not onboarding.is_hr(hr_id):
        return {"error": "Only HR can send an email."}
    return mailer.send("outbox", hr_id, message_id, again, _note(hr_id, "Sent by the app"))
