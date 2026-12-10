"""Tests for ``anyvar.startup``."""

import subprocess
import sys

import pytest

pytestmark = pytest.mark.ci_ok


def test_celery_worker_import_does_not_init_process():
    """The worker loads .env when Celery first needs its config, not at import."""
    # Celery is in the optional `queueing` extra: skip, rather than fail, without it
    pytest.importorskip("celery")
    code = (
        "import anyvar.queueing.celery_worker\n"
        "from anyvar.startup import init_process\n"
        "assert init_process.cache_info().misses == 0\n"
    )
    # A fresh interpreter, since other tests import the REST app, which calls it
    result = subprocess.run([sys.executable, "-c", code], check=False)  # noqa: S603
    assert result.returncode == 0
