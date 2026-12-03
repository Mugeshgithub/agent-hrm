# models.py: every AI model the app and its tests call, in one place. Changing a model is one line here, and the weekly check
# (model_deprecations.py, .github/workflows/model-check.yml) reads this list: when Anthropic deprecates one of them, or its retirement comes
# within 90 days, an issue opens on GitHub. Why: claude-sonnet-4-5 (the judge) was retired on 30 Nov 2026 and every eval run stopped with a
# 404 before anyone noticed (decisions.md, entry 56).
# No import here: labour_code/ and the GitHub job read it without the app's packages. A change here runs the full eval suite (eval_tiers.py).

# Anthropic
ASSISTANT = "claude-haiku-4-5"       # the assistant: its agent loop, summaries and small checks (agent.py, memory.py, labour_code/agent_queries.py)
GROUNDING = "claude-haiku-5-5"       # the grounding check of policy answers (agent.py, policy_grounding.py)
DOCUMENTS = "claude-haiku-4-5"       # reading a new hire's documents (documents.py) and transcribing scanned PDFs (employee_files.py)
LAW_SEARCH = "claude-haiku-4-5"      # the labour-code search: rewrite, split and re-order (labour_code/search.py)
LAW_SYNC = "claude-haiku-4-5"        # the nightly law sync's test questions (labour_code/sync.py)
JUDGE = "claude-sonnet-5-5"          # the evals' judge only, never the app (judge.py)

# OpenAI. Changing it means embedding the policy and the whole labour code again: vectors of two models cannot be compared.
EMBEDDINGS = "text-embedding-3-small"

ANTHROPIC = {"assistant": ASSISTANT, "grounding": GROUNDING, "documents": DOCUMENTS, "law search": LAW_SEARCH, "law sync": LAW_SYNC,
             "judge": JUDGE}
