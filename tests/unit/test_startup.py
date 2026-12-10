"""Tests for ``anyvar.startup``."""

import subprocess
import sys
import warnings

import pytest

from anyvar import startup

pytestmark = pytest.mark.ci_ok


@pytest.mark.parametrize(("show", "hidden"), [(None, True), ("1", False)])
def test_pydantic_warnings(monkeypatch: pytest.MonkeyPatch, show, hidden):
    if show is None:
        monkeypatch.delenv("ANYVAR_SHOW_PYDANTIC_WARNINGS", raising=False)
    else:
        monkeypatch.setenv("ANYVAR_SHOW_PYDANTIC_WARNINGS", show)
    monkeypatch.setattr(startup, "load_dotenv", lambda: None)
    startup.init_process.cache_clear()
    with warnings.catch_warnings():
        warnings.resetwarnings()
        startup.init_process()
        filters = [getattr(f[3], "pattern", None) for f in warnings.filters]
    startup.init_process.cache_clear()
    assert ("pydantic" in filters) is hidden


def test_entry_point_imports_read_no_config():
    """Storage and Celery config must load after init_process(), not at import."""
    pytest.importorskip("celery")
    code = (
        "import sys, anyvar.restapi.main\n"
        "from anyvar.queueing.celery_worker import celery_app\n"
        "assert 'anyvar.storage.orm' not in sys.modules\n"
        "assert not celery_app.configured\n"
    )
    result = subprocess.run([sys.executable, "-c", code], check=False)  # noqa: S603
    assert result.returncode == 0
