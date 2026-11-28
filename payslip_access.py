# payslip_access.py: an employee or a manager asking for someone else's payslip, pay or salary gets a fixed answer from code, in their language:
# only HR sees other people's pay, and they see their own. The model is not called.
# Found on 19 Nov 2026 (the demo recording): refusing an employee, the assistant said twice in a row "If you're Lucas's manager, you can view team
# members' payslips through your manager dashboard". False: only HR can (payslips._can_view), and managers have no such page.
# A pay dispute about a specific person ("Clara is paid more than me") is a sensitive matter and goes to HR first (sensitive.py runs before this).
import re

from search_first import _AUTRES, _FR_NAME, _NAME, _OTHERS

_PAY = r"(?:pay ?slips?|pay stubs?|pay|salar(?:y|ies)|wages?|earnings|net pay|gross pay|bonus(?:es)?)"
_PAIE = r"(?:fiches? de paie|bulletins? de (?:paie|salaire)|salaires?|paie|r[ée]mun[ée]rations?|primes?)"
_ID = r"\b[EMH]\d{3}\b"                                   # an employee number, as HR and the app write it: E001, M001, H001
# a capitalised word before 's that is not a person: "What's my payslip?", "It's my bonus month" (on main from #80 to #81: the fixed answer)
_NOT_NAME = (r"(?!(?:What|Who|Where|When|Why|How|That|This|It|There|Here|Let|He|She|Today|Tomorrow|Yesterday|Everyone|Everybody|"
             r"Nobody|Somebody|Someone|One)\b)")
_WHO = rf"(?:{_OTHERS}|\b{_NOT_NAME}{_NAME}|{_ID})"
# a capitalised French month or weekday is a date, not a person: "ma fiche de paie de Novembre"
_MOIS = (r"(?!(?:Janvier|F[ée]vrier|Mars|Avril|Mai|Juin|Juillet|Ao[ûu]t|Septembre|Octobre|Novembre|D[ée]cembre|Lundi|Mardi|Mercredi|Jeudi|"
         r"Vendredi|Samedi|Dimanche)\b)")
_QUI = rf"(?:{_AUTRES}|{_MOIS}{_FR_NAME}|{_ID})"
_EN = re.compile(
    rf"{_WHO}(?:'s?|’s?) (?:\([^)]{{0,20}}\) )?(?:\w+ ){{0,3}}?(?i:{_PAY})\b"                                    # Hugo's payslip, E001's October payslip, my team's salaries
    rf"|(?i:\b{_PAY}) (?:of|for|from) {_WHO}"                                              # the payslip of Hugo, salaries for my team
    rf"|(?i:\bhow much (?:does|do|did|is|are)) {_WHO}(?i: (?:earn|make|get paid|paid|getting paid))")   # how much does Clara earn
_FR = re.compile(
    rf"(?i:\b{_PAIE})(?: \w+){{0,2}}? (?:de |d'|d’|du |des )(?:{_QUI}|(?i:autres))\b"          # la fiche de paie de Hugo, le salaire d'Emma
    rf"|(?i:\bcombien (?:gagne|touche|est pay[ée]e?)) (?:{_QUI})")                            # combien gagne Clara
_FRENCH = re.compile(r"\b(?:je|puis-je|est-ce|mon|ma|mes|les|des|de|du|voir|quel|quelle|combien|fiche|paie|salaire)\b", re.I)

ANSWER = ("Only HR can see other people's payslips and pay, not managers or colleagues. You can see your own: ask me here, or open the "
          "Payslips page.")
ANSWER_FR = ("Seuls les RH peuvent voir les fiches de paie et la rémunération des autres, ni les managers ni les collègues. Vous pouvez voir "
             "les vôtres : demandez-moi ici, ou ouvrez la page Payslips.")


def asks_others_pay(text):
    text = str(text or "")
    return bool(_EN.search(text) or _FR.search(text))


def fixed_answer(role, text):
    """The fixed answer for an employee or a manager asking about someone else's pay, or None. HR sees everyone's (and each look is logged)."""
    if role not in ("employee", "manager") or not asks_others_pay(text):
        return None
    text = str(text)
    return ANSWER_FR if (_FR.search(text) or len(_FRENCH.findall(text)) >= 2) and not _EN.search(text) else ANSWER
