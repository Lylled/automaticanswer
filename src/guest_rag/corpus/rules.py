"""Combine a company's common rules with a property's exceptions."""

from dataclasses import dataclass
from enum import StrEnum

from guest_rag.corpus.models import Rules, Topic, TopicRule


class Source(StrEnum):
    """Whose rule applies, and therefore whose text contains the correct answer."""

    COMPANY = "company"
    PROPERTY = "property"


@dataclass(frozen=True)
class ResolvedRule:
    topic: Topic
    rule: TopicRule
    source: Source


def resolve_rules(company: Rules, prop: Rules) -> dict[Topic, ResolvedRule]:
    """Return the rules that apply to a property.

    A property's rule replaces the company's rule on the same topic as a whole; single fields
    are never mixed. A topic that neither mentions is absent: the data set has no answer to it.
    """
    resolved = {topic: ResolvedRule(topic, rule, Source.COMPANY) for topic, rule in company.items()}
    for topic, rule in prop.items():
        resolved[topic] = ResolvedRule(topic, rule, Source.PROPERTY)
    return resolved
