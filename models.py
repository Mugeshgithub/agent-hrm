# models.py: every AI model the app and its tests call, in one place. Changing a model is one line here, and the weekly check
# (model_deprecations.py, .github/workflows/model-check.yml) reads this list: when Anthropic deprecates one of them, or its retirement comes
# within 90 days, an issue opens on GitHub. Why: claude-sonnet-4-5 (the judge) was retired on 30 Nov 2026 and every eval run stopped with a
# 404 before anyone noticed (decisions.md, entry 56).
# No import here: labour_code/ and the GitHub job read it without the app's packages. A change here runs the full eval suite (eval_tiers.py).

# Anthropic
ASSISTANT = "claude-haiku-5-5"       # the assistant: its agent loop, summaries and small checks (agent.py, memory.py, labour_code/agent_queries.py)
GROUNDING = "claude-haiku-5-5"       # the grounding check of policy answers (agent.py, policy_grounding.py)
DOCUMENTS = "claude-haiku-5-5"       # reading a new hire's documents (documents.py) and transcribing scanned PDFs (employee_files.py)
LAW_SEARCH = "claude-haiku-5-5"      # the labour-code search: rewrite, split and re-order (labour_code/search.py)
LAW_SYNC = "claude-haiku-5-5"        # the nightly law sync's test questions (labour_code/sync.py)
JUDGE = "claude-sonnet-5-5"          # the evals' judge only, never the app (judge.py)

# How the Haiku 5.5 calls run (not the grounding check, which thinks: agent.py). Haiku 4.5 ran with no thinking, and so do they: Haiku 5.5 thinks by
# default, its thinking counts toward max_tokens, and once a reply holds thinking the API refuses a later request whose earlier turns changed (the
# system prompt at midnight, the tools once HR uploads the agreement). It refuses temperature too (an error), so no call sends it any more.
# Effort: how much it writes and works. The assistant's level was chosen on the evals (decisions.md, entry 61).
ASSISTANT_EFFORT = "medium"          # the assistant's agent loop and the candidate assistant
SMALL_EFFORT = "low"                 # one short answer: the law search's rewrite, split and re-order, the sync's questions, summaries, documents


def settings(effort, thinking=False):
    """The extra request fields of a Haiku 5.5 call: this effort, and no thinking unless asked. Thinking is safe only in a call with no
    conversation (one prompt, one text): nothing earlier can change there."""
    return {"output_config": {"effort": effort}} if thinking else {"thinking": {"type": "disabled"}, "output_config": {"effort": effort}}


# OpenAI. Changing it means embedding the policy and the whole labour code again: vectors of two models cannot be compared.
EMBEDDINGS = "text-embedding-3-small"

ANTHROPIC = {"assistant": ASSISTANT, "grounding": GROUNDING, "documents": DOCUMENTS, "law search": LAW_SEARCH, "law sync": LAW_SYNC,
             "judge": JUDGE}
