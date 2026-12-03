# policy.py: meaning-based search over the HR policy using embeddings
import json
import math
import os
import hashlib
import re
import unicodedata
from dotenv import load_dotenv
from openai import OpenAI

import models
import policy_store

load_dotenv()
client = OpenAI()

CACHE_FILE = os.path.join(os.getenv("HRM_CACHE_DIR", ""), "policy_embeddings.json")      # so we only pay to embed each section once; HRM_CACHE_DIR: a folder the server may write to
EMBED_MODEL = models.EMBEDDINGS
MIN_SCORE = 0.30   # below this, a section is "not related"; tune it with the test below


def load_sections():
    # the current policy: what HR last saved in the Handbook, or hr_policy.md until then (policy_store.py)
    return policy_store.sections()


def embed(texts):
    response = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


def cosine(a, b):
    # how similar two meanings are: 1 = same, 0 = unrelated
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def section_vectors():
    sections = load_sections()
    cache = json.load(open(CACHE_FILE)) if os.path.exists(CACHE_FILE) else {}
    keys = [hashlib.sha256((s["title"] + s["text"]).encode()).hexdigest() for s in sections]

    # only embed sections that are new or have changed
    missing = [i for i, k in enumerate(keys) if k not in cache]
    if missing:
        vectors = embed([sections[i]["title"] + "\n" + sections[i]["text"] for i in missing])
        for i, v in zip(missing, vectors):
            cache[keys[i]] = v
        tmp = f"{CACHE_FILE}.{os.getpid()}.tmp"                # written whole, then swapped in: two processes never leave a half-written file
        with open(tmp, "w") as f:
            json.dump(cache, f)
        os.replace(tmp, CACHE_FILE)

    return [(s, cache[k]) for s, k in zip(sections, keys)]


def _plain(text):
    # lower case, no accents: "Congés payés" and "conges payes" are the same words
    return "".join(c for c in unicodedata.normalize("NFD", str(text or "").lower()) if unicodedata.category(c) != "Mn")


def topic_names(title):
    """The names a section's title gives its topic: "Paid leave (congés payés)" -> ["paid leave", "conges payes"]."""
    return [n for n in (part.strip() for part in re.split(r"[()/,]", _plain(title))) if len(n) >= 4]


def names_topic(question, section):
    """The question names this section's topic, as whole words, singular or plural: "paid leave", "a public holiday", "my payslip"."""
    q = _plain(question)
    return any(re.search(rf"\b{re.escape(n[:-1] if n.endswith('s') else n)}s?\b", q) for n in topic_names(section["title"]))


def search_policy(question, top_k=2, show_scores=False):
    """The sections closest in meaning (score 0.30 or more), and before them every section whose topic the question names. "paid leave in
    December restrictions" scored Public holidays, Sick leave and Carry forward above Paid leave (0.50, 0.49, 0.49): the word "restrictions"
    pulled the meaning away, and the answer said the policy had no rule on December (#53, 17 Nov). The titles come from the policy HR saved,
    so a renamed or new section is named by its own title."""
    q = embed([question])[0]
    scored = sorted(((cosine(q, v), s) for s, v in section_vectors()),
                    key=lambda pair: pair[0], reverse=True)
    if show_scores:
        for score, s in scored:
            print(f"      {score:.2f}  {s['title']}{'  (named)' if names_topic(question, s) else ''}")
    return pick(scored, question, top_k)


def pick(scored, question, top_k=2):
    """[(score, section)] best first -> the sections to return: the named ones first (up to 3), then the closest, top_k in all at least."""
    named = [s for _, s in scored if names_topic(question, s)][:3]
    rest = [s for score, s in scored if score >= MIN_SCORE and s not in named]
    return (named + rest)[:max(top_k, len(named))]


if __name__ == "__main__":
    # quick manual test: python policy.py
    for question in ["Can I roll over my unused leave?",
                     "Do I need a doctor's note?",
                     "Can I do remote work?",
                     "What is the company car policy?"]:
        print(question)
        results = search_policy(question, show_scores=True)
        print("   ->", [s["title"] for s in results] or "nothing found")