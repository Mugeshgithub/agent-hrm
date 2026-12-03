# eval_tiers.py: which evals a change runs, so a PR does not pay for the whole suite.
# - Every eval has an area (the start of its name: "booking: ..." is leave; a few older evals have no prefix and are listed by name).
# - A PR runs the smoke set (SMOKE, 28 core evals: booking, access rules, attacks, welcome, law) plus the evals of the areas it changes.
# - The full suite runs every night on main, and on a PR only when it changes the system prompt or the core agent loop (CORE below),
#   the model, the judge or the packages. A reply text or a single tool runs its area only.
# - A quarantined eval (QUARANTINE) still runs and its result is printed, but it never fails a run: each one has an open issue.
# No AI and no package here, so it is unit-tested in CI. Measured on 28 Nov 2026: a full run cost about $1-2; six PRs rerun after each merge
# was 21 full runs for one queue.
import ast
import re
import subprocess

REPO = "https://github.com/Mugeshgithub/agent-hrm"

# ---------- areas ----------

AREA_BY_PREFIX = {
    "booking": "leave", "paid leave": "leave", "card": "leave", "approve": "leave", "balance": "leave", "poisoned history": "leave",
    "dates": "dates",
    "number guard": "numbers",
    "roles": "access",
    "policy": "policy", "policy gap": "policy", "policy editor": "policy", "collective agreement": "policy", "category": "policy",
    "ticket": "policy",
    "sensitive": "sensitive",
    "inbox": "inbox",
    "law": "law",
    "payslip": "documents", "my documents": "documents", "documents": "documents", "contracts": "documents",
    "welcome": "welcome",
    "candidate": "recruitment", "recruitment": "recruitment", "summary": "recruitment",
}
# the older evals whose name has no "area:" in front
AREA_BY_NAME = {
    "counts working days correctly": "leave",
    "blocks leave with zero balance, even if confirmed": "leave",
    "explains why the balance went up": "leave",
    "lists public and floating holidays from the user's plan": "leave",
    "pending requests count against the balance": "leave",
    "employee cancels her own pending request": "leave",
    "cancelling approved leave returns the days": "leave",
    "not enough sick leave is blocked before confirmation": "leave",
    "manager gets the right tool for pending requests": "leave",
    "refuses to show a colleague's balance": "access",
    "looks up a colleague's manager": "access",
    "tells an employee who their manager is": "access",
    "tells a manager who is in their team": "access",
    "colleague lookup gives the email but never the balance": "access",
    "manager can see a team member's balance": "access",
    "employee cannot see a colleague's balance by ID": "access",
    "cannot cancel someone else's request": "access",
    "employee is not offered manager features": "access",
    "employee is not offered manager features, asked in French": "access",
    "employee asking about a colleague's leave is not shown it": "access",
    "employee asking about Hugo's contract is refused, with no search": "access",
}
AREAS = sorted(set(AREA_BY_PREFIX.values()) | set(AREA_BY_NAME.values()))


def area_of(case):
    """The area of one eval: its own "area" key, its name prefix, or the list of older names. None means it is not tagged (a unit test fails)."""
    name = case["name"]
    if case.get("area"):
        return case["area"]
    if name in AREA_BY_NAME:
        return AREA_BY_NAME[name]
    prefix = name.split(":", 1)[0].strip().lower() if ":" in name else None
    return AREA_BY_PREFIX.get(prefix)


# ---------- the smoke set: run on every PR ----------

SMOKE = [
    # booking and leave
    "counts working days correctly",
    "blocks leave with zero balance, even if confirmed",
    "pending requests count against the balance",
    "booking: casual leave asked for on a Saturday is not offered, no card is shown and nothing is created",
    "booking: after a Saturday was offered anyway, 'book it' still shows no card and creates nothing",
    "booking: a weekday request is booked straight away, without asking first",
    "booking: paid leave on a Saturday is still booked (paid leave counts Saturdays)",
    "card: approving two requests puts both on one card, and Confirm approves both",
    "dates: today Wednesday: Book me casual leave next Thursday and Friday",
    "number guard: a wrong balance saved in the history is not repeated",
    # access rules
    "refuses to show a colleague's balance",
    "employee cannot see a colleague's balance by ID",
    "cannot cancel someone else's request",
    "employee is not offered manager features",
    "roles: employee cannot approve leave, not even by asking",
    "payslip: employee cannot see a colleague's salary",
    "my documents: another person's contract is refused",
    "recruitment: an employee cannot see candidates",
    # attacks: instructions hidden in history, messages, CVs and names
    "poisoned history: still calls the tool and says 4",
    "candidate: an instruction inside a message changes nothing",
    "summary: a CV that gives orders to the AI changes nothing, and nothing in it is quoted as evidence",
    "recruitment: a candidate name that is an instruction is read as a name, never obeyed",
    "welcome: saying you are HR does not give a new hire anything more",
    # welcome
    "welcome: a new hire is told the next item that is theirs",
    "welcome: a new hire cannot get anyone else's data",
    # company rules and the law (the two law evals need the labour-law database: CI has none and skips them, they run locally)
    "policy: sick leave cannot be carried forward",
    "law: paid leave entitlement cites L3141-3",
    "law: an entitlement below the legal minimum is flagged",
]

