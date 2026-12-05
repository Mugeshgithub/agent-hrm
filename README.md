# Agent HRM

An AI HR assistant and a web HR system for small French companies (10–50 people) that have no HR team.

Employees, managers and HR use one web app with the assistant in a side panel. It answers in the person's language
(English or French), and anything it wants to change waits for a person to confirm it.

## What it does

- **Leave:** balances, booking and cancelling (casual, sick and French paid leave), public and floating holidays,
  and the yearly balance reset.
- **Approvals:** managers see what is pending and approve or reject it; HR and managers get one "Needs you" inbox.
- **Onboarding:** a checklist for each new hire with owners and due dates, reminders, a private welcome link, and an
  employment contract drafted from a template, checked against the law and approved by a person.
- **Documents:** read-only payslips, each person's own documents, and HR requests (tickets).
- **Recruitment:** a careers page, an assistant for candidates on their private tracking link, application summaries
  for HR, and interview scheduling. Candidate data is erased on the CNIL's retention periods. The assistant never
  ranks or picks candidates: a person decides.
- **Policy and labour-law answers:** answers from the company policy, the collective agreement (once HR uploads it)
  and the French Code du travail, with the article cited. Questions the policy doesn't answer are kept for HR,
  without names.

## How it works

```mermaid
flowchart LR
    U["Employee, manager, HR,<br/>new hire or candidate"] --> W["Web app<br/>Next.js"]
    W --> S["API<br/>FastAPI"]
    S --> A["Agent loop<br/>Claude"]
    A -- "tool call" --> R{"run_tool<br/>role check in code"}
    R --> T["HR tools<br/>leave, approvals, onboarding,<br/>documents, recruitment"]
    R --> P["Policy search<br/>embeddings"]
    R --> L["Labour-code search<br/>Postgres + pgvector"]
    T --> D[("Postgres")]
    N["Nightly sync<br/>Légifrance API"] --> L
    A -- "draft reply" --> G["Guardrails<br/>in code"]
    G -- "one retry" --> A
    G -- "checked reply" --> W
```

- **The agent:** a plain loop on the Anthropic API, no framework. The model asks for a tool, code runs it, and the
  loop stops after 8 calls. The reasoning for this and every other choice is in [docs/decisions.md](docs/decisions.md).
- **One gateway for tools:** every tool call goes through one function, `run_tool`. It checks the person's role in code
  before anything runs, and "me" is always the signed-in person, never a name the model wrote.
- **Role-based tools:** five roles (employee, manager, HR, new hire, candidate). Each role only sees its own tools.
  A new hire can only read their onboarding; a candidate can only read their own application.
- **A person confirms every change:** to book leave, approve, cancel or open a ticket, the assistant doesn't act. The
  app shows a card, and only "Confirm" runs it, through the same `run_tool` checks.
- **Nothing kept in server memory:** each person's conversation (tool calls included), their card and the rate limits
  are in the database, so many people chat at once and a restart loses nothing. Each message runs in its own context:
  no person ever sees another's identity or card. A card runs once, however many times Confirm is pressed.
- **Output guardrails:** code checks each reply before it is shown. A number of days, an amount or a count that no
  tool returned this turn, a law article that wasn't retrieved, a rules question answered without searching, or
  a reason the policy doesn't contain (a second model checks that one). A failing reply is sent back once; if it
  still fails, a safe reply replaces it. Each time a guard acts, a row records which guard and how it ended, never
  the rejected reply, and the Langfuse trace gets a `guard` tag. `python guard_report.py` shows them per day.
- **Policy search (RAG):** the policy is cut at its headings and embedded with OpenAI `text-embedding-3-small`.
- **Labour-law search (RAG):** the Code du travail in Postgres with pgvector. Meaning plus French keyword search, the
  question rewritten by Claude Haiku, the results re-ordered by Haiku, 5 articles back. Law answers say how recent
  the law is ("as of <date>").
- **Nightly Légifrance sync:** builds the whole code beside the live table, checks it (size, spot checks, 84 recall
  questions), and switches in one step only if nothing got worse. A failed night alerts the developer; the live data
  stays untouched.

## How I know it works

- **236 evals** run the real assistant against a test database. Code checks the facts; an LLM judge (Claude Sonnet)
  checks policy and law answers against what the tools returned. The 8 labour-law evals need the labour code loaded,
  which CI's empty database doesn't have, so they run locally.
- **What runs when** ([eval_tiers.py](eval_tiers.py)): each eval has an area (leave, dates, access, policy, law,
  documents, welcome, recruitment…). A pull request runs a smoke set of 28 core evals (booking, access rules,
  attacks, welcome, law) plus the areas it changes; it runs everything only when it changes the system prompt or
  the agent loop. A push to main runs the smoke set, and the full suite runs every night on main when something
  was merged since the last nightly that passed. `python evals.py --changed-from origin/main --plan` shows what a branch would run.
