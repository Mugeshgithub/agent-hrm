# others_records.py: an employee or a manager asking for someone else's contract or documents, an employee asking for someone else's leave
# balance or onboarding, gets a fixed answer from code, in their language. The model is not called.
# HR reads these in chat since 28 Nov (hr_lookup.py, issue #76), so who may see them is said by code, not left to the model. A manager keeps
# their team view as before: their reports' balances (get_team_member_balance, which refuses anyone else in code) and the onboarding steps in
# Needs you, so only the documents answer applies to a manager. Payslips and pay: payslip_access.py. The team's leave: team_leave.py.
import re

from payslip_access import _ID, _MOIS, _NOT_NAME
from search_first import _AUTRES, _FR_NAME, _NAME, _OTHERS

_WHO = rf"(?:{_OTHERS}|\b{_NOT_NAME}{_NAME}|{_ID})"
_QUI = rf"(?:{_AUTRES}|{_MOIS}{_FR_NAME}|{_ID})"
_DE = r"(?:de |d'|d’|du |des )"

_DOCS = r"(?:(?:employment )?contracts?|documents?|files?|amendments?|certificates?|ID card|bank details)"
_DOCS_FR = r"(?:contrats?(?: de travail)?|documents?|dossiers?|avenants?|attestations?|certificats?|pi[èe]ces? d'identit[ée]|RIB)"
_LEAVE = r"(?:(?:leave|holiday|vacation|sick|paid|casual|paid leave) )?(?:balances?|days left|days remaining|leave history|balance history)"
_LEAVE_FR = r"(?:soldes?(?: de cong[ée]s)?|compteurs?(?: de cong[ée]s)?|jours de cong[ée]s restants|historique (?:des|de) cong[ée]s)"
_ONB = r"(?:onboarding(?: checklist| progress| steps)?|induction)"
_ONB_FR = r"(?:onboarding|int[ée]gration|parcours d'accueil|accueil)"


def _pattern(en, fr, extra_en=""):
    return re.compile(
        rf"{_WHO}(?:'s?|’s?) (?:\([^)]{{0,20}}\) )?(?:\w+ ){{0,2}}?(?i:{en})\b"           # Hugo's contract, E002's leave balance
        rf"|(?i:\b{en}) (?:of|for|from) {_WHO}"                                     # the contract of Hugo, the documents for E002
        rf"{extra_en}"
        rf"|(?i:\b{fr})(?: \w+){{0,2}}? {_DE}(?:{_QUI})\b")                           # le contrat de Hugo, le solde de congés d'Emma


DOCS = _pattern(_DOCS, _DOCS_FR)
LEAVE = _pattern(_LEAVE, _LEAVE_FR,
                 rf"|(?i:\bhow many (?:\w+ ){{0,3}}?days (?:does|has|have|did)) {_WHO}(?i: (?:have|got|get|left|taken|take))")   # how many days does Hugo have left
ONBOARDING = _pattern(_ONB, _ONB_FR, rf"|(?i:\bhow is) {_WHO}(?i:(?:'s|’s)? onboarding)")
_ENGLISH = re.compile(r"\b(?:the|my|his|her|their|what|does|is|can|show|see|how|of|for)\b", re.I)
_FRENCH = re.compile(r"\b(?:je|puis-je|est-ce|mon|ma|mes|le|la|les|des|de|du|voir|quel|quelle|combien|son|sa|ses)\b", re.I)

ANSWERS = {
    "documents": ("Only HR, and the person themselves, can see someone's contract and documents, not managers or colleagues. You can see your "
                  "own: ask me here, or open My documents.",
                  "Seuls les RH, et la personne elle-même, peuvent voir le contrat et les documents de quelqu'un, ni les managers ni les "
                  "collègues. Vous pouvez voir les vôtres : demandez-moi ici, ou ouvrez la page My documents."),
    "leave": ("Only HR and their manager can see someone else's leave balance. You can see your own: ask me here, or open the Time off page.",
              "Seuls les RH et son manager peuvent voir le solde de congés de quelqu'un d'autre. Vous pouvez voir le vôtre : demandez-moi ici, "
              "ou ouvrez la page Time off."),
    "onboarding": ("Only HR can see someone else's onboarding. If you are welcoming a new colleague, their manager or HR can tell you how it "
                   "is going.",
                   "Seuls les RH peuvent voir l'intégration de quelqu'un d'autre. Si vous accueillez un nouveau collègue, son manager ou les "
                   "RH peuvent vous dire où elle en est."),
}
# what each role is refused: a manager keeps their team's balances and the onboarding steps in Needs you
REFUSED = {"employee": ("documents", "leave", "onboarding"), "manager": ("documents",)}
_PATTERNS = {"documents": DOCS, "leave": LEAVE, "onboarding": ONBOARDING}


def asks_about(text):
    """Which of someone else's records the text asks for (documents, leave, onboarding), or None."""
    text = str(text or "")
    return next((kind for kind, pattern in _PATTERNS.items() if pattern.search(text)), None)


def _french(text):
    return len(_FRENCH.findall(text)) > len(_ENGLISH.findall(text))


def fixed_answer(role, text):
    """The fixed answer for an employee or a manager asking about someone else's records, or None. HR reads them (hr_lookup.py)."""
    kind = asks_about(text)
    if kind is None or kind not in REFUSED.get(role, ()):
        return None
    english, french = ANSWERS[kind]
    return french if _french(str(text)) else english
