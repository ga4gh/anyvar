"""Tests for the settings model in ``anyvar.config``."""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from anyvar.config import Settings

pytestmark = pytest.mark.ci_ok


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove every variable Settings reads, so the developer's env doesn't leak in."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_reads_environment(env: pytest.MonkeyPatch):
    env.setenv("ANYVAR_AUTH_TOKEN_LIST", " tok-1, ,tok-2, ")
    env.setenv("CELERY_BROKER_URL", "redis://broker")
    env.setenv("CELERY_TIMEZONE", "")  # empty keeps the default...
    env.setenv(
        "ANYVAR_STORAGE_URI", ""
    )  # ...except here, where it means stateless mode
    settings = Settings()
    tokens = [t.get_secret_value() for t in settings.ANYVAR_AUTH_TOKEN_LIST]
    assert tokens == ["tok-1", "tok-2"]
    assert "tok-1" not in repr(settings)
    assert settings.celery_result_backend_url == "redis://broker"
    assert settings.CELERY_TIMEZONE == "UTC"
    assert settings.ANYVAR_STORAGE_URI == ""


def test_unknown_anyvar_var_raises(env: pytest.MonkeyPatch):
    env.setenv("anyvar_storage_url", "duckdb:///:memory:")
    with pytest.raises(ValidationError, match="did you mean ANYVAR_STORAGE_URI"):
        Settings()


def test_env_example_matches_settings():
    """Every setting is in .env.example (commented out counts), and nothing else is.

    Variables below the "NOT READ BY ANYVAR" header (dependencies, tests, Docker)
    are documented there but aren't settings.
    """
    env_example = (Path(__file__).parents[2] / ".env.example").read_text()
    anyvar_part = env_example.split("# NOT READ BY ANYVAR #")[0]
    documented = set(re.findall(r"^#? ?([A-Z][A-Z0-9_]*)=", anyvar_part, re.MULTILINE))
    assert documented == set(Settings.model_fields)
