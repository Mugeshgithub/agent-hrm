# approval_balance.py: the balance around an approval is said by the app, not by the model.
# Real, issue #87, 5 of 10 replies on 29 Nov 2026: "Her balance will be 6.5 days once the leave is taken". The days are taken when the request is
# approved, so that is wrong whenever it is said. So, in code, after the reply:
#   - a decision was saved in this turn: sentences giving the approved person's balance, or saying the days come off later, are taken out, and one
#     line gives the balance as it is now, from decide_leave's own result;
#   - the approval is on the card and waits for Confirm: only the sentences saying the days come off later are taken out, and one line says what
#     Confirm will do. The message after Confirm gives the balance too (confirm_batch.py).
# A sentence about somebody else's balance is kept. No AI and no third-party package, so it is unit-tested in CI.
import json
import re

KINDS = {"casual": ("casual", "congés casual"), "sick": ("sick", "congés maladie"), "paid": ("paid", "congés payés")}
_FRENCH = re.compile(r"\b(?:approuve[rz]?|accepte[rz]?|valide[rz]?|demande|cong[ée]s?|la|le|les|des|du|peux-tu|pouvez-vous|je)\b|\bd['’]", re.I)
_ENGLISH = re.compile(r"\b(?:approve|accept|please|request|leave|the|can|you|yes|pending)\b", re.I)

_BALANCE = re.compile(r"\b(?:balance|solde)\b|\b(?:days?|jours?)\s+(?:left|remaining|restants?)\b"
    r"|\b(?:has|have|had)\s+(?:\w+\s+){0,2}\d+(?:[.,]\d+)?\s+(?:\w+\s+){0,2}days?\b"                      # she will have 6.5 paid days
    r"|\bleav(?:es?|ing)\s+(?!of\b|for\b)(?:\w+\s+){0,2}\d+(?:[.,]\d+)?\s+(?:\w+\s+){0,2}days?\b"         # leaving her with 6.5 days
    r"|\bdeduct(?:ed|s)?\b|\bdays?\b[^.\n]{0,30}\b(?:taken (?:from|off)|come off)\b", re.I)
# the days come off later: "once the leave is taken", "will drop to", "will be 6.5 days", "après son congé"
_LATER = re.compile(
    r"\b(?:once|when|after|until)\b[^.\n]{0,30}\b(?:leave|time off|days?|it|they)\b[^.\n]{0,12}\b(?:is|are|has been|have been|starts?|begins?|ends?)\b"
    r"|\bafter (?:the|this|that|her|his|their) (?:\w+ ){0,2}(?:leave|time off|days)\b"
    r"|\b(?:will|would|going to)\b[^.\n]{0,25}\b(?:drop|fall|go|decrease|reduce[d]?|deducted|taken|left|remain|have|leave|be)\b"
    r"|\b(?:sera|seront|passera|baissera|diminuera|restera|aura)\b|\b(?:après|apres|une fois|lorsque)\b[^.\n]{0,30}\bcong[ée]s?\b", re.I)
_APPROVED = re.compile(r"\b(?:approved?|accepted|done|saved|approuv\w*|valid[ée]\w*|accept[ée]\w*)\b", re.I)
_FIGURE = re.compile(r"\d+(?:[.,]\d+)?")
_SPLIT = re.compile(r"(?<!\b\d\.)(?<=[.!?])\s+")


def _days(n, french=False):
    n = int(n) if float(n) == int(n) else n
    said = str(n).replace(".", ",") if french else str(n)
    return f"{said} {'jour' if french else 'day'}{'' if abs(n) < 2 and french or n == 1 else 's'}"


def now_line(name, kind, balance, french=False):
    if french:
        return f"Solde de {KINDS[kind][1]} maintenant ({name}) : {_days(balance, True)}."
    return f"{name}'s {KINDS[kind][0]} leave balance is now {_days(balance)}."


def on_confirm_line(name, kind, balance, french=False):
    if french:
        return f"Après Confirm, solde de {KINDS[kind][1]} ({name}) : {_days(balance, True)}."
    return f"When you press Confirm, {name}'s {KINDS[kind][0]} leave balance becomes {_days(balance)}."


def is_french(text):
    return len(_FRENCH.findall(str(text or ""))) > len(_ENGLISH.findall(str(text or "")))


def saved(turn_sources):
    """The approvals decide_leave saved in this turn, from its own results; the last balance per person and kind of leave."""
    found = {}
    for source in turn_sources:
        try:
            r = json.loads(source)
        except (TypeError, ValueError):
            continue
        if isinstance(r, dict) and r.get("success") and r.get("status") == "approved" and r.get("employee_name") and "employee_new_balance" in r:
            key = (r["employee_name"], r["leave_type"])
            before = found.get(key, {}).get("days", 0)
            found[key] = {"name": r["employee_name"], "kind": r["leave_type"], "days": before + r["days"], "balance": r["employee_new_balance"]}
    return list(found.values())


def waiting(requests):
    """The same for approvals waiting on the card. `requests`: [{employee_name, leave_type, days, balance (now)}], in the card's order."""
    found = {}
    for r in requests:
        if r["leave_type"] not in KINDS:
            continue                                          # a floating holiday has no balance
        seen = found.setdefault((r["employee_name"], r["leave_type"]),
                                {"name": r["employee_name"], "kind": r["leave_type"], "days": 0, "balance": r["balance"]})
        seen["days"] = round(seen["days"] + r["days"], 2)
        seen["balance"] = round(seen["balance"] - r["days"], 2)
    return list(found.values())


def _about_another(sentence, approvals):
    firsts = {a["name"].split()[0] for a in approvals}
    if any(re.search(rf"\b{re.escape(f)}\b", sentence) for f in firsts):
        return False
    return bool(re.search(r"\b[A-ZÀ-Ý][\w-]+(?:['’]s\b| has\b| have\b| a\b)", re.sub(r"^\W*(?:She|He|They|That|This|It|The|Elle|Il|Her|His|Their)\b", "", sentence)))


def _wrong(sentence, approvals, done):
    if _about_another(sentence, approvals) or not _FIGURE.search(sentence):
        return False
    if _BALANCE.search(sentence) and _LATER.search(sentence):
        return True
    if not done or not _BALANCE.search(sentence):
        return False
    known = {float(v) for a in approvals for v in (a["balance"], a["balance"] + a["days"])}
    return any(float(f.replace(",", ".")) in known for f in _FIGURE.findall(sentence))


def finish(reply, user_text, approvals, done):
    """(the reply with the app's balance lines, how many of the model's sentences were taken out). `done`: the approvals are saved; else they
    wait on the card."""
    if not approvals:
        return reply, 0
    french, removed, lines = is_french(user_text), 0, []
    for line in str(reply or "").split("\n"):
        kept = []
        for sentence in _SPLIT.split(line):
            if _wrong(sentence, approvals, done):
                removed += 1
            else:
                kept.append(sentence)
        if kept or not line.strip():
            lines.append(" ".join(kept))
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    said = [(now_line if done else on_confirm_line)(a["name"], a["kind"], a["balance"], french) for a in approvals]
    if done and not _APPROVED.search(text):                   # the sentence taken out was the one saying it is approved
        names = ", ".join(dict.fromkeys(a["name"] for a in approvals))
        text = f"{text}\n\n{'Approuvé' if french else 'Approved'} : {names}.".strip() if french else f"{text}\n\nApproved: {names}.".strip()
    elif not text:
        text = "Vérifiez la carte, puis appuyez sur Confirm." if french else "Please check the card, then press Confirm."
    return f"{text}\n\n" + "\n".join(said), removed
