from datetime import time
from enum import StrEnum
from typing import Any, get_args

import pytest

from guest_rag.corpus.facts import (
    Fact,
    FactKind,
    check_text,
    company_facts,
    property_facts,
    split_sections,
)
from guest_rag.corpus.loader import CORPUS_DIR, load_corpus
from guest_rag.corpus.models import (
    CleaningMethod,
    DepartureTask,
    KeyPlace,
    Property,
    Rules,
    SaunaType,
    WastePlace,
)


def section(name: str, body: str) -> str:
    return f"<!-- aihe: {name} -->\n## Otsikko\n\n{body}\n"


def euro(value: int, topic: str = "lemmikit") -> Fact:
    return Fact(topic, "maksu_eur_yo", value, FactKind.EURO)


def flag(topic: str, field: str, value: bool) -> Fact:
    return Fact(topic, field, value, FactKind.FLAG)


def passes(body: str, *facts: Fact) -> bool:
    return check_text(section(facts[0].section, body), list(facts)) == []


def make_property(rules: dict[str, Any], **basics: Any) -> Property:
    data = {
        "slug": "testi",
        "nimi": "Testi",
        "alkupera": "kasin",
        "osoite": "Rantatie 12, Hopeajärvi",
        "vieraita_enintaan": 6,
        "makuuhuoneita": 2,
        "kuvaus": "Hirsimökki rannalla.",
        "saannot": rules,
    }
    return Property.model_validate(data | basics)


FEE = euro(15)
START = Fact("saapuminen", "alkaen", time(16), FactKind.TIME)
MORNING = Fact("hiljaisuus", "paattyy", time(7), FactKind.TIME)
HALF_PAST = Fact("hiljaisuus", "alkaa", time(22, 30), FactKind.TIME)
DAYS = Fact("peruutus", "maksuton_viimeistaan_vrk", 14, FactKind.DAYS)
PERCENT = Fact("peruutus", "myohainen_veloitus_prosentti", 50, FactKind.PERCENT)
SPEED = Fact("internet", "nopeus_mbit", 100, FactKind.MBIT)
LIMIT = Fact("lemmikit", "enintaan", 2, FactKind.COUNT)
PHONE = Fact("yhteystiedot", "puhelin", "000 123 4567", FactKind.LITERAL)


@pytest.mark.parametrize(
    ("fact", "body"),
    [
        (FEE, "Maksu on 15 € yöltä."),
        (FEE, "Maksu on 15€."),
        (FEE, "Maksu on 15\u00a0€/yö."),
        (FEE, "Se maksaa 15 euroa."),
        (FEE, "Veloitamme 15 euron maksun."),
        (START, "Tervetuloa 16.00."),
        (START, "Tervetuloa 16:00 alkaen."),
        (START, "Tervetuloa klo 16."),
        (START, "Tervetuloa kello 16 alkaen."),
        (START, "Klo 16.00 alkaen."),
        (MORNING, "Hiljaisuus päättyy klo 7.00."),
        (MORNING, "Hiljaisuus päättyy klo 07.00."),
        (MORNING, "Hiljaisuus päättyy klo 7."),
        (HALF_PAST, "Hiljaisuus alkaa klo 22.30."),
        (DAYS, "Peru viimeistään 14 vrk ennen."),
        (DAYS, "Peru viimeistään 14 vuorokautta ennen."),
        (DAYS, "Peru viimeistään 14 päivää ennen."),
        (PERCENT, "Veloitamme 50 %."),
        (PERCENT, "Veloitamme 50% hinnasta."),
        (PERCENT, "Veloitamme 50 prosenttia."),
        (SPEED, "Nopeus on 100 Mbit/s."),
        (LIMIT, "Enintään 2 lemmikkiä."),
        (LIMIT, "Lemmikkejä saa olla enintään 2."),
        (PHONE, "Soita 000 123 4567."),
        (PHONE, "Soita 000 123\n4567."),
    ],
)
def test_accepted_forms(fact: Fact, body: str) -> None:
    assert check_text(section(fact.section, body), [fact]) == []


