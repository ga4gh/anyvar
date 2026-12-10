"""Process setup shared by the REST API and the Celery worker."""

import functools
import warnings

from dotenv import load_dotenv

from anyvar.config import get_settings


@functools.cache
def init_process() -> None:
    """Load ``.env`` into the environment and apply process-wide settings.

    Call it before reading configuration from the environment. Runs once per
    process; later calls do nothing. Variables already set in the environment
    take precedence over ``.env``.
    """
    load_dotenv()
    # Settings read before .env was loaded are stale
    get_settings.cache_clear()

    # Hide pydantic serialization warnings (e.g. from model_dump()) unless asked for
    if not get_settings().ANYVAR_SHOW_PYDANTIC_WARNINGS:
        warnings.filterwarnings("ignore", module="pydantic")