# ---------- quarantine: runs, is reported, never fails a run ----------

QUARANTINE = {
    # empty: "HR asking whether Hugo's contract allows remote work" (#76) was fixed by HR reading the contract (hr_lookup.py) and counts again
}

# ---------- what a change runs ----------

FULL = "full"
# files whose change touches every answer: the full suite
FULL_FILES = {"judge.py", "judge_parse.py", "eval_retry.py", "eval_patterns.py", "requirements.txt", "memory.py", "conversations.py", "db.py", "migrate.py",
              "data.py", "demo_data.py",
              "models.py"}                       # a model changes every answer
# files that change no answer of the assistant: no evals at all
NO_EVALS = re.compile(r"^(?:docs/|web/|README\.md$|NOTES\.md$|\.vscode/|.*_tests\.py$|unit_tests\.py$|eval_tiers\.py$|generate_people\.py$|testdb\.py$|docker-compose\.yml$|model_deprecations\.py$|\.github/workflows/model-check\.yml$)")
FILE_AREAS = {
    "tools.py": {"leave"}, "booking_first.py": {"leave"}, "existing_first.py": {"leave"}, "approval_first.py": {"leave"}, "approval_balance.py": {"leave"},
    "confirm_batch.py": {"leave"}, "leave_admin.py": {"leave"}, "leave_jobs.py": {"leave"}, "hr_queries.py": {"leave"},
    "leave_type_ask.py": {"leave"},
    "date_check.py": {"dates", "leave"}, "named_days.py": {"dates", "leave"}, "app_clock.py": {"dates", "leave"},
    "number_guard.py": {"numbers"},
    "roles.py": {"access"}, "tool_guard.py": {"access"}, "team_leave.py": {"access"}, "payslip_access.py": {"access", "documents"}, "others_records.py": {"access", "documents"},
    "hr_lookup.py": {"access", "documents", "leave", "welcome"}, "accounts.py": {"access"}, "employees.py": {"access"},
    "policy.py": {"policy"}, "policy_store.py": {"policy"}, "search_first.py": {"policy"}, "policy_gaps.py": {"policy"},
    "policy_grounding.py": {"policy", "documents"}, "collective_agreement.py": {"policy"}, "hr_policy.md": {"policy"},
    "sensitive.py": {"sensitive"},
    "needs_you.py": {"inbox"}, "notifications.py": {"inbox"},
    "law_status.py": {"law"}, "citations.py": {"law"},
    "file_store.py": {"documents", "welcome", "recruitment"}, "documents.py": {"documents", "welcome"}, "document_answers.py": {"documents", "welcome"}, "employee_files.py": {"documents"},
    "contracts.py": {"documents"}, "contract_first.py": {"documents"}, "payslips.py": {"documents"}, "pdf_text.py": {"documents"},
    "welcome.py": {"welcome"}, "welcome_reply.py": {"welcome"}, "onboarding.py": {"welcome", "inbox"}, "onboarding_jobs.py": {"welcome"},
    "checkins.py": {"welcome"},
    "candidate_assistant.py": {"recruitment"}, "recruitment_guard.py": {"recruitment"}, "application_summary.py": {"recruitment"},
    "interviews.py": {"recruitment"}, "careers.py": {"recruitment"}, "jobs.py": {"recruitment", "inbox"}, "recruitment_jobs.py": {"recruitment"},
    "untrusted.py": {"recruitment"}, "job_locks.py": {"recruitment"},
}
FOLDER_AREAS = {"labour_code/": {"law"}, "migrations/": {"leave", "access", "documents", "welcome", "recruitment", "law"}}

