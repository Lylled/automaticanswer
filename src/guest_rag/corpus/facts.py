"""Check that a generated text says what the structured data says.

A language model writes the texts, so nothing in them is trusted. Every value in the YAML data
becomes a ``Fact``, and ``check_text`` looks for each one in the section about its topic:
numbers with their unit, places and methods by their word stems (Finnish words inflect), and
yes/no answers by whether the clause that mentions the thing also has a negation. Any number that
is not explained by a fact is reported as invented.

The check is deliberately stricter than a reader: a correct but unusual wording is rejected and
written again. It cannot notice two values of the same kind that have swapped places within one
section, a section that both states a fact and contradicts it, numbers written as words, or every
misleading wording. A person reads a sample for those.
"""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import time
from enum import StrEnum

from guest_rag.corpus.models import (
    CleaningMethod,
    Company,
    CorpusModel,
    DepartureTask,
    KeyMethod,
    KeyPlace,
    PasswordPlace,
    Property,
    Rules,
    SaunaType,
    TelevisionType,
    Topic,
    WastePlace,
)

BASICS = "perustiedot"
CONTACT = "yhteystiedot"


class FactKind(StrEnum):
    EURO = "euro"
    TIME = "time"
    DAYS = "days"
    PERCENT = "percent"
    MBIT = "mbit"
    COUNT = "count"
    LITERAL = "literal"  # exactly the same text, for example an address
    CHOICE = "choice"
    FLAG = "flag"


@dataclass(frozen=True)
class Fact:
    section: str
    field: str
    value: int | str | bool | time | StrEnum
    kind: FactKind


# --- From models to facts ---

_NUMBER_KINDS = {
    "enintaan": FactKind.COUNT,
    "paikkoja": FactKind.COUNT,
    "vieraita_enintaan": FactKind.COUNT,
    "makuuhuoneita": FactKind.COUNT,
    "maksuton_viimeistaan_vrk": FactKind.DAYS,
    "myohainen_veloitus_prosentti": FactKind.PERCENT,
    "nopeus_mbit": FactKind.MBIT,
}


def _to_fact(section: str, field: str, value: object) -> Fact:
    # bool is a subclass of int and StrEnum of str, so the order of the cases matters.
    match value:
        case bool():
            return Fact(section, field, value, FactKind.FLAG)
        case SaunaType.NONE | TelevisionType.NONE:
            return Fact(section, field, False, FactKind.FLAG)  # "there is no sauna"
        case StrEnum():
            return Fact(section, field, value, FactKind.CHOICE)
        case time():
            return Fact(section, field, value, FactKind.TIME)
        case int() if "maksu_eur" in field:
            return Fact(section, field, value, FactKind.EURO)
        case int():
            kind = _NUMBER_KINDS[field]
            if kind is FactKind.COUNT and value == 0:
                return Fact(section, field, False, FactKind.FLAG)  # "there is no parking"
            return Fact(section, field, value, kind)
        case str():
            return Fact(section, field, value, FactKind.LITERAL)
    raise TypeError(f"{section}.{field}: no fact for {value!r}")


def _model_facts(section: str, model: CorpusModel, names: list[str] | None = None) -> list[Fact]:
    fields = type(model).model_fields
    facts = []
    for name in names or fields:
        value = getattr(model, name)
        for item in value if isinstance(value, list) else [value]:
            if item is not None:
                facts.append(_to_fact(section, str(fields[name].alias), item))
    return facts


def _rule_facts(rules: Rules) -> list[Fact]:
    return [fact for topic, rule in rules.items() for fact in _model_facts(topic.value, rule)]


def company_facts(company: Company) -> list[Fact]:
    """The facts of the company's text: contact details and the common rules."""
    return _model_facts(CONTACT, company.contact) + _rule_facts(company.rules)


def property_facts(prop: Property) -> list[Fact]:
    """The facts of the property's text: its own details and exceptions, no company rules."""
    basics = _model_facts(BASICS, prop, ["address", "max_guests", "bedrooms"])
    return basics + _rule_facts(prop.rules)


# --- Wording. All patterns are searched in lower-case text. ---

