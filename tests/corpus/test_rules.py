from typing import Any

from guest_rag.corpus.models import PetsRule, Rules, Topic
from guest_rag.corpus.rules import Source, resolve_rules

PETS_ALLOWED = {"sallittu": True, "maksu_eur_yo": 15, "enintaan": 2}


def rules(**topics: dict[str, Any]) -> Rules:
    return Rules.model_validate(topics)


def test_property_rule_wins() -> None:
    resolved = resolve_rules(rules(lemmikit=PETS_ALLOWED), rules(lemmikit={"sallittu": False}))
    pets = resolved[Topic.PETS]
    assert pets.rule == PetsRule.model_validate({"sallittu": False})
    assert pets.source is Source.PROPERTY


def test_property_rule_replaces_whole_topic() -> None:
    exception = {"sallittu": True, "maksu_eur_yo": 25, "enintaan": 1}
    resolved = resolve_rules(rules(lemmikit=PETS_ALLOWED), rules(lemmikit=exception))
    assert resolved[Topic.PETS].rule == PetsRule.model_validate(exception)


def test_company_rule_applies_when_property_is_silent() -> None:
    resolved = resolve_rules(rules(lemmikit=PETS_ALLOWED), rules(jatteet={"paikka": "piha"}))
    pets = resolved[Topic.PETS]
    assert pets.topic is Topic.PETS
    assert pets.rule == PetsRule.model_validate(PETS_ALLOWED)
    assert pets.source is Source.COMPANY


def test_property_only_topic_is_included() -> None:
    resolved = resolve_rules(rules(), rules(jatteet={"paikka": "piha"}))
    assert resolved[Topic.WASTE].source is Source.PROPERTY


def test_topic_missing_from_both_is_absent() -> None:
    resolved = resolve_rules(rules(lemmikit=PETS_ALLOWED), rules(jatteet={"paikka": "piha"}))
    assert set(resolved) == {Topic.PETS, Topic.WASTE}