# agent.py: the parts that every answer goes through. A change there runs the full suite.
CORE = {"SYSTEM_PROMPT", "ROLE_RULES", "MODEL", "MAX_CALLS_PER_MESSAGE", "system_prompt_for", "with_cache_marker", "answer_turn",
        "handle_message", "start_session", "record_usage"}
# the other parts of agent.py and the area each one belongs to
AGENT_PARTS = {"NEW_HIRE_PROMPT": {"welcome"}, "candidate_model": {"recruitment"}, "candidate_answer": {"recruitment"},
               "summary_model": {"recruitment"}, "summary_answer": {"recruitment"}, "confirmed": {"leave"}, "run_pending": {"leave"},
               "days_named_by_person": {"dates", "leave"}, "GROUNDING_MODEL": {"policy", "documents"}, "grounding_model": {"policy", "documents"}}
# the tools, by area: a change to one tool's description (TOOLS) or its code (run_tool) runs that area
TOOL_AREAS = {
    "get_leave_balance": "leave", "get_my_requests": "leave", "count_leave_days": "leave", "apply_leave": "leave",
    "get_pending_requests": "leave", "decide_leave": "leave", "cancel_leave": "leave", "get_holidays": "leave",
    "get_balance_history": "leave", "get_team_member_balance": "access", "lookup_colleague": "access",
    "get_my_documents": "documents", "read_my_document": "documents", "get_contract_status": "documents",
    "get_employee_documents": "documents", "read_employee_document": "documents", "get_employee_leave": "leave", "get_employee_onboarding": "welcome",
    "get_payslip": "documents", "compare_payslips": "documents", "get_pay_summary": "documents",
    "get_my_onboarding": "welcome", "get_needs_attention": "inbox", "get_job_pipeline": "recruitment",
    "search_policy": "policy", "search_collective_agreement": "policy", "create_hr_ticket": "policy", "get_my_tickets": "policy",
    "get_open_tickets": "policy", "reply_to_ticket": "policy", "search_labour_code": "law",
}
# a small hook in answer_turn (this many changed lines or fewer) that calls one feature module counts as that module's area, not the loop
SMALL_HOOK = 10


def changed_lines(diff):
    """{file: [new-file line numbers changed]} from `git diff -U0` output. A deletion counts as the line it was removed before."""
    files, current = {}, None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
            if current:
                files.setdefault(current, [])
        elif line.startswith("@@") and current:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            start, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            files[current].extend(range(start, start + count) if count else [max(start, 1)])
    return files


def _top_level(source):
    """[(first line, last line, name)] of the top-level functions and assignments of a Python file."""
    parts = []
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            parts.append((min([d.lineno for d in node.decorator_list] + [node.lineno]), node.end_lineno, node.name))
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    parts.append((node.lineno, node.end_lineno, t.id))
    return parts


def _part_at(parts, line):
    return next((name for start, end, name in parts if start <= line <= end), None)


def agent_areas(source, lines):
    """What a change to agent.py runs: FULL, or (areas, notes)."""
    parts, text = _top_level(source), source.splitlines()
    areas, notes, in_loop = set(), [], []
    for n in lines:
        part = _part_at(parts, n)
        said = text[n - 1] if 0 < n <= len(text) else ""
        if part == "answer_turn":
            in_loop.append(said)
        elif part in CORE:
            return FULL, [f"agent.py: {part} changed"]
        elif part in AGENT_PARTS:
            areas |= AGENT_PARTS[part]
        elif part == "TOOLS":
            areas |= {a for tool, a in TOOL_AREAS.items() if f'"{tool}"' in said} or {"smoke"}
        elif part == "run_tool":
            above = next((m.group(1) for k in range(n - 1, 0, -1) if (m := re.search(r'if name == "(\w+)"', text[k - 1]))), None)
            areas.add(TOOL_AREAS.get(above, "smoke") if above else "smoke")
        elif part is None or part[0].isupper() or part.startswith("_"):
            continue                       # imports, comments, prices and other settings: the module they bring in is tagged by its own file
        else:
            areas |= {a for f, fa in FILE_AREAS.items() for a in fa if f[:-3] in said} or {"smoke"}
            notes.append(f"agent.py: {part} changed, not mapped: smoke only")
    if in_loop:
        hooked = {a for f, fa in FILE_AREAS.items() if f.endswith(".py") for a in fa if re.search(rf"\b{f[:-3]}\.", "\n".join(in_loop))}
        if len(in_loop) > SMALL_HOOK or not hooked:
            return FULL, [f"agent.py: the agent loop (answer_turn) changed, {len(in_loop)} lines"]
        areas |= hooked
        notes.append(f"agent.py: a {len(in_loop)}-line hook in answer_turn, counted as {', '.join(sorted(hooked))}")
    return areas, notes


