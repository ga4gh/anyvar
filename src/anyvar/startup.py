"""Process setup shared by the REST API and the Celery worker."""

import functools
import os
import warnings

from dotenv import load_dotenv


@functools.cache
def init_process() -> None:
    """Load ``.env`` into the environment and apply process-wide settings.

    Call it before reading configuration from the environment. Runs once per
    process; later calls do nothing. Variables already set in the environment
    take precedence over ``.env``.
    """
    load_dotenv()

    # Hide pydantic serialization warnings (e.g. from model_dump()) unless asked for
    if os.environ.get("ANYVAR_SHOW_PYDANTIC_WARNINGS") is None:
        warnings.filterwarnings("ignore", module="pydantic")