# (section, value) -> word stems, one of which must occur in a clause without a negation.
_CHOICES: dict[tuple[str, str], str] = {
    (Topic.KEYS, KeyMethod.CODE_LOCK): r"koodi",
    (Topic.KEYS, KeyPlace.KEY_BOX): r"avainboks|avainlaatik",
    (Topic.KEYS, KeyPlace.RECEPTION): r"vastaanot",
    (Topic.KEYS, KeyPlace.KITCHEN_TABLE): r"keittiön pöy|keittiönpöy|keittiöpöy",
    (Topic.KEYS, KeyPlace.MAIL_SLOT): r"postiluu",
    (Topic.CLEANING, CleaningMethod.INCLUDED): r"sisälty|kuuluu",
    (Topic.CLEANING, CleaningMethod.SELF_OR_FEE): r"\bitse\b|omatoimi",
    (Topic.CLEANING, CleaningMethod.SELF): r"\bitse\b|omatoimi",
    (Topic.CLEANING, DepartureTask.DISHES): r"astia|astioi|tiska|tiski",
    (Topic.CLEANING, DepartureTask.TRASH): r"roska|roski(?:a|en|sta)\b|jäte|jätte",
    (Topic.CLEANING, DepartureTask.SHEETS): r"lakan|liinavaat|vuodevaat",
    (Topic.CLEANING, DepartureTask.VACUUMING): r"imuro",
    (Topic.WASTE, WastePlace.YARD): r"piha",
    (Topic.WASTE, WastePlace.SHELTER): r"jätekato",
    (Topic.WASTE, WastePlace.PARKING_AREA): r"parkkipai|parkkialue|pysäköintipai|pysäköintialue",
    (Topic.WASTE, WastePlace.BASEMENT): r"kellar",
    (Topic.SAUNA, SaunaType.PRIVATE): r"\boma(?!toim)|yksityi",
    (Topic.SAUNA, SaunaType.SHARED): r"yhtei|jaettu",
    (Topic.INTERNET, PasswordPlace.MESSAGE): r"viest",
    (Topic.INTERNET, PasswordPlace.GUEST_FOLDER): r"kansio",
    (Topic.INTERNET, PasswordPlace.ROUTER_LABEL): r"tarra",
    (Topic.TELEVISION, TelevisionType.SMART): r"älytelevis|äly-?tv",
    (Topic.TELEVISION, TelevisionType.BASIC): r"tavalli|perintei",
}

# (section, field) -> word stems that show which clause answers the question.
_FLAGS: dict[tuple[str, str], str] = {
    (BASICS, "makuuhuoneita"): r"makuuhuo",
    (Topic.ARRIVAL, "takaraja"): r"takaraj|viimeistään|mennessä|rajat|rajoit",
    (Topic.ARRIVAL, "aikainen_mahdollinen"): r"aikaisem|aikainen|aikaise|aikaist|aiem",
    (Topic.DEPARTURE, "myohainen_mahdollinen"): r"myöhem|myöhäi|myöhen|myöhäs|pidem",
    (Topic.PETS, "sallittu"): r"lemmik|eläi|koir|kiss",
    (Topic.EXTRA_GUESTS, "sallittu"): r"lisävier|lisähenkil|ylimääräi",
    (Topic.CHILDREN, "vauvansanky"): r"vauvansän|pinnasän",
    (Topic.CHILDREN, "syottotuoli"): r"syöttötuol",
    (Topic.BEDS, "erotettavissa"): r"erot|erill",
    (Topic.BEDS, "pyydettava_etukateen"): r"etukäteen|ennakko|pyyd|pyyt|pyynn",
    (Topic.LINEN, "lakanat_sisaltyy"): r"lakan",
    (Topic.LINEN, "pyyhkeet_sisaltyy"): r"pyyh",
    (Topic.LINEN, "hajusteeton_pesu"): r"hajust",
    (Topic.PARKING, "paikkoja"): r"pysäköin|pysäköid|parkki|autopaik",
    (Topic.PARKING, "varattava_etukateen"): r"etukäteen|ennakko|varata\b|varattava|varaa|varau",
    (Topic.PARKING, "sahkoauton_lataus"): r"lataa|lataus|latauk|ladat|sähköauto",
    (Topic.SAUNA, "tyyppi"): r"saun",
    (Topic.INTERNET, "saatavilla"): r"internet|netti|netin|wi-?fi|verkko|verko",
    (Topic.TELEVISION, "tyyppi"): r"televisi|\btv",
    (Topic.EQUIPMENT, "silitysrauta"): r"silitysrau",
    (Topic.EQUIPMENT, "hiustenkuivaaja"): r"hiustenkuiva",
    (Topic.FIREWOOD, "sisaltyy"): r"polttopu|klapi|klape",
    (Topic.BOAT, "kaytettavissa"): r"vene",
    (Topic.SKI_STORAGE, "saatavilla"): r"suks|säilyty",
}

