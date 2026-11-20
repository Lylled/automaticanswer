import json

import pytest
from fastapi.testclient import TestClient

from avustaja.db import Database
from avustaja.main import create_app
from avustaja.pipeline import Pipeline
from avustaja.sender import OutboxFileSender
from tests.conftest import FakeLLM, FakeRetriever


@pytest.fixture
def ctx(test_settings, tmp_path):
    outbox = tmp_path / "outbox.jsonl"
    llm = FakeLLM()
    app = create_app(test_settings, Pipeline(test_settings, llm, FakeRetriever()),
                     Database(tmp_path / "t.sqlite3"), OutboxFileSender(outbox))
    return TestClient(app), outbox, llm


def post(client, text="Mihin aikaan pääsee sisään?"):
    r = client.post("/api/messages", json={"text": text, "guest_name": "Anna"})
    assert r.status_code == 202
    return client.get(f"/api/messages/{r.json()['id']}").json()


def test_nothing_is_sent_without_approval(ctx):
    client, outbox, _ = ctx
    m = post(client)
    assert m["status"] == "pending_review" and m["draft"]
    assert not outbox.exists() or outbox.read_text() == ""


def test_approve_sends_once(ctx):
    client, outbox, _ = ctx
    m = post(client)
    r = client.post(f"/api/messages/{m['id']}/approve", json={"reviewer": "isäntä", "final_reply": m["draft"]})
    assert r.status_code == 200 and r.json()["status"] == "sent"
    sent = [json.loads(l) for l in outbox.read_text().splitlines()]
    assert len(sent) == 1 and sent[0]["text"] == m["draft"]
    again = client.post(f"/api/messages/{m['id']}/approve", json={"reviewer": "isäntä", "final_reply": "x"})
    assert again.status_code == 409
    assert client.get("/api/stats").json()["sent_by_review_type"] == {"hyväksytty sellaisenaan": 1}


def test_edited_reply_is_recorded(ctx):
    client, _, _ = ctx
    m = post(client)
    client.post(f"/api/messages/{m['id']}/approve", json={"reviewer": "isäntä", "final_reply": "Oma teksti"})
    history = client.get(f"/api/messages/{m['id']}").json()["history"]
    assert history[-1]["detail"] == "muokattu"


def test_urgent_message_listed_first_and_has_no_draft(ctx):
    client, _, _ = ctx
    post(client)
    urgent = post(client, "Vesivuoto keittiössä!")
    assert urgent["status"] == "needs_human" and urgent["urgent"] and urgent["draft"] is None
    assert client.get("/api/messages").json()[0]["id"] == urgent["id"]


def test_reject(ctx):
    client, outbox, _ = ctx
    m = post(client)
    r = client.post(f"/api/messages/{m['id']}/reject", json={"reviewer": "isäntä", "reason": "huono"})
    assert r.json()["status"] == "rejected"
    assert client.post(f"/api/messages/{m['id']}/approve",
                       json={"reviewer": "isäntä", "final_reply": "x"}).status_code == 409


def test_pipeline_crash_does_not_leave_message_stuck(ctx):
    client, _, llm = ctx
    llm.classify = lambda m: 1 / 0
    m = post(client)
    assert m["status"] == "needs_human"
    assert "Sisäinen virhe" in m["escalation_reasons"][0]