@pytest.mark.parametrize("amount", ["115 €", "15,50 €", "0,15 €", "15.50 €", "150 €"])
def test_number_inside_other_number_does_not_count(amount: str) -> None:
    problems = check_text(section("lemmikit", f"Maksu on {amount}."), [FEE])
    assert any("maksu_eur_yo" in problem for problem in problems)


def test_fact_in_wrong_section_does_not_count() -> None:
    text = section("lemmikit", "Maksu peritään.") + section("pysakointi", "Maksu on 15 €.")
    parking = Fact("pysakointi", "maksu_eur_vrk", 15, FactKind.EURO)
    problems = check_text(text, [FEE, parking])
    assert len(problems) == 1
    assert "lemmikit.maksu_eur_yo" in problems[0]


@pytest.mark.parametrize(
    ("fact", "body"),
    [
        (DAYS, "Peru viimeistään 14 €."),
        (FEE, "Maksu on 15 %."),
        (LIMIT, "Maksu on 2 €."),
        (START, "Maksu on 16.00 €."),
        (START, "Tuloaika on 16."),
        (HALF_PAST, "Hiljaisuus alkaa klo 22."),
    ],
)
def test_wrong_unit_does_not_count(fact: Fact, body: str) -> None:
    problems = check_text(section(fact.section, body), [fact])
    assert any(fact.field in problem for problem in problems)


def test_unknown_number_is_reported() -> None:
    problems = check_text(section("lemmikit", "Maksu on 15 € ja siivous 20 €."), [FEE])
    assert len(problems) == 1
    assert "20" in problems[0]


def test_known_number_with_wrong_unit_is_reported_as_unknown() -> None:
    problems = check_text(section("lemmikit", "Maksu on 15 € ja 15 %."), [FEE])
    assert len(problems) == 1
    assert "15" in problems[0]


def test_numbers_from_allowed_text_are_accepted_in_basics() -> None:
    allowed = "Rantatie 12, Hopeajärvi"
    guests = Fact("perustiedot", "vieraita_enintaan", 6, FactKind.COUNT)
    basics = section("perustiedot", "Osoite on Rantatie 12. Tilaa on 6 vieraalle.")
    assert check_text(basics, [guests], allowed) == []

    elsewhere = basics + section("lemmikit", "Maksu on 15 €. Tule osoitteeseen Rantatie 12.")
    problems = check_text(elsewhere, [guests, FEE], allowed)
    assert len(problems) == 1
    assert "lemmikit" in problems[0]
    assert "12" in problems[0]


def test_missing_duplicate_and_unexpected_sections_are_reported() -> None:
    sauna = Fact("sauna", "tyyppi", SaunaType.PRIVATE, FactKind.CHOICE)
    pets = section("lemmikit", "Maksu on 15 €.")
    problems = check_text(pets + pets + section("vene", "Vene on rannassa."), [FEE, sauna])
    assert len(problems) == 3
    assert any("sauna" in p and "missing" in p for p in problems)
    assert any("lemmikit" in p and "twice" in p for p in problems)
    assert any("vene" in p and "unexpected" in p for p in problems)


def test_text_before_first_marker_may_not_contain_numbers() -> None:
    pets = section("lemmikit", "Maksu on 15 €.")
    assert check_text("# Haapala\n\n" + pets, [FEE]) == []
    problems = check_text("# Haapala, 15 €\n\n" + pets, [FEE])
    assert len(problems) == 1
    assert "15" in problems[0]


COT = flag("lapset", "vauvansanky", True)
NO_CHAIR = flag("lapset", "syottotuoli", False)


@pytest.mark.parametrize(
    "body",
    [
        "Vauvansänky löytyy, syöttötuolia ei ole.",
        "Vauvansänky löytyy. Syöttötuolia ei ole.",
        "Syöttötuolia ei ole, mutta vauvansängyn saa lainaksi.",
        "- Vauvansänky löytyy\n- Syöttötuolia ei ole",
        "Vauvansänky löytyy eikä syöttötuolia ole.",
        "Vauvansänky löytyy \u2013 syöttötuolia ei ole.",
    ],
)
def test_flags_are_checked_per_keyword(body: str) -> None:
    assert passes(body, COT, NO_CHAIR)
    no_cot, chair = flag("lapset", "vauvansanky", False), flag("lapset", "syottotuoli", True)
    problems = check_text(section("lapset", body), [no_cot, chair])
    assert len(problems) == 2


def test_one_negation_covers_a_list() -> None:
    body = "Lakanat, peitteet ja pyyhkeet eivät sisälly hintaan."
    sheets, towels = "lakanat_sisaltyy", "pyyhkeet_sisaltyy"
    assert passes(body, flag("liinavaatteet", sheets, False), flag("liinavaatteet", towels, False))
    assert not passes(body, flag("liinavaatteet", sheets, True))


def test_heading_does_not_count_as_an_answer() -> None:
    text = "<!-- aihe: vene -->\n## Vene\n\nKysy lisää isännältä.\n"
    assert len(check_text(text, [flag("vene", "kaytettavissa", True)])) == 1


@pytest.mark.parametrize(
    ("fact", "right", "wrong"),
    [
        (
            Fact("jatteet", "paikka", WastePlace.SHELTER, FactKind.CHOICE),
            "Roskikset ovat jätekatoksessa.",
            "Roskikset ovat kellarissa.",
        ),
        (
            Fact("avaimet", "nouto", KeyPlace.RECEPTION, FactKind.CHOICE),
            "Avaimen saa vastaanotosta.",
            "Avaimen saa postiluukusta.",
        ),
        (
            Fact("avaimet", "palautus", KeyPlace.KITCHEN_TABLE, FactKind.CHOICE),
            "Jätä avain keittiön pöydälle.",
            "Jätä avain vastaanottoon.",
        ),
        (
            Fact("loppusiivous", "tapa", CleaningMethod.INCLUDED, FactKind.CHOICE),
            "Loppusiivous sisältyy hintaan.",
            "Loppusiivous ei sisälly hintaan.",
        ),
        (
            Fact("loppusiivous", "lahtotehtavat", DepartureTask.VACUUMING, FactKind.CHOICE),
            "Imuroi lattiat.",
            "Vie roskat.",
        ),
        (
            Fact("jatteet", "paikka", WastePlace.BASEMENT, FactKind.CHOICE),
            "Roskikset eivät ole pihalla vaan kellarissa.",
            "Roskikset eivät ole kellarissa vaan pihalla.",
        ),
    ],
)
def test_choice_accepts_inflected_forms(fact: Fact, right: str, wrong: str) -> None:
    assert passes(right, fact)
    assert not passes(wrong, fact)


@pytest.mark.parametrize(
    ("body", "fragrance_free"),
    [
        ("Tekstiilit on pesty hajusteettomasti.", True),
        ("Tekstiilit on pesty ilman hajusteita.", True),
        ("Pesuaine on hajusteeton.", True),
        ("Pesussa ei käytetä hajusteita.", True),
        ("Pesuaine on hajustamaton.", True),
        ("Tekstiilit pestään hajustamattomalla pesuaineella.", True),
        ("Pesuaine ei ole hajustamatonta.", False),
        ("Pesuaine on hajustettua.", False),
        ("Tekstiilejä ei ole pesty hajusteettomasti.", False),
        ("Pesuaineessa on hajusteita.", False),
    ],
)
def test_fragrance_free_wording(body: str, fragrance_free: bool) -> None:
    assert passes(body, flag("liinavaatteet", "hajusteeton_pesu", fragrance_free))
    assert not passes(body, flag("liinavaatteet", "hajusteeton_pesu", not fragrance_free))


@pytest.mark.parametrize(
    ("task", "body"),
    [
        (DepartureTask.DISHES, "Huolehdi ennen lähtöä astioista."),
        (DepartureTask.DISHES, "Muista astioiden pesu."),
        (DepartureTask.TRASH, "Huolehdi ennen lähtöä roskista."),
        (DepartureTask.TRASH, "Muista roskien vienti."),
    ],
)
def test_departure_tasks_in_plural_forms(task: DepartureTask, body: str) -> None:
    assert passes(body, Fact("loppusiivous", "lahtotehtavat", task, FactKind.CHOICE))


def test_place_of_bins_is_not_a_departure_task() -> None:
    trash = Fact("loppusiivous", "lahtotehtavat", DepartureTask.TRASH, FactKind.CHOICE)
    assert not passes("Roskikset ovat pihalla.", trash)


@pytest.mark.parametrize(
    ("body", "has_deadline"),
    [
        ("Ole perillä klo 21.00 mennessä.", True),
        ("Saapumisaikaa ei ole rajattu.", False),
        ("Saapumisaikaa ei ole rajoitettu.", False),
    ],
)
def test_arrival_deadline_wording(body: str, has_deadline: bool) -> None:
    clock = Fact("saapuminen", "takaraja_klo", time(21), FactKind.TIME)
    facts = [clock] if has_deadline else []
    assert passes(body, flag("saapuminen", "takaraja", has_deadline), *facts)
    assert not passes(body, flag("saapuminen", "takaraja", not has_deadline), *facts)


def test_maximum_number_of_guests_may_be_repeated_with_extra_guests() -> None:
    guests = Fact("perustiedot", "vieraita_enintaan", 10, FactKind.COUNT)
    no_extra = flag("lisavieraat", "sallittu", False)
    basics = section("perustiedot", "Tilaa on 10 vieraalle.")

    def problems(body: str) -> list[str]:
        return check_text(basics + section("lisavieraat", body), [guests, no_extra])

    assert problems("Lisävieraita ei voi ottaa, sillä vieraita saa olla enintään 10.") == []
    assert len(problems("Lisävieraita ei voi ottaa, sillä vieraita saa olla enintään 11.")) == 1
    assert len(problems("Lisävieraita ei voi ottaa, ja maksu on 10 €.")) == 1


def test_contradicting_fragrance_claims_are_rejected() -> None:
    """From a real text: neither clause has a negation, so one of them always seemed to fit."""
    body = "Pesuaine on hajustettua, mutta hajusteeton pesu on poissa valikoimasta."
    assert not passes(body, flag("liinavaatteet", "hajusteeton_pesu", True))


def test_washing_does_not_answer_whether_linen_is_included() -> None:
    body = "Lakanat eivät sisälly hintaan. Lakanat on pesty hajusteettomasti."
    assert passes(body, flag("liinavaatteet", "lakanat_sisaltyy", False))
    assert not passes(body, flag("liinavaatteet", "lakanat_sisaltyy", True))


def test_zero_price_requires_free_wording() -> None:
    free = euro(0)
    for word in ("maksutonta", "ilmaista", "mahdollista veloituksetta", "ilmaista (0 €)"):
        assert passes(f"Se on {word}.", free)
    assert not passes("Hinta on 0 €.", free)
    assert not passes("Hinta kerrotaan myöhemmin.", free)


@pytest.mark.parametrize("words", ["ilman lisämaksua", "ilman erillistä maksua", "ilman maksua"])
def test_without_a_fee_means_free_and_is_not_a_negation(words: str) -> None:
    boat, price = flag("vene", "kaytettavissa", True), Fact("vene", "maksu", 0, FactKind.EURO)
    assert passes(f"Vene on käytettävissäsi {words}.", boat, price)
    assert not passes(f"Venettä ei saa käyttää {words}.", boat)


def rule_fields() -> list[tuple[str, str, set[type]]]:
    """(topic, YAML key, possible Python types) of every field of every topic model."""

    def types(annotation: Any) -> set[type]:
        if isinstance(annotation, type):
            return {annotation}
        return {t for arg in get_args(annotation) for t in types(arg)}

    result = []
    for topic_field in Rules.model_fields.values():
        model = next(t for t in get_args(topic_field.annotation) if t is not type(None))
        for field in model.model_fields.values():
            result.append((str(topic_field.alias), str(field.alias), types(field.annotation)))
    return result


def test_every_choice_and_flag_has_a_pattern() -> None:
    checked = 0
    for topic, field, types in rule_fields():
        facts = [flag(topic, field, value) for value in (True, False) if bool in types]
        for enum in (t for t in types if issubclass(t, StrEnum)):
            facts += [Fact(topic, field, v, FactKind.CHOICE) for v in enum if v != "ei"]
        for fact in facts:  # a missing pattern would raise KeyError
            assert len(check_text(section(topic, "Teksti."), [fact])) == 1
            checked += 1
    assert checked > 60


def test_every_rule_field_becomes_a_fact() -> None:
    """Uses the committed data set, where every field has a value somewhere."""
    seen: set[tuple[str, str]] = set()
    for corpus in load_corpus(CORPUS_DIR):
        for facts in [company_facts(corpus.company), *map(property_facts, corpus.properties)]:
            check_text("", facts)
            seen |= {(fact.section, fact.field) for fact in facts}
    assert seen >= {(topic, field) for topic, field, _ in rule_fields()}
    assert {(s, f) for s, f in seen if s in ("perustiedot", "yhteystiedot")} == {
        ("perustiedot", "osoite"),
        ("perustiedot", "vieraita_enintaan"),
        ("perustiedot", "makuuhuoneita"),
        ("yhteystiedot", "puhelin"),
        ("yhteystiedot", "sahkoposti"),
    }


def test_nothing_available_is_a_negative_answer() -> None:
    prop = make_property(
        {"sauna": {"tyyppi": "ei"}, "televisio": {"tyyppi": "ei"}, "pysakointi": {"paikkoja": 0}},
        makuuhuoneita=0,
    )
    text = (
        section(
            "perustiedot",
            "Osoite on Rantatie 12, Hopeajärvi. Tilaa on 6 vieraalle. "
            "Erillistä makuuhuonetta ei ole.",
        )
        + section("sauna", "Saunaa ei ole.")
        + section("televisio", "Televisiota ei ole.")
        + section("pysakointi", "Pysäköintipaikkaa ei ole.")
    )
    assert check_text(text, property_facts(prop)) == []
    wrong = text.replace("Saunaa ei ole", "Sauna löytyy")
    assert len(check_text(wrong, property_facts(prop))) == 1


def test_split_sections() -> None:
    text = "# Nimi\n<!-- aihe: vene -->\nVene.\n<!-- aihe: sauna -->\nSauna.\n"
    assert split_sections(text) == {"vene": "Vene.", "sauna": "Sauna."}


def test_natural_property_text_passes() -> None:
    prop = make_property(
        {
            "saapuminen": {
                "alkaen": "16:00",
                "takaraja": True,
                "takaraja_klo": "22:00",
                "aikainen_mahdollinen": True,
                "aikainen_aikaisintaan": "13:00",
                "aikainen_maksu_eur": 20,
            },
            "lemmikit": {"sallittu": False},
            "pysakointi": {
                "paikkoja": 2,
                "varattava_etukateen": False,
                "maksu_eur_vrk": 0,
                "sahkoauton_lataus": False,
            },
            "internet": {
                "saatavilla": True,
                "nopeus_mbit": 50,
                "maksu_eur_vrk": 0,
                "salasana_loytyy": "reitittimen_tarra",
            },
        }
    )
    text = """\
# Testi

<!-- aihe: perustiedot -->
## Tervetuloa

Mökki sijaitsee osoitteessa Rantatie 12, Hopeajärvi. Mökissä on 2 makuuhuonetta, ja sinne
mahtuu enintään 6 vierasta.

<!-- aihe: saapuminen -->
## Milloin voit tulla?

Mökki on valmiina klo 16.00 alkaen, ja toivomme sinun saapuvan viimeistään klo 22.00. Aikaisempi
saapuminen onnistuu aikaisintaan klo 13.00, ja se maksaa 20 €.

<!-- aihe: lemmikit -->
## Lemmikit

Valitettavasti lemmikit eivät ole tervetulleita tähän mökkiin.

<!-- aihe: pysakointi -->
## Auto

Pihassa on 2 autopaikkaa. Pysäköinti on maksutonta, eikä paikkaa tarvitse varata etukäteen.
Sähköautoa ei voi ladata mökillä.

<!-- aihe: internet -->
## Netti

Mökissä on 50 Mbit/s wifi, joka on ilmainen. Salasana on reitittimen tarrassa.
"""
    facts = property_facts(prop)
    assert check_text(text, facts) == []
    for right, wrong in [
        ("klo 13.00", "klo 12.00"),
        ("20 €", "25 €"),
        ("eivät ole tervetulleita", "ovat tervetulleita"),
        ("on maksutonta", "maksaa erikseen"),
        ("ei voi ladata", "voi ladata"),
        ("reitittimen tarrassa", "opaskansiossa"),
    ]:
        assert check_text(text.replace(right, wrong), facts), wrong