_FRAGRANCE_FIELD = "hajusteeton_pesu"
_FRAGRANCE = re.compile(_FLAGS[Topic.LINEN, _FRAGRANCE_FIELD])
_FRAGRANCE_FREE = re.compile(r"hajusteet(?:on|tom)|hajustama(?:ton|ttom)")

_WITHOUT_FEE = r"ilman (?:erillistä |eri )?(?:lisä)?maksua"
# "Without a fee" is not a negation: "the boat is available without a fee".
_NEGATION = re.compile(
    rf"(?!{_WITHOUT_FEE})\b(ei|eivät|emme|et|ettei|eikä|eivätkä|emmekä|älä|älkää|ilman|erikseen)\b|kiellet"
)
_FREE = re.compile(rf"maksut|ilmai|veloituksetta|{_WITHOUT_FEE}")


# --- Clauses and numbers ---

_MARKER = re.compile(r"<!--\s*aihe:\s*(.*?)\s*-->")
_HEADING = re.compile(r"^#.*$", re.MULTILINE)
# A sentence ends at . ! ? before white space (so not inside 16.00), at an empty line or at a
# new list item.
_SENTENCE_END = re.compile(r"[.!?]\s+|\n\s*\n|\n(?=\s*[-*] )")
_CLAUSE_END = re.compile(
    r"[,;]\s|\s[\u2013\u2014-]\s|\b(?:mutta|vaan)\b|(?=\b(?:eikä|eivätkä|emmekä)\b)"
)

_NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
_START = r"(?<![\w.,:])"  # not in the middle of a word or of a longer number
_END = r"(?!\d|[.,:]\d)"  # a full stop after the number is fine, 15.50 is not
_NO_UNIT = r"(?!\s?(?:€|eur|%|prosent|vrk|vuorok|päiv|mbit))"


def _clauses(body: str) -> list[str]:
    """Split into clauses, so that a negation concerns only the things in its own clause.

    "The cot is here, there is no high chair" gives two. A clause of a single word is the start
    of a list ("sheets, blankets and towels are not included") and is joined to the next one.
    """
    clauses = []
    for sentence in _SENTENCE_END.split(_HEADING.sub("\n", body).lower()):
        pending = ""
        for part in _CLAUSE_END.split(sentence):
            pending = f"{pending} {part.strip()}".strip()
            if " " in part.strip():
                clauses.append(pending)
                pending = ""
        if pending:
            clauses.append(pending)
    return clauses


def _number_pattern(fact: Fact) -> str:
    """The accepted ways to write a number, a time or a literal text."""
    value = fact.value
    if isinstance(value, time):
        full = rf"{_START}0?{value.hour}[.:]{value.minute:02d}{_END}{_NO_UNIT}"
        if value.minute:
            return full
        return rf"{full}|\b(?:klo|kello)\s0?{value.hour}{_END}{_NO_UNIT}"
    match fact.kind:
        case FactKind.LITERAL:
            words = r"\s+".join(re.escape(word) for word in str(value).lower().split())
            return rf"(?<!\w){words}(?!\w)"
        case FactKind.EURO:
            unit = r"\s?(?:€|euro)"
        case FactKind.DAYS:
            unit = r"\s?(?:vrk|vuorokau|päiv)"
        case FactKind.PERCENT:
            unit = r"\s?(?:%|prosent)"
        case FactKind.MBIT:
            unit = r"\s?mbit"
        case _:
            unit = _END + _NO_UNIT
    return rf"{_START}{value}{unit}"


def _flag_value(fact: Fact, clause: str) -> bool | None:
    """What the clause says about the flag, or None if it is about something else."""
    if re.search(_FLAGS[fact.section, fact.field], clause) is None:
        return None
    says_yes = _NEGATION.search(clause) is None
    about_fragrance = _FRAGRANCE.search(clause) is not None
    if fact.field == _FRAGRANCE_FIELD:
        # "Without fragrances" is a yes and "scented" a no, unlike "fragrance-free".
        return says_yes if _FRAGRANCE_FREE.search(clause) else not says_yes
    if fact.section == Topic.LINEN and about_fragrance:
        return None  # how the sheets are washed does not tell whether they are included
    return says_yes


