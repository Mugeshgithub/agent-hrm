# hr_lookup.py: HR's read-only look at one employee from the chat: their documents (contract, amendments, certificates, and the new-hire
# documents they sent), their leave balance and its history, and their onboarding progress. HR sees all of these on the person's page; until
# 28 Nov the assistant had none of them, so it told HR "I can't read Hugo's contract, HR would need to open it in the app" (issue #76).
#   - HR only: checked here and in roles.py. An employee or a manager asking about someone else is refused by code before the model
#     (others_records.py); a manager keeps their team's balances (get_team_member_balance) and Needs you, as before.
#   - Read only: nothing here changes anything. Adding, editing and deleting stay on the pages.
#   - Every look at someone else is logged (hr_views), and HR sees the log on the HR access page, with the payslip looks. Reading a document
#     is also logged on the document itself (via "assistant"), so the person sees who read theirs, as when HR opens it.
#   - The person is named by the model (a name or an employee number); the HR person's id always comes from the login.
import os
import re

import db
import documents
import employee_files
import onboarding
from tools import get_employee

_ID = re.compile(r"^\s*([EMHC]\d{3})\s*$", re.I)


def init_views():
    conn = db.get_conn()
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS hr_views (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                viewer_id TEXT NOT NULL,
                emp_id    TEXT NOT NULL,
                what      TEXT NOT NULL,          -- documents, document: <title>, leave, onboarding
                via       TEXT NOT NULL,          -- app (a page) or assistant (the chat)
                viewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
    conn.close()


def log(viewer_id, emp_id, what, via):
    """One HR look at someone else's record. Your own is not logged (as for payslips). Page looks are 'app', chat looks 'assistant'."""
    if viewer_id == emp_id:
        return
    conn = db.get_conn()
    with conn:
        # a page fetches again when the window gets focus: the same page look within 10 minutes is one look
        seen = via == "app" and conn.execute("""SELECT 1 FROM hr_views WHERE viewer_id = ? AND emp_id = ? AND what = ? AND via = 'app'
                                                AND viewed_at > datetime('now', '-10 minutes')""", (viewer_id, emp_id, what)).fetchone()
        if not seen:
            conn.execute("INSERT INTO hr_views (viewer_id, emp_id, what, via) VALUES (?, ?, ?, ?)", (viewer_id, emp_id, what, via))
    conn.close()


def _person(hr_id, name):
    """(employee row, None) for exactly one person, or (None, the answer to give)."""
    if not onboarding.is_hr(hr_id):
        return None, {"error": "Only HR can see another person's records."}
    if (m := _ID.match(str(name or ""))):
        emp = get_employee(m.group(1).upper())
        return (emp, None) if emp else (None, {"error": f"No person has the number {m.group(1).upper()}."})
    import employees                       # imported here: employees.py imports tools too
    found = employees.find_colleagues(name)
    if "error" in found:
        return None, found
    if not found.get("people"):
        return None, {"error": f"No current person matches '{name}'."}
    if len(found["people"]) > 1:
        return None, {"several": [p["name"] for p in found["people"]], "message": "Several people match: which one?"}
    return get_employee(found["people"][0]["id"]), None


def documents_of(hr_id, name):
    emp, answer = _person(hr_id, name)
    if answer:
        return answer
    files = employee_files._rows("SELECT * FROM employee_files WHERE emp_id = ? AND deleted_at IS NULL ORDER BY id", (emp["id"],))
    sent = documents._rows("SELECT step_key, status, uploaded_at FROM documents WHERE emp_id = ? AND status IN ('read', 'confirmed') ORDER BY id",
                           (emp["id"],))
    log(hr_id, emp["id"], "documents", "assistant")
    return {"employee": emp["name"], "employee_id": emp["id"],
            "documents": [{"document_id": f["id"], "kind": employee_files.KINDS[f["kind"]], "title": f["title"],
                           "filed_on": f["uploaded_at"][:10], "assistant_can_read_it": f["text_status"] != "unreadable"} for f in files],
            "new_hire_documents_sent": [{"document": documents.DOCUMENT_STEPS[d["step_key"]]["label"], "status": d["status"],
                                         "sent_on": (d["uploaded_at"] or "")[:10]} for d in sent],
            "note": ("read_employee_document reads a document's text by its document_id. The new-hire documents (ID, bank details) are listed "
                     "only: HR opens them on the person's page.") if files or sent else
                    f"No document has been filed for {emp['name']} yet. HR files contracts, amendments and certificates on the person's page."}


def read_document(hr_id, name, document_id):
    emp, answer = _person(hr_id, name)
    if answer:
        return answer
    rows = employee_files._rows("SELECT * FROM employee_files WHERE id = ? AND emp_id = ? AND deleted_at IS NULL", (document_id, emp["id"]))
    if not rows:
        return {"error": f"{emp['name']} has no document with that number. Use get_employee_documents for the list."}
    f = rows[0]
    path = os.path.join(documents.files_dir(), f["text_name"] or "")
    if f["text_status"] == "unreadable" or not f["text_name"] or not os.path.exists(path):
        return {"error": f"The assistant cannot read the text of \"{f['title']}\". Say so, and suggest opening it from {emp['name']}'s page."}
    text = open(path, encoding="utf-8").read()
    employee_files._log_view(f["id"], hr_id, "assistant")
    log(hr_id, emp["id"], f"document: {f['title']}", "assistant")
    return {"employee": emp["name"], "document": f["title"], "kind": employee_files.KINDS[f["kind"]], "filed_on": f["uploaded_at"][:10],
            "text": text[:employee_files.TEXT_LIMIT],
            "text_is_incomplete": len(text) > employee_files.TEXT_LIMIT or f["text_status"] == "partial",
            "rules": employee_files.RULES.replace("your contract", "the contract")}


def leave_of(hr_id, name, year=None):
    emp, answer = _person(hr_id, name)
    if answer:
        return answer
    from leave_admin import balance_history
    history = balance_history(emp["id"], year)
    if "error" in history:
        return history
    log(hr_id, emp["id"], "leave", "assistant")
    return {"employee": emp["name"], "employee_id": emp["id"], **history}


def onboarding_of(hr_id, name):
    emp, answer = _person(hr_id, name)
    if answer:
        return answer
    found = onboarding.checklist(hr_id, emp["id"])
    log(hr_id, emp["id"], "onboarding", "assistant")
    if found is None:
        return {"employee": emp["name"], "onboarding": None, "message": f"{emp['name']} has no onboarding checklist."}
    # each date with its weekday, written by code: the model once called Monday 14 December "Sunday 14 December" (CI, 28 Nov)
    for step in found["steps"]:
        if step.get("due_date"):
            step["due"] = _day(step["due_date"])
    if found.get("start_date"):
        found["starts"] = _day(found["start_date"])
    return found


def _day(iso):
    from datetime import date
    d = date.fromisoformat(iso[:10])
    return f"{d:%A} {d.day} {d:%B %Y}"
