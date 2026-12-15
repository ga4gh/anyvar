import pytest

from anyvar.storage.alembic_config import with_psycopg_driver


@pytest.mark.ci_ok
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgresql://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql+psycopg2://u:p@host/db", "postgresql+psycopg2://u:p@host/db"),
    ],
)
def test_with_psycopg_driver(url: str, expected: str):
    assert with_psycopg_driver(url) == expected
