from __future__ import annotations

from dataclasses import replace

import pytest

from avustaja.config import settings
from avustaja.kb import Chunk
from avustaja.llm import Classification, Draft, LLMUnavailable
from avustaja.retrieval import SearchHit

CHUNK = Chunk("saapuminen_ja_lahto#sisaankirjautumisaika", "Saapuminen", "Sisäänkirjautumisaika",
              "Sisäänkirjautuminen on klo 16.00 alkaen.")


class FakeRetriever:
    def __init__(self, score: float = 0.7):
        self.score = score

    def search(self, query, k):
        return [SearchHit(CHUNK, self.score)]


class FakeLLM:
    def __init__(self, category="sisaankirjautuminen", confidence=0.95, answerable=True,
                 fail_classify=False, fail_draft=False):
        self.category, self.confidence, self.answerable = category, confidence, answerable
        self.fail_classify, self.fail_draft = fail_classify, fail_draft
        self.draft_calls = 0

    def classify(self, message):
        if self.fail_classify:
            raise LLMUnavailable("testi")
        return Classification(category=self.category, confidence=self.confidence, language="fi", summary="testi")

    def draft(self, message, guest_name, cls, hits):
        self.draft_calls += 1
        if self.fail_draft:
            raise LLMUnavailable("testi")
        if not self.answerable:
            return Draft(answerable=False, reply="", used_source_ids=[], missing_info="ei tietoa")
        return Draft(answerable=True, reply="Hei! Sisään pääsee klo 16.", used_source_ids=[CHUNK.id], missing_info="")


@pytest.fixture
def test_settings(tmp_path):
    return replace(settings, data_dir=tmp_path)
