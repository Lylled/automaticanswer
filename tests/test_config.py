import pytest

from guest_rag.config import ConfigError, load_app_settings, load_migration_settings


def test_load_app_settings_reads_database_url() -> None:
    s = load_app_settings({"DATABASE_URL": "postgresql://app_user:x@h/db"})
    assert s.database_url == "postgresql://app_user:x@h/db"


def test_missing_variables_are_all_named() -> None:
    with pytest.raises(ConfigError) as e:
        load_migration_settings({})
    assert "ADMIN_DATABASE_URL" in str(e.value) and "APP_DB_PASSWORD" in str(e.value)


def test_empty_value_counts_as_missing() -> None:
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        load_app_settings({"DATABASE_URL": "  "})


def test_error_message_never_contains_values() -> None:
    with pytest.raises(ConfigError) as e:
        load_migration_settings({"ADMIN_DATABASE_URL": "postgresql://postgres:s3cret@h/db"})
    assert "s3cret" not in str(e.value)


def test_load_migration_settings_reads_both_values() -> None:
    s = load_migration_settings(
        {"ADMIN_DATABASE_URL": "postgresql://postgres:x@h/db", "APP_DB_PASSWORD": "pw"}
    )
    assert s.admin_database_url == "postgresql://postgres:x@h/db"
    assert s.app_db_password == "pw"