def _problem(fact: Fact, body: str) -> str | None:
    """Explain what is missing if the section does not state the fact."""
    where = f"{fact.section}.{fact.field}"
    if fact.kind is FactKind.FLAG:
        # Look the words up first, so that a field without any is an error, not a problem.
        words = _FLAGS[fact.section, fact.field]
        answers = {_flag_value(fact, clause) for clause in _clauses(body)}
        if fact.field == _FRAGRANCE_FIELD and answers >= {True, False}:
            # Allergic guests rely on this one. For other fields a correct text often seems to
            # contradict itself ("one pet is welcome, a second one is not"), so it is allowed.
            return f"{where}: the text says both that the washing is fragrance-free and that not"
        if fact.value in answers:
            return None
        answer = "yes, in a clause without a negation" if fact.value else "no, with a negation"
        return f"{where}: expected the answer {answer} (word stems: {words})"
    if fact.kind is FactKind.CHOICE:
        words = _CHOICES[fact.section, str(fact.value)]
        for clause in _clauses(body):
            if re.search(words, clause) and _NEGATION.search(clause) is None:
                return None
        return f"{where}: expected '{fact.value}' in a clause without a negation (stems: {words})"
    if fact.kind is FactKind.EURO and fact.value == 0:
        if _FREE.search(body.lower()):
            return None
        return f"{where}: expected maksuton, ilmainen, veloituksetta or ilman lisämaksua"
    if re.search(_number_pattern(fact), body.lower()):
        return None
    shown = f"{fact.value:%H.%M}" if isinstance(fact.value, time) else fact.value
    return f"{where}: expected {shown} ({fact.kind.value})"


def _unknown_numbers(body: str, facts: list[Fact], allowed_text: str) -> list[str]:
    """Numbers that no fact explains. A known number with a wrong unit is unknown too."""
    lowered = body.lower()
    explained = [
        match.span()
        for fact in facts
        if fact.kind not in (FactKind.FLAG, FactKind.CHOICE)
        for match in re.finditer(_number_pattern(fact), lowered)
    ]
    allowed = set(_NUMBER.findall(allowed_text))
    return [
        number.group()
        for number in _NUMBER.finditer(lowered)
        if number.group() not in allowed
        and not any(start <= number.start() and number.end() <= end for start, end in explained)
    ]


# --- Texts ---


def _split(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Return the text before the first marker and every (topic, body) in order."""
    intro, *rest = _MARKER.split(text)
    return intro, [(topic, body.strip()) for topic, body in zip(rest[::2], rest[1::2], strict=True)]


def split_sections(text: str) -> dict[str, str]:
    """Map the topic of each ``<!-- aihe: ... -->`` marker to the text that follows it."""
    return dict(_split(text)[1])


def check_text(text: str, facts: list[Fact], allowed_text: str = "") -> list[str]:
    """Return the problems of a generated text; an empty list means that it is accepted.

    Numbers in ``allowed_text`` (such as the property's address) are accepted in the section of
    basic details in addition to the facts. The section about extra guests may repeat the maximum
    number of guests, because the two belong together ("no extra guests, 10 is the maximum").
    """
    intro, sections = _split(text)
    bodies = dict(sections)
    expected = list(dict.fromkeys(fact.section for fact in facts))
    counts = Counter(topic for topic, _ in sections)

    max_guests = [f for f in facts if (f.section, f.field) == (BASICS, "vieraita_enintaan")]

    problems = [f"{name}: section is missing" for name in expected if name not in bodies]
    problems += [f"{name}: section occurs twice or more" for name, n in counts.items() if n > 1]
    problems += [f"{name}: unexpected section" for name in bodies if name not in expected]
    problems += [f"number {number} before the first section" for number in _NUMBER.findall(intro)]
    for name in expected:
        if name not in bodies:
            continue
        own_facts = [fact for fact in facts if fact.section == name]
        found = (_problem(fact, bodies[name]) for fact in own_facts)
        problems += [problem for problem in found if problem is not None]
        repeatable = max_guests if name == Topic.EXTRA_GUESTS else []
        allowed = allowed_text if name in (BASICS, CONTACT) else ""
        problems += [
            f"{name}: number {number} is not in the data (or has a wrong unit)"
            for number in _unknown_numbers(bodies[name], own_facts + repeatable, allowed)
        ]
    return problems
