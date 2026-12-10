"""Process setup shared by the REST API and the Celery worker."""

import functools
import os
import warnings

from dotenv import load_dotenv


@functools.cache
def init_process() -> None:
    """Load ``.env`` into the environment and apply process-wide settings.

    Runs once per process; later calls do nothing. Call it before reading any
    configuration from the environment:

    * the REST API calls it in ``anyvar.restapi.main`` before building the app,
      because the auth settings are read when the app is built
    * the Celery worker calls it when Celery first loads its configuration

    Variables already set in the environment take precedence over ``.env``.
    """
    load_dotenv()

    # Hide pydantic serialization warnings (e.g. from model_dump()) unless asked for
    if os.environ.get("ANYVAR_SHOW_PYDANTIC_WARNINGS") is None:
        warnings.filterwarnings("ignore", module="pydantic")
