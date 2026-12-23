"""Checks on the real data set in ``corpus/``, run in CI on every change."""

import pytest

from guest_rag.corpus.loader import CORPUS_DIR, CompanyCorpus, load_corpus
from guest_rag.corpus.models import Origin, Topic
from guest_rag.corpus.properties import PROPERTIES_PER_COMPANY, SEED, generate_properties
from guest_rag.corpus.rules import resolve_rules

# The topics behind the owner's list of guest questions (phase 2 plan).
OWNER_TOPICS = {
    Topic.ARRIVAL,
    Topic.DEPARTURE,
    Topic.KEYS,
    Topic.PETS,
    Topic.EXTRA_GUESTS,
    Topic.CHILDREN,
    Topic.BEDS,
    Topic.LINEN,
    Topic.CLEANING,
    Topic.WASTE,
    Topic.PARKING,
    Topic.INTERNET,
    Topic.TELEVISION,
    Topic.EQUIPMENT,
}


@pytest.fixture(scope="module")
def corpus() -> list[CompanyCorpus]:
    return load_corpus(CORPUS_DIR)


def test_three_companies_with_twenty_properties_each(corpus: list[CompanyCorpus]) -> None:
    assert len({c.company.type for c in corpus}) == 3
    assert [len(c.properties) for c in corpus] == [20, 20, 20]


def test_generated_properties_match_the_generator(corpus: list[CompanyCorpus]) -> None:
    """Fails if a generated file is edited by hand or ``make corpus-properties`` was not run."""
    for c in corpus:
        handwritten = {p.name for p in c.properties if p.origin is Origin.HANDWRITTEN}
        committed = [p for p in c.properties if p.origin is Origin.GENERATED]
        drawn = generate_properties(c.company, SEED, PROPERTIES_PER_COMPANY, handwritten)
        assert committed == sorted(drawn, key=lambda p: p.slug)


def test_handwritten_cases_exist(corpus: list[CompanyCorpus]) -> None:
    for c in corpus:
        common = dict(c.company.rules.items())
        exceptions = [
            sum(rule != common.get(topic) for topic, rule in p.rules.items())
            for p in c.properties
            if p.origin is Origin.HANDWRITTEN
        ]
        assert len(exceptions) == 4
        assert exceptions.count(0) == 1
        assert max(exceptions) >= 8


def test_each_company_lacks_at_least_one_topic(corpus: list[CompanyCorpus]) -> None:
    for c in corpus:
        for p in c.properties:
            assert set(resolve_rules(c.company.rules, p.rules)) < set(Topic), p.slug


def test_owner_question_topics_are_answerable_for_every_property(
    corpus: list[CompanyCorpus],
) -> None:
    for c in corpus:
        for p in c.properties:
            assert set(resolve_rules(c.company.rules, p.rules)) >= OWNER_TOPICS, p.slug


def test_yes_and_no_answers_both_occur(corpus: list[CompanyCorpus]) -> None:
    fields: set[tuple[Topic, str]] = set()
    seen: set[tuple[Topic, str, bool]] = set()
    for c in corpus:
        for p in c.properties:
            for topic, resolved in resolve_rules(c.company.rules, p.rules).items():
                if topic not in OWNER_TOPICS:
                    continue
                for name, value in resolved.rule:
                    if isinstance(value, bool):
                        fields.add((topic, name))
                        seen.add((topic, name, value))
    assert fields
    assert seen == {(*field, value) for field in fields for value in (True, False)}