- **The retry rule:** model answers vary, so in CI a failed eval gets one retry, in the open: the log names it, and
  the run fails anyway if more than 2 tests needed a retry. Users only see the first answer, so I treat every retry
  as a bug to fix, not as luck.
- **Labour-law search recall:** on 50 test questions in English and French, vector search alone found the right
  article for 45. With the rewrite and the re-ordering it finds all 50, also when the assistant gets only the top 5.
  A held-out set it was never tuned on: 20/20. Workplace situations: 14/14.
  Questions that need two articles (a benchmark, not a gate): both in the top 5 for 8 of 10.
- **Every fix is measured:** the eval it targets runs at least 10 times before and after, then the full suite. For example,
  "which requests are pending?" went from 17/20 to 20/20 with the count check.
- **Unit tests** cover everything that has no AI in it (roles, leave rules, onboarding, retention, the guardrails):
  184 in `unit_tests.py` plus five more test files, all on Postgres, among them 10 people chatting at the same time and 31 tests of
  two people acting at the same moment and of the database upgrading itself (`parallel_tests.py`). They run on every push and pull request, with a type check and
  a build of the web app.

## Tech stack

- **AI:** Anthropic API (Claude Haiku 5.5 for the assistant and the policy check, Sonnet 5.5 as the eval judge; all
  named in [models.py](models.py)), OpenAI embeddings, Langfuse tracing (optional).
- **Backend:** Python 3.13, FastAPI, Postgres with pgvector (one database: the app and the labour code), pypdf.
- **Frontend:** Next.js 14, React 18, TypeScript, Tailwind CSS. A visitor at `/` sees the product page (French, `/en` in English); a signed-in person sees the app.
- **CI:** GitHub Actions.

## Run it locally

You need Python 3.13, Node 22, Postgres 17 with pgvector (Docker: `pgvector/pgvector:pg17`), and an Anthropic and an OpenAI API key.

```bash
git clone https://github.com/Mugeshgithub/agent-hrm.git
cd agent-hrm
pip install -r requirements.txt
```

Create a `.env` file with `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `DATABASE_URL` (`postgresql://user:password@host:port/database`), and `HRM_DEMO_LOGIN=1` to sign in as any sample person
without a password (leave it out anywhere real people sign in). Then, in two terminals:

```bash
# 1. API
python migrate.py              # the tables (the API also does it when it starts)
python generate_people.py      # once: 150 made-up people
python demo_data.py            # once: sample leave requests, tickets and notifications
uvicorn server:app --reload --port 8000
```

```bash
# 2. Web app
cd web && npm install && npm run dev
```

Open http://localhost:3000 and choose a person: Emma (employee), Lucas (manager) or Narmadha (HR).
Without the demo picker, people sign in with their work email and a password they set from a link HR sends them
(person page, "Send sign-in link"; the email waits in the Outbox). The first HR person gets theirs from the server:
`python accounts.py link H001`, or on a new server with nobody in it, `python accounts.py first-hr "<name>" <email>` ([docs/aws.md](docs/aws.md#go-live)).
More in [web/README.md](web/README.md).

Labour-law answers also need the labour code loaded and `LABOUR_DB_URL` in `.env` (it can be the same address as `DATABASE_URL`: the app's
tables are in the schema `app`, the labour code's in `public`). Without it, the
assistant says the law database isn't available, and everything else works.

Private files (CVs, contracts, documents) go to `private_files/`, or to the S3 bucket named in `HRM_S3_BUCKET`, which a production server
needs ([file_store.py](file_store.py)).

The database changes with numbered files in [migrations/](migrations/): add the next number, never edit one that has run.

Tests: `docker compose up -d testdb` once (a throwaway database, in memory), then `python unit_tests.py`: no keys needed. `python evals.py` calls the real models, so each run costs money.

## Not done yet

- **Sign-in is email and password only:** no single sign-on, no two-step check, and no "forgot password" email (HR sends a new
  link).
- **Not deployed anywhere yet,** so no hosted backups. The API keeps nothing in memory and its database is Postgres, so several copies can
  share it; the files (CVs, contracts) are still on one disk.
- **The nightly law sync runs on one Mac** (launchd at 02:30, `python labour_code/schedule.py install`), with sandbox Légifrance
  keys, until the app has a server. Its first real run (19 Nov 2026) was reviewed and applied by hand.
- **The labour-law evals don't run in CI,** only locally.
- **Email leaves only when HR presses Send,** and only on the production server (Amazon SES, still in its test period: checked
  addresses only). Bounces are not shown in the app. Interviews are in Paris time only, with no
  calendar link.
- **The CV upload check is not a virus scan.**
- **Not built:** payroll (payslips are read-only), attendance and shifts, performance reviews, training.
- **A few evals are still flaky** (the judge's reading, some wording). Each gets one retry in CI, as described above. One
  that keeps failing is quarantined with an open issue: it still runs and is reported, but it does not fail a run (#76).
