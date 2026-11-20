from avustaja.pipeline import Pipeline, rule_based_urgent
from tests.conftest import FakeLLM, FakeRetriever


def make(test_settings, llm=None, score=0.7):
    llm = llm or FakeLLM()
    return Pipeline(test_settings, llm, FakeRetriever(score)), llm


def test_answerable_question_goes_to_review_queue(test_settings):
    p, _ = make(test_settings)
    r = p.process("Mihin aikaan pääsee sisään?")
    assert r.status == "pending_review"
    assert r.draft and r.draft.reply
    assert r.escalation_reasons == []


def test_urgent_category_escalates_without_draft(test_settings):
    p, llm = make(test_settings, FakeLLM(category="kiireellinen"))
    r = p.process("Sähköt poikki")
    assert (r.status, r.urgent, r.draft) == ("needs_human", True, None)
    assert llm.draft_calls == 0
    assert r.hits, "ohjeet näytetään henkilökunnalle"


def test_keyword_safety_net_overrides_model(test_settings):
    p, llm = make(test_settings, FakeLLM(category="muu"))
    r = p.process("Keittiössä on vesivuoto!")
    assert r.urgent and r.status == "needs_human" and llm.draft_calls == 0


def test_low_retrieval_score_escalates_without_drafting(test_settings):
    p, llm = make(test_settings, score=0.1)
    r = p.process("Järjestättekö safareita?")
    assert r.status == "needs_human" and llm.draft_calls == 0


def test_not_answerable_escalates(test_settings):
    p, _ = make(test_settings, FakeLLM(answerable=False))
    assert p.process("Onko mökissä Netflix?").status == "needs_human"


def test_low_confidence_escalates_but_keeps_draft(test_settings):
    p, _ = make(test_settings, FakeLLM(confidence=0.3))
    r = p.process("Hmm?")
    assert r.status == "needs_human" and r.draft is not None


def test_llm_failures_escalate(test_settings):
    for llm in (FakeLLM(fail_classify=True), FakeLLM(fail_draft=True)):
        p, _ = make(test_settings, llm)
        assert p.process("Mihin aikaan?").status == "needs_human"


def test_rule_based_urgent():
    assert rule_based_urgent("We are locked out!")
    assert rule_based_urgent("soitin jo 112")
    assert not rule_based_urgent("Mihin aikaan sauna lämpenee?")
