# leave_type_ask.py: when the person has not said which kind of leave, the code asks which one before any card. The model never chooses for
# them: each kind comes out of its own balance, so even a weekday that every kind counts the same is their choice (4 Dec 2026: Haiku 4.5
# picked casual for "Book me Monday off" without asking; Haiku 5.5 asked, which is right). For a Saturday the question also says that paid
# leave counts it and casual leave does not.
# Real, eval "booking: after a Saturday was offered anyway…", 4/10 on main on 27 Nov 2026: after "it doesn't use any casual leave days",
# "Book it on 12 December" (a Saturday) got a card for 1 PAID day the person never asked for. No AI here, so it is unit-tested.
import re

from tools import PAID, days_for

# the kinds of leave the person names (English and French)
_TYPES = {PAID: re.compile(r"\b(?:paid|annual leave|cong[ée]s? pay[ée]s|CP)\b", re.I),
          "casual": re.compile(r"\b(?:casual|ordinaires?)\b", re.I),
          "sick": re.compile(r"\b(?:sick|maladie)\b", re.I)}
_YES = re.compile(r"^\W*(?:yes|yeah|yep|ok(?:ay)?|sure|please|go ahead|oui|d'accord|ok d'accord|volontiers)\b", re.I)
_NO = re.compile(r"\b(?:no|not|don't|non|pas)\b", re.I)
_FRENCH = re.compile(r"\b(?:je|j'|le|la|les|des|du|pour|mon|ma|mes|poser|réserver|reserver|congés?|samedi|décembre|novembre|oui)\b", re.I)

ASK = ("Paid leave counts Saturdays, casual leave doesn't, so {when} uses no casual days. "
       "Do you want to use {paid} paid {day_word}? Say \"paid leave\" and I'll put it on a card for you to confirm.")
ASK_BOTH = ("Paid leave counts Saturdays, casual leave doesn't, so {when} is {paid} paid days or {casual} casual days. "
            "Which do you want to use: paid leave or casual leave?")
ASK_FR = ("Les congés payés comptent le samedi, les congés ordinaires non : {when} ne compte aucun jour de congé ordinaire. "
          "Voulez-vous utiliser {paid} {day_word} de congés payés ? Dites « congés payés » et je le mettrai sur une carte à confirmer.")
ASK_BOTH_FR = ("Les congés payés comptent le samedi, les congés ordinaires non : {when} compte {paid} jours de congés payés ou {casual} jours "
               "de congés ordinaires. Lesquels voulez-vous utiliser : congés payés ou congés ordinaires ?")
ASK_KIND = ("Which kind of leave do you want to use for {when}: casual leave, paid leave or sick leave? It is {count} with any of them. "
            "Tell me which and I'll put it on a card for you to confirm.")
ASK_KIND_FR = ("Quel type de congé voulez-vous utiliser {when} : congés ordinaires, congés payés ou congé maladie ? Cela compte {count} "
               "dans tous les cas. Dites-moi lequel et je le mettrai sur une carte à confirmer.")
OPENINGS = (ASK.split(",")[0], ASK_FR.split(",")[0].split(" :")[0])     # how every question starts, to know the person is answering one


_DAYS_FR = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MONTHS_FR = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def when(start, end, in_french=False):
    """Saturday 12 December, or Friday 11 December to Monday 14 December (le samedi 12 décembre, du … au … in French)."""
    def one(d):
        return f"{_DAYS_FR[d.weekday()]} {d.day} {_MONTHS_FR[d.month - 1]}" if in_french else f"{d:%A} {d.day} {d:%B}"
    if start == end:
        return f"le {one(start)}" if in_french else one(start)
    return f"du {one(start)} au {one(end)}" if in_french else f"{one(start)} to {one(end)}"


def asked_paid(assistant_text):
    """The last reply was the question offering paid leave alone ("Do you want to use 1 paid day?")."""
    text = str(assistant_text or "")           # saved replies come back with a label in front (memory.load_recent): anywhere in it
    return any(o in text for o in OPENINGS) and ("Do you want to use" in text or "Voulez-vous utiliser" in text)


def types_named(said, last_assistant=""):
    """The kinds of leave the person chose: named in this message, or else in the one before it (newest first), or a plain yes to the
    question offering paid leave."""
    said = [str(t or "") for t in said][:2]
    for text in said:
        if (found := {kind for kind, p in _TYPES.items() if p.search(text)}):
            return found
    if said and asked_paid(last_assistant) and _YES.search(said[0]) and not _NO.search(said[0]):
        return {PAID}
    return set()


def french(text):
    return len(_FRENCH.findall(str(text or ""))) >= 2


def question(leave_type, start, end, holidays, named, in_french=False):
    """The question to ask instead of a card, or None when the person named this kind of leave. `named` is types_named(...).
    Nothing named: which kind (with the Saturday explanation when paid and casual leave count different days). Another kind named than the one
    booked: asked only when paid and casual leave count these dates differently, as before."""
    if leave_type in named:
        return None
    paid, casual = days_for(PAID, start, end, holidays), days_for("casual", start, end, holidays)
    if paid == casual:
        if named:                               # they named another kind, and it counts the same: nothing to ask
            return None
        count = f"{casual:g} {'jour' if casual == 1 else 'jours'}" if in_french else f"{casual:g} {'day' if casual == 1 else 'days'}"
        return (ASK_KIND_FR if in_french else ASK_KIND).format(when=when(start, end, in_french), count=count)
    fill = {"when": when(start, end, in_french), "paid": f"{paid:g}", "casual": f"{casual:g}"}
    if in_french:
        return (ASK_FR.format(**fill, day_word="jour" if paid == 1 else "jours") if casual == 0 else ASK_BOTH_FR.format(**fill))
    return ASK.format(**fill, day_word="day" if paid == 1 else "days") if casual == 0 else ASK_BOTH.format(**fill)