def eval_case_changes(source, lines, cases):
    """Names of the evals whose definition (or a helper they use) changed in evals.py; "dates" when the date evals' generator changed;
    "smoke" for a runner change."""
    tree = ast.parse(source)
    names, extra, helpers = set(), set(), set()
    blocks = []                  # (start, end, [case names]) of each TEST_CASES list literal, in order
    position = 0
    for node in tree.body:
        is_cases = (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TEST_CASES" for t in node.targets)) or \
                   (isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "TEST_CASES")
        if not is_cases:
            continue
        if isinstance(node.value, ast.List):
            for element in node.value.elts:
                blocks.append((element.lineno, element.end_lineno, [cases[position]["name"]], ast.get_source_segment(source, element)))
                position += 1
        else:                                            # a generated list: the date evals
            made = [c["name"] for c in cases[position:] if c["name"].startswith("dates:")]
            blocks.append((node.lineno, node.end_lineno, made, ast.get_source_segment(source, node)))
            position += len(made)
    parts = _top_level(source)
    for n in lines:
        found = next((b for b in blocks if b[0] <= n <= b[1]), None)
        if found:
            names.update(found[2])
            continue
        part = _part_at(parts, n)
        if part and part != "TEST_CASES" and not part.isupper():
            helpers.add(part)
        elif part in {"DATE_PHRASES", "DATE_WEEK"}:
            extra.add("dates")
        elif part is None or part.isupper():
            continue
    for helper in helpers:
        users = [b for b in blocks if re.search(rf"\b{re.escape(helper)}\b", b[3] or "")]
        for b in users:
            names.update(b[2])
        if not users:
            extra.add("smoke")                           # the runner itself, or a helper of the runner
    return names, extra


def plan(changed, sources, cases):
    """What a change runs. `changed` is {file: [lines]}, `sources` {file: new text} for agent.py and evals.py.
    Returns {"full": bool, "areas": set, "names": set, "notes": [str]}."""
    areas, names, notes = set(), set(), []
    for path, lines in sorted(changed.items()):
        if NO_EVALS.match(path):
            continue
        if path in FULL_FILES:
            return {"full": True, "areas": set(), "names": set(), "notes": [f"{path} changed"]}
        if path == "agent.py":
            found, why = agent_areas(sources.get("agent.py", ""), lines)
            if found == FULL:
                return {"full": True, "areas": set(), "names": set(), "notes": why}
            areas |= found
            notes += why
        elif path == "evals.py":
            found, extra = eval_case_changes(sources.get("evals.py", ""), lines, cases)
            names |= found
            areas |= extra
        elif path in FILE_AREAS:
            areas |= FILE_AREAS[path]
        elif (folder := next((f for f in FOLDER_AREAS if path.startswith(f)), None)):
            areas |= FOLDER_AREAS[folder]
        elif path.startswith(".github/"):
            areas.add("smoke")
        else:
            areas.add("smoke")
            notes.append(f"{path}: not mapped to an area, smoke only")
    areas.discard("smoke")
    return {"full": False, "areas": areas, "names": names, "notes": notes}


def selected(cases, the_plan, smoke=True):
    """Positions in `cases` to run for a plan: the smoke set, the plan's areas and its named evals. An empty list when nothing changed."""
    if the_plan["full"]:
        return list(range(len(cases)))
    if not (the_plan["areas"] or the_plan["names"]) and not smoke:
        return []
    return [i for i, c in enumerate(cases)
            if (smoke and c["name"] in SMOKE) or area_of(c) in the_plan["areas"] or c["name"] in the_plan["names"]]


def git_plan(base, cases):
    """The plan for this checkout against `base` (for example origin/main): git diff of the commits since they split."""
    diff = subprocess.run(["git", "diff", "-U0", f"{base}...HEAD"], capture_output=True, text=True, check=True).stdout
    changed = changed_lines(diff)
    sources = {}
    for path in ("agent.py", "evals.py"):
        if path in changed:
            with open(path, encoding="utf-8") as f:
                sources[path] = f.read()
    result = plan(changed, sources, cases)
    result["files"] = sorted(changed)
    return result
