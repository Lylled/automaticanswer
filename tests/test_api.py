import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from guest_rag.api import app_from_env, create_app
from guest_rag.config import AppSettings, ConfigError
from tests.conftest import TestDatabase

UNREACHABLE = "postgresql://app_user:s3cret@127.0.0.1:1/none"


@pytest.mark.db
def test_health_ok_when_database_reachable(migrated_database: TestDatabase) -> None:
    client = TestClient(create_app(AppSettings(database_url=migrated_database.app_url)))
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


def test_health_reports_unavailable_database() -> None:
    r = TestClient(create_app(AppSettings(database_url=UNREACHABLE))).get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "database": "unavailable"}
    assert "s3cret" not in r.text


def test_health_failure_is_logged_without_connection_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="guest_rag.api"):
        TestClient(create_app(AppSettings(database_url=UNREACHABLE))).get("/health")
    assert "OperationalError" in caplog.text
    assert "s3cret" not in caplog.text and "127.0.0.1" not in caplog.text


def test_app_from_env_reads_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", UNREACHABLE)
    assert isinstance(app_from_env(), FastAPI)
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        app_from_env()
