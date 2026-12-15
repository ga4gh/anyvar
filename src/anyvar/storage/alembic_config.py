"""Sets configuration options for alembic"""

from alembic.config import Config
from sqlalchemy.engine import make_url

from anyvar.anyvar import get_storage_uri


def with_psycopg_driver(db_url: str) -> str:
    """Select psycopg 3 for a ``postgresql://`` URL that doesn't name a driver.

    SQLAlchemy uses psycopg2 for bare ``postgresql://`` URLs, but AnyVar's
    ``postgres`` extra installs psycopg 3. URLs that already name a driver are
    returned unchanged.

    :param db_url: database URL
    :return: the URL, with ``postgresql+psycopg`` as its scheme if it had none
    """
    url = make_url(db_url)
    if url.drivername != "postgresql":
        return db_url
    return url.set(drivername="postgresql+psycopg").render_as_string(
        hide_password=False
    )


def configure_alembic(config: Config, db_url_override: str | None = None) -> None:
    """Set configuration options on an Alembic `config` object"""
    config.set_main_option(
        name="sqlalchemy.url",
        value=with_psycopg_driver(get_storage_uri(uri_override=db_url_override)),
    )
