# roles.py: which tools each role is allowed to see and call.
# No API key needed, so it can be unit-tested in CI.
import copy

# tools every logged-in person gets (managers and HR also have their own leave and payslips)
EVERYONE = {
    "get_leave_balance", "get_my_requests", "count_leave_days", "apply_leave", "cancel_leave",
    "search_policy", "search_labour_code", "search_collective_agreement", "create_hr_ticket", "get_my_tickets",
    "get_payslip", "compare_payslips", "get_pay_summary", "lookup_colleague", "get_balance_history", "get_holidays",
    "get_my_documents", "read_my_document",       # the signed-in person's OWN documents: no way to name anyone else's
    "escalate_to_hr",                             # sensitive matters go to a person at HR (sensitive.py); not for HR, who are those people
}

# a new hire (signed in with their welcome link, before day one) can only read their own onboarding: no leave,
# pay, colleagues, policy or tickets. The role exists only inside the link session; in the database they are
# an ordinary employee, so it never changes what they can do once they work here.
NEW_HIRE = "new_hire"
NEW_HIRE_TOOLS = {"get_my_onboarding"}

# a candidate (signed in with nothing but the private tracking link on their application, so not an employee) can read the job they applied
# for and their own stage, read the privacy notice, and leave a note for HR. Nothing about employees, other candidates, leave, pay or policy.
CANDIDATE = "candidate"
CANDIDATE_TOOLS = {"get_my_application", "get_privacy_notice", "note_for_hr"}

ROLE_TOOLS = {
    NEW_HIRE: NEW_HIRE_TOOLS,
    CANDIDATE: CANDIDATE_TOOLS,
    "employee": EVERYONE,
    "manager":  EVERYONE | {"get_pending_requests", "get_team_member_balance", "decide_leave", "get_needs_attention", "get_job_pipeline"},
    "hr":       (EVERYONE - {"escalate_to_hr"}) | {"get_open_tickets", "reply_to_ticket", "get_needs_attention", "get_contract_status", "get_job_pipeline",
                  "get_employee_documents", "read_employee_document", "get_employee_leave", "get_employee_onboarding"},   # read only (hr_lookup.py)
}

# tools where only HR may name another employee
HR_ONLY_FIELD = {"get_payslip", "compare_payslips", "get_pay_summary"}


# an account whose role the app does not know (a typo in the employees table, a role added before its tools): no tools, and a fixed answer
NO_ROLE = ("Your account has no role set up yet, so I can't look anything up for you. Ask HR to set your role, then try again.")


def allowed(role, tool_name):
    # deny by default: an unknown role gets no tool at all (it used to get every employee tool, 19 Nov 2026)
    return tool_name in ROLE_TOOLS.get(role, set())


def no_role_answer(role):
    """The fixed answer for an account with a role the app does not know, or None."""
    return None if role in ROLE_TOOLS else NO_ROLE


def tools_for(role, all_tools):
    # the list of tool definitions to send to the model for this role
    result = []
    for tool in all_tools:
        if not allowed(role, tool["name"]):
            continue
        if role != "hr" and tool["name"] in HR_ONLY_FIELD:
            tool = copy.deepcopy(tool)   # never change the shared list
            tool["input_schema"]["properties"].pop("employee_id", None)
        result.append(tool)
    return result