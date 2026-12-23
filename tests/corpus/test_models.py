from datetime import time
from typing import Any

import pytest
from pydantic import ValidationError

from guest_rag.corpus.models import (
    ArrivalRule,
    BedsRule,
    BoatRule,
    ChildrenRule,
    CleaningRule,
    Contact,
    CorpusModel,
    DepartureRule,
    EquipmentRule,
    ExtraGuestsRule,
    FirewoodRule,
    InternetRule,
    KeysRule,
    LinenRule,
    ParkingRule,
    PetsRule,
    Property,
    QuietHoursRule,
    Rules,
    SaunaRule,
    SkiStorageRule,
    TelevisionRule,
    TelevisionType,
    Topic,
)

ARRIVAL = {"alkaen": "16:00", "takaraja": False, "aikainen_mahdollinen": False}
EARLY = {"aikainen_mahdollinen": True, "aikainen_aikaisintaan": "13:00", "aikainen_maksu_eur": 20}
DEPARTURE = {"viimeistaan": "11:00", "myohainen_mahdollinen": False}
LATE = {"myohainen_mahdollinen": True, "myohainen_viimeistaan": "14:00", "myohainen_maksu_eur": 0}


def assert_rejected(model: type[CorpusModel], data: dict[str, Any], *expected: str) -> None:
    """The data is invalid, and the message mentions every expected text."""
    with pytest.raises(ValidationError) as error:
        model.model_validate(data)
    for text in expected:
        assert text in str(error.value)


def test_allowed_pets_require_fee_and_limit() -> None:
    assert_rejected(PetsRule, {"sallittu": True}, "maksu_eur_yo", "enintaan")
    rule = PetsRule.model_validate({"sallittu": True, "maksu_eur_yo": 0, "enintaan": 2})
    assert (rule.allowed, rule.fee_eur_per_night, rule.max_count) == (True, 0, 2)


def test_forbidden_pets_reject_fee() -> None:
    assert PetsRule.model_validate({"sallittu": False}).fee_eur_per_night is None
    assert_rejected(PetsRule, {"sallittu": False, "maksu_eur_yo": 15}, "maksu_eur_yo")


def test_cleaning_fee_only_when_guest_can_buy_it() -> None:
    tasks = {"lahtotehtavat": ["astiat", "roskat"]}
    CleaningRule.model_validate({"tapa": "itse_tai_maksu", "maksu_eur": 90, **tasks})
    assert_rejected(CleaningRule, {"tapa": "itse_tai_maksu", **tasks}, "maksu_eur")
    for method in ("sisaltyy", "itse"):
        CleaningRule.model_validate({"tapa": method, **tasks})
        assert_rejected(CleaningRule, {"tapa": method, "maksu_eur": 90, **tasks}, "maksu_eur")


def test_early_arrival_needs_time_and_fee() -> None:
    rule = ArrivalRule.model_validate(ARRIVAL | EARLY)
    assert (rule.early_from, rule.early_fee_eur) == (time(13), 20)
    assert_rejected(
        ArrivalRule,
        ARRIVAL | {"aikainen_mahdollinen": True},
        "aikainen_aikaisintaan",
        "aikainen_maksu_eur",
    )
    assert_rejected(ArrivalRule, ARRIVAL | {"aikainen_maksu_eur": 20}, "aikainen_maksu_eur")


def test_late_departure_needs_time_and_fee() -> None:
    assert DepartureRule.model_validate(DEPARTURE | LATE).late_until == time(14)
    assert_rejected(
        DepartureRule,
        DEPARTURE | {"myohainen_mahdollinen": True},
        "myohainen_viimeistaan",
        "myohainen_maksu_eur",
    )
    assert_rejected(DepartureRule, DEPARTURE | {"myohainen_maksu_eur": 0}, "myohainen_maksu_eur")


def test_arrival_times_must_be_in_order() -> None:
    too_early = ARRIVAL | EARLY | {"aikainen_aikaisintaan": "17:00"}
    assert_rejected(ArrivalRule, too_early, "aikainen_aikaisintaan must be before alkaen")
    deadline = ARRIVAL | {"takaraja": True, "takaraja_klo": "15:00"}
    assert_rejected(ArrivalRule, deadline, "alkaen must be before takaraja_klo")


def test_departure_times_must_be_in_order() -> None:
    late = DEPARTURE | LATE | {"myohainen_viimeistaan": "11:00"}
    assert_rejected(DepartureRule, late, "viimeistaan must be before myohainen_viimeistaan")


def test_arrival_deadline_requires_time_only_when_set() -> None:
    ArrivalRule.model_validate(ARRIVAL | {"takaraja": True, "takaraja_klo": "22:00"})
    assert_rejected(ArrivalRule, ARRIVAL | {"takaraja": True}, "takaraja_klo")
    assert_rejected(ArrivalRule, ARRIVAL | {"takaraja_klo": "22:00"}, "takaraja_klo")


def test_code_lock_rejects_key_places_and_others_require_them() -> None:
    places = {"nouto": "avainboksi", "palautus": "keittion_poyta"}
    KeysRule.model_validate({"tapa": "koodilukko"})
    KeysRule.model_validate({"tapa": "avainboksi", **places})
    assert_rejected(KeysRule, {"tapa": "koodilukko", **places}, "nouto", "palautus")
    assert_rejected(KeysRule, {"tapa": "vastaanotto"}, "nouto", "palautus")
    assert_rejected(KeysRule, {"tapa": "avainboksi", **places, "nouto": "naapuri"}, "nouto")


@pytest.mark.parametrize(("sheets", "towels"), [(True, False), (False, True), (False, False)])
def test_linen_fee_required_when_sheets_or_towels_missing(sheets: bool, towels: bool) -> None:
    data = {"lakanat_sisaltyy": sheets, "pyyhkeet_sisaltyy": towels, "hajusteeton_pesu": True}
    LinenRule.model_validate(data | {"maksu_eur_hlo": 18})
    assert_rejected(LinenRule, data, "maksu_eur_hlo")


def test_linen_fee_rejected_when_everything_is_included() -> None:
    data = {"lakanat_sisaltyy": True, "pyyhkeet_sisaltyy": True, "hajusteeton_pesu": False}
    LinenRule.model_validate(data)
    assert_rejected(LinenRule, data | {"maksu_eur_hlo": 18}, "maksu_eur_hlo")


def test_no_parking_spaces_rejects_details() -> None:
    details = {"varattava_etukateen": True, "maksu_eur_vrk": 12, "sahkoauton_lataus": False}
    ParkingRule.model_validate({"paikkoja": 2, **details})
    ParkingRule.model_validate({"paikkoja": 0})
    assert_rejected(ParkingRule, {"paikkoja": 0, **details}, *details)
    assert_rejected(ParkingRule, {"paikkoja": 1}, *details)


def test_no_sauna_rejects_fee() -> None:
    SaunaRule.model_validate({"tyyppi": "ei"})
    SaunaRule.model_validate({"tyyppi": "yhteinen", "maksu_eur_kerta": 10})
    assert_rejected(SaunaRule, {"tyyppi": "ei", "maksu_eur_kerta": 10}, "maksu_eur_kerta")
    assert_rejected(SaunaRule, {"tyyppi": "oma"}, "maksu_eur_kerta")


@pytest.mark.parametrize(
    ("model", "flag", "value_when_used", "details"),
    [
        (
            InternetRule,
            "saatavilla",
            True,
            {"nopeus_mbit": 100, "maksu_eur_vrk": 0, "salasana_loytyy": "opaskansio"},
        ),
        (FirewoodRule, "sisaltyy", False, {"maksu_eur_sakki": 9}),
        (BoatRule, "kaytettavissa", True, {"maksu_eur_vrk": 0}),
        (SkiStorageRule, "saatavilla", True, {"maksu_eur_vrk": 5}),
        (ExtraGuestsRule, "sallittu", True, {"enintaan": 2, "maksu_eur_hlo_yo": 25}),
        (BedsRule, "erotettavissa", True, {"pyydettava_etukateen": True}),
    ],
)
def test_conditional_fields_of_other_topics(
    model: type[CorpusModel], flag: str, value_when_used: bool, details: dict[str, Any]
) -> None:
    model.model_validate({flag: value_when_used, **details})
    model.model_validate({flag: not value_when_used})
    assert_rejected(model, {flag: value_when_used}, *details)
    assert_rejected(model, {flag: not value_when_used, **details}, *details)


def test_children_items_are_independent() -> None:
    rule = ChildrenRule.model_validate({"vauvansanky": True, "syottotuoli": False})
    assert (rule.cot, rule.high_chair) == (True, False)


def test_linen_must_say_whether_wash_is_fragrance_free() -> None:
    data = {"lakanat_sisaltyy": True, "pyyhkeet_sisaltyy": True}
    assert_rejected(LinenRule, data, "hajusteeton_pesu")
    rule = LinenRule.model_validate(data | {"hajusteeton_pesu": True})
    assert rule.fragrance_free is True


def test_television_type_is_known() -> None:
    assert TelevisionRule.model_validate({"tyyppi": "alytelevisio"}).type is TelevisionType.SMART
    TelevisionRule.model_validate({"tyyppi": "tavallinen"})
    TelevisionRule.model_validate({"tyyppi": "ei"})
    assert_rejected(TelevisionRule, {"tyyppi": True}, "tyyppi")


def test_equipment_items_are_independent() -> None:
    rule = EquipmentRule.model_validate({"silitysrauta": True, "hiustenkuivaaja": False})
    assert (rule.iron, rule.hair_dryer) == (True, False)
    assert_rejected(EquipmentRule, {"silitysrauta": True}, "hiustenkuivaaja")


def test_clock_time_rejects_integer() -> None:
    # What PyYAML makes of an unquoted 22:00.
    assert_rejected(QuietHoursRule, {"alkaa": 1320, "paattyy": "07:00"}, "alkaa", "quote the time")


@pytest.mark.parametrize("text", ["24:30", "7:00", "klo 22", "22.00", "22:00:00", ""])
def test_clock_time_rejects_invalid_text(text: str) -> None:
    assert_rejected(QuietHoursRule, {"alkaa": text, "paattyy": "07:00"}, "HH:MM")


@pytest.mark.parametrize("price", [15.5, "15", -1, 1000, True])
def test_price_rejects_float_text_and_out_of_range(price: object) -> None:
    assert_rejected(
        PetsRule, {"sallittu": True, "enintaan": 1, "maksu_eur_yo": price}, "maksu_eur_yo"
    )


def test_secret_fields_are_rejected() -> None:
    prop = {
        "slug": "haapala",
        "nimi": "Haapala",
        "alkupera": "kasin",
        "osoite": "Rantatie 12, Järvenranta",
        "vieraita_enintaan": 6,
        "makuuhuoneita": 2,
        "kuvaus": "Hirsimökki rannalla.",
        "saannot": {},
    }
    assert Property.model_validate(prop).address == "Rantatie 12, Järvenranta"
    assert_rejected(Property, prop | {"ovikoodi": "1234"}, "ovikoodi")
    internet = {
        "saatavilla": True,
        "nopeus_mbit": 100,
        "maksu_eur_vrk": 0,
        "salasana_loytyy": "viesti",
    }
    InternetRule.model_validate(internet)
    assert_rejected(InternetRule, internet | {"salasana": "x"}, "salasana")


def test_contact_must_be_clearly_fictional() -> None:
    contact = {"puhelin": "000 123 4567", "sahkoposti": "info@jarvenranta.example"}
    Contact.model_validate(contact)
    assert_rejected(Contact, contact | {"puhelin": "040 123 4567"}, "puhelin")
    assert_rejected(Contact, contact | {"sahkoposti": "info@jarvenranta.fi"}, "sahkoposti")


def test_rules_items_keep_topic_order() -> None:
    rules = Rules.model_validate(
        {"jatteet": {"paikka": "piha"}, "lemmikit": {"sallittu": False}, "lahto": DEPARTURE}
    )
    assert [topic for topic, _ in rules.items()] == [Topic.DEPARTURE, Topic.PETS, Topic.WASTE]
    assert rules.items()[1][1] == PetsRule.model_validate({"sallittu": False})


def test_every_topic_has_a_field_in_rules() -> None:
    assert [field.alias for field in Rules.model_fields.values()] == list(Topic)


def test_topic_without_content_is_rejected() -> None:
    # "lemmikit:" with nothing after it is None in YAML. It must not mean "no exception".
    assert_rejected(Rules, {"lemmikit": None}, "lemmikit", "empty")
