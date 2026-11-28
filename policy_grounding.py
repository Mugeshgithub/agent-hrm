# policy_grounding.py: a policy answer says only what the policy text and the law found in this turn say. After search_policy (with the labour code
# or not; not with the collective agreement), a second model reads the reply next
# to this turn's tool results and lists any reason, condition, requirement, deadline or consequence they do not contain: "your manager will decide
# based on business needs" when the policy only says the manager decides (the December eval, Nov 2026). One retry that names those parts; if they are
# still there, the reply is the policy sections found in this turn, quoted word for word.
# The check never blocks an answer on its own failure: a timeout or an answer it cannot read lets the reply through, logged.
# The model call is passed in (`check_model(system, text) -> text`), so this module needs no package: it is unit-tested in CI with a scripted checker.
import json
import re

from candidate_assistant import _french
from document_answers import HIDDEN
from judge_parse import verdict

CHECK_PROMPT = """You check one reply of a company's HR assistant before the employee sees it. You get the employee's question, the tool results the assistant received in this turn (company policy sections and other data), and the reply.

Report every REASON, CONDITION, EXCEPTION, REQUIREMENT, DEADLINE or CONSEQUENCE the reply gives about the company's rules, and every statement of WHO DECIDES or ON WHAT BASIS, that the tool results do not contain. For example:
- "your manager decides based on business needs" when the text only says the manager decides: the basis is invented;
- "you also need HR's approval", "unless you were off sick before", "it must be signed by a doctor registered in France": new conditions;
- "upload it by your third day back" when the text says "within 3 days of returning to work": a changed deadline;
- "any more than 5 casual days will lapse on 31 December" when the text gives that date for sick leave only: a date or deadline moved from one rule to
  another;
- "the policy doesn't restrict paid leave by month", "there is no limit", "you can take it any time" when no returned section says so, or "it doesn't
  specify which days, so Fridays would be allowed if your manager agrees" and "so yes, you could work from home on Fridays" when the text gives "up to 2
  days per week with manager approval" and nothing about days: silence turned into a rule (what the text does not mention is unknown, not allowed).

These are supported. Do NOT report them:
- what the tool results say, in other words or in another language, with the same meaning. "Yes, you can take paid leave in December" is the same
  meaning as a text that says it "can still be requested" and the manager decides, even when the reply leaves the manager out; it is reported only
  when the reply promises the result, makes it automatic, or says nobody has to approve it;
- the other side of a limit the text states: "more than 2 consecutive days requires a certificate" supports "for 1 or 2 days you don't need one", and
  "up to 5 unused days can be carried forward" supports "any more than 5 are lost" or "the rest does not carry over" (but not a date or deadline for
  it that the text gives only for something else);
- a sentence about one thing is not a claim about the others: "only up to 5 casual days carry over" says nothing about paid leave;
- whether a date falls inside a period the text gives (July is inside 1 May to 31 October);
- "the policy does not cover / does not say / does not mention X" when no returned section answers the question. A section about another topic,
  or a result with "found": false, does not answer it: the search returns the closest sections of the whole policy, so when they are about something
  else, the policy has nothing on the topic. Do not report it because the search might have missed something;
- numbers of days, amounts and law article numbers (other checks handle them);
- facts about the employee (name, role, category, team, balance, requests);
- what the assistant itself can or cannot read or do ("I can't read Hugo's contract here; HR can open it in the app"): its access, not a rule;
- greetings, questions, offers to help, advice to ask HR or the manager, and plain advice that follows from a stated rule ("so it's worth using them").

Reply with JSON only, no other text:
{"unsupported": [{"claim": "<the unsupported part, quoted from the reply>", "why": "<what the tool results say instead>"}]}
Use an empty list when everything the reply says about the rules is in the tool results."""

# the user's rule (17 Nov): after a retry, the answer states only what the policy says. A case the text does not name is not covered: the first wording
# ("leave out what they do not state") let the model add "if the days are not consecutive, no note is needed", a condition the policy never gives
RETRY = HIDDEN + ("These parts of your reply are not in what the tools returned in this turn: {parts}. If the policy sections you found are about "
                  "something else, call search_policy once more with other words (the topic's own name, such as \"paid leave\" or \"sick leave\"). Then "
                  "answer the question again stating only what the policy text and the other tool results say. Add no reason, condition, exception, "
                  "deadline or consequence of your own, and do not say what happens in a case the text does not name. If the person's case is not "
                  "covered, say the policy does not cover it and suggest asking HR. If the text is silent on a detail they asked about (such as "
                  "which days), say it does not say and suggest (not require) asking their manager or HR. Start with the answer itself and say nothing about this note.")
