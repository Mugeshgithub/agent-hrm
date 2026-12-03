# model_deprecations.py: is every Anthropic model in models.py still safe to use? Run each week by .github/workflows/model-check.yml, which
# opens a GitHub issue (label model-check) when the answer is no, and closes it when all is well again.
#   python model_deprecations.py      -> prints the report; exit code 1 when something needs a person
# A model needs a person when Anthropic's deprecation page says it is Legacy, Deprecated or Retired, when its retirement date (even a
# "not sooner than" one) is within WARN_DAYS or already past, or when the page doesn't list it at all. A page that can't be read or no
# longer has the table also needs a person: silence must never mean "all is well".
# No third-party package and no AI: the GitHub job runs it with plain Python, and unit_tests.py tests the reading of the page.
import re
import sys
import urllib.request
from datetime import date, datetime

import models

PAGE = "https://docs.claude.com/en/docs/about-claude/model-deprecations.md"
WARN_DAYS = 90
_ROW = re.compile(r"^\|\s*`?(claude-[a-z0-9.-]+)`?\s*\|\s*([A-Za-z]+)\s*\|([^|]*)\|([^|]*)\|")
_DATE = re.compile(r"([A-Z][a-z]+ \d{1,2}, \d{4})")


def rows(page):
    """{model name on the page: (state, retirement text)} from the page's tables. The first row for a name wins."""
    found = {}
    for line in page.splitlines():
        m = _ROW.match(line.strip())
        if m:
            found.setdefault(m.group(1), (m.group(2), m.group(4).strip()))
    return found


def _row_for(name, table):
    """The page's row for one of our names: the same name, or the name with a date after it (claude-haiku-4-5-20251001)."""
    same = re.compile(rf"^{re.escape(name)}(?:-\d{{8}})?$")
    return next((row for page_name, row in table.items() if same.match(page_name)), None)


def problems(page, ours, today):
    """[(use, model, what needs doing)] for every model of ours that needs a person; [] when all of them are fine."""
    table = rows(page)
    if not table:
        return [("all", "-", "the deprecation page has no table this check can read: check the page and this script")]
    found = []
    for use, name in sorted(ours.items()):
        row = _row_for(name, table)
        if row is None:
            found.append((use, name, "not on the deprecation page: check the name, or the page"))
            continue
        state, retirement = row
        if state.lower() != "active":
            found.append((use, name, f"{state}: retirement {retirement or 'not given'}. Move to its replacement"))
            continue
        m = _DATE.search(retirement)
        if m:
            when = datetime.strptime(m.group(1), "%B %d, %Y").date()
            days = (when - today).days
            if days <= WARN_DAYS:
                said = f"{abs(days)} days ago" if days < 0 else f"in {days} days"
                found.append((use, name, f"Active, but retirement \"{retirement}\" ({said}). Plan the move now"))
    return found


def report(found, ours, today):
    if not found:
        return f"All {len(ours)} Anthropic models in models.py are active, with no retirement within {WARN_DAYS} days ({today})."
    lines = [f"Checked {today} against {PAGE}", "", "| Use | Model | What to do |", "|---|---|---|"]
    lines += [f"| {use} | `{name}` | {what} |" for use, name, what in found]
    lines += ["", "Change the model in models.py (one line), then run the evals the change asks for."]
    return "\n".join(lines)


def main():
    today = date.today()
    try:
        with urllib.request.urlopen(urllib.request.Request(PAGE, headers={"User-Agent": "model-check"}), timeout=30) as r:
            page = r.read().decode("utf-8", "replace")
    except Exception as e:
        print(f"The deprecation page could not be read ({type(e).__name__}): {PAGE}. Check it by hand.")
        sys.exit(1)
    found = problems(page, models.ANTHROPIC, today)
    print(report(found, models.ANTHROPIC, today))
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
