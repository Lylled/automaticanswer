from avustaja.config import settings
from avustaja.kb import load_knowledge_base, slugify


def test_slugify_handles_finnish_letters():
    assert slugify("Sähköauton lataus") == "sahkoauton-lataus"


def test_knowledge_base_loads_with_unique_ids():
    chunks = load_knowledge_base(settings.kb_dir)
    assert len(chunks) > 30
    assert len({c.id for c in chunks}) == len(chunks)
    assert all(c.text for c in chunks)


def test_eval_cases_reference_existing_chunks():
    import json
    ids = {c.id for c in load_knowledge_base(settings.kb_dir)}
    path = settings.kb_dir.parent / "eval" / "kysymykset.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        assert set(case["sources"]) <= ids, case