QUOTE = "Here is what the company policy says, word for word ({title}): \"{text}\""
LAW_QUOTE = "The Code du travail, article {number}, says (in French): « {text} »"
LAW_QUOTE_FR = "Code du travail, article {number} : « {text} »"
QUOTE_FR = "Voici ce que dit la politique de l'entreprise, mot pour mot ({title}) : « {text} »"
NOT_CONFIRMED = "I can't confirm that from the company policy, so I won't guess. HR can tell you."
NOT_CONFIRMED_FR = "Je ne peux pas le confirmer à partir de la politique de l'entreprise, donc je préfère ne rien supposer. Les RH pourront vous répondre."


# a turn that also searched the collective agreement is not checked: not measured. The labour code is checked with the policy since 28 Nov: French
# questions often search both, and "justifier auprès de la Sécurité sociale dans les 48 heures" (L1226-1 gives 48 hours for the employer's top-up pay,
# to no one named) went out unchecked, flagged by the judge 2-3 times in 10. On 8 labelled policy + law replies x10 the prompt, unchanged, caught every
# bad one (40/40) and flagged no good one (0/40) (grounding_tests.py).
OTHER_SOURCES = ("search_collective_agreement",)


def applies(tools_called):
    """A policy answer: search_policy ran in this turn, and the collective agreement search did not. The labour code may be in it too."""
    return "search_policy" in tools_called and not any(name in tools_called for name in OTHER_SOURCES)


def check(question, reply, sources, check_model):
    """The parts of the reply this turn's tool results do not support: a list (empty when grounded), or (None, why) when the check gave no answer."""
    text = (f"Employee's question:\n{question}\n\n"
            f"Tool results in this turn:\n{chr(10).join(sources) if sources else '(no tool was called)'}\n\n"
            f"Assistant's reply:\n{reply}")
    try:
        answer = check_model(CHECK_PROMPT, text)
    except Exception as e:                 # a timeout or an API error: the reply goes out unchecked, and the log says so
        return None, type(e).__name__
    found = verdict(answer)
    if found is None:
        return None, "no usable answer"
    # a question to the person states no rule: the checker once reported "Would you like me to raise an HR ticket to ask about this?", and the retry
    # lost the offer
    return [f for f in found if isinstance(f, dict) and not str(f.get("claim") or "").strip().strip("\"'“”").endswith("?")], None


def _article_cited(number, reply):
    """The reply cites this article: "L1226-1", "L. 1226-1" or "article L1226-1", but not L1226-1-3 for L1226-1."""
    letter, rest = number[0], number[1:]
    return bool(re.search(rf"\b{letter}\.?\s?{re.escape(rest)}(?![\d-])", str(reply or "")))


def policy_quote(sources, french=False, reply=""):
    """The sections search_policy found in this turn, word for word (each once, in the order found), then the labour code articles the reply cited,
    word for word; or None. Taking the bad sentences out of the reply was tried first: it left pieces such as "If you'd like to book some, let me know
    the dates" that answered nothing."""
    quotes, laws, seen = [], [], set()
    for source in sources:
        try:
            result = json.loads(source)
        except (TypeError, ValueError):
            continue
        if not isinstance(result, dict):
            continue
        for article in result.get("articles") or []:      # search_labour_code: only what the reply relied on, not all 5 found
            number = str(article.get("article") or "") if isinstance(article, dict) else ""
            if number and number not in seen and _article_cited(number, reply):
                seen.add(number)
                laws.append((LAW_QUOTE_FR if french else LAW_QUOTE).format(number=number, text=article.get("text_fr", "")))
        if not result.get("found"):
            continue
        for section in result.get("sections") or []:
            if isinstance(section, dict) and section.get("title") not in seen:
                seen.add(section.get("title"))
                quotes.append((QUOTE_FR if french else QUOTE).format(title=section.get("title", ""), text=section.get("text", "")))
    return "\n\n".join(quotes + laws) or None


def review(question, reply, sources, check_model, retried):
    """("ok" | "retry" | "replaced" | "unchecked", text, detail): the reply, the retry note, the safe reply, or the reply let through unchecked."""
    found, failure = check(question, reply, sources, check_model)
    if found is None:
        return "unchecked", reply, failure
    if not found:
        return "ok", reply, []
    if not retried:
        return "retry", RETRY.format(parts="; ".join(f'"{f.get("claim")}"' for f in found)), found
    french = _french(question)
    return "replaced", policy_quote(sources, french, reply) or (NOT_CONFIRMED_FR if french else NOT_CONFIRMED), found
