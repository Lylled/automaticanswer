"""Read and validate settings from environment variables.

The functions take the environment as a parameter so tests can pass a plain dict;
callers pass ``os.environ``. Error messages name missing variables but never show
values, because the values contain passwords.
"""

from collections.abc import Mapping
from dataclasses import dataclass


class ConfigError(Exception):
    """A required environment variable is missing or empty."""


@dataclass(frozen=True)
class AppSettings:
    database_url: str


@dataclass(frozen=True)
class MigrationSettings:
    admin_database_url: str
    app_db_password: str


def _require(env: Mapping[str, str], *names: str) -> list[str]:
    """Return the values of ``names``; raise ConfigError naming every missing one."""
    missing = [name for name in names if not env.get(name, "").strip()]
    if missing:
        raise ConfigError(f"Missing required environment variables: {', '.join(missing)}")
    return [env[name] for name in names]


def load_app_settings(env: Mapping[str, str]) -> AppSettings:
    (database_url,) = _require(env, "DATABASE_URL")
    return AppSettings(database_url=database_url)


def load_migration_settings(env: Mapping[str, str]) -> MigrationSettings:
    admin_url, app_password = _require(env, "ADMIN_DATABASE_URL", "APP_DB_PASSWORD")
    return MigrationSettings(admin_database_url=admin_url, app_db_password=app_password)


def load_anthropic_api_key(env: Mapping[str, str]) -> str:
    (api_key,) = _require(env, "ANTHROPIC_API_KEY")
    return api_key
