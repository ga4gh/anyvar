"""Typed, documented settings for every environment variable AnyVar reads.

Each field of :class:`Settings` is named exactly like the environment variable it
reads, so ``get_settings().ANYVAR_STORAGE_URI`` reads ``ANYVAR_STORAGE_URI`` and a
search for a variable's name finds every place that uses it. A field's description
is the documentation for that variable. Read settings through :func:`get_settings`
instead of ``os.environ``.

Values come from the process environment only. Entry points call
:func:`anyvar.startup.init_process` first, which loads ``.env`` into it. This
isn't done with pydantic's ``env_file``, because that only feeds ``Settings``:
dependencies (cool-seq-tool, agct/wags-tails, hgvs) read ``os.environ`` directly
and need ``.env`` loaded there.

Only variables AnyVar itself reads belong here. Variables read only by dependencies
(cool-seq-tool, agct/wags-tails) are documented in ``.env.example`` and reach those
libraries through the same environment.

Settings are cached after the first read. Code that changes the environment at
runtime (mainly tests) must call ``get_settings.cache_clear()`` afterwards.
"""

import difflib
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import BeforeValidator, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from anyvar.storage import DEFAULT_STORAGE_URI


def _split_commas(value: str | list[str]) -> list[str]:
    """Split a comma-separated env value into stripped items; pass lists through.

    Empty items (``a,,b`` or a trailing comma) are dropped.
    """
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


CommaSeparatedList = Annotated[
    # BPB: NoDecode prevents JSON decoding.
    list[str], NoDecode, BeforeValidator(_split_commas)
]
CommaSeparatedSecretList = Annotated[
    list[SecretStr], NoDecode, BeforeValidator(_split_commas)
]

# ANYVAR_* variables that aren't settings, so they don't fail the unknown-variable check
_NOT_SETTINGS = {
    "ANYVAR_TEST_STORAGE_URI",  # read by the test suite only
}


class Settings(BaseSettings):
    """Every environment variable AnyVar reads. Field name == env var name."""

    model_config = SettingsConfigDict(
        # Env var names must match the field names exactly, including case
        case_sensitive=True,
        # Instances are immutable, since get_settings() shares one cached instance
        frozen=True,
    )

    @model_validator(mode="before")
    @classmethod
    def _empty_means_unset(cls, data: dict) -> dict:
        """Treat ``FOO=`` like an unset FOO, so the field keeps its default.

        Except ``ANYVAR_STORAGE_URI``, where an empty value means stateless mode.
        """
        return {k: v for k, v in data.items() if v != "" or k == "ANYVAR_STORAGE_URI"}

    @model_validator(mode="after")
    def _no_unknown_anyvar_vars(self) -> "Settings":
        """Reject ``ANYVAR_*`` variables that aren't settings, e.g. misspelled or wrong case."""
        fields = type(self).model_fields
        for name in os.environ:
            if (
                name.upper().startswith("ANYVAR_")
                and name not in fields
                and name not in _NOT_SETTINGS
            ):
                match = difflib.get_close_matches(name.upper(), fields, n=1)
                hint = f" (did you mean {match[0]}?)" if match else ""
                msg = f"{name} is not an AnyVar setting{hint}"
                raise ValueError(msg)
        return self

    # --- storage ---
    ANYVAR_STORAGE_URI: str = Field(
        default=DEFAULT_STORAGE_URI,
        description="Object storage URI (``postgresql://...``, ``duckdb://...``, or empty for no storage).",
    )

    # --- external data sources ---
    SEQREPO_DATAPROXY_URI: str = Field(
        default="seqrepo+http://localhost:5000/seqrepo",
        description="SeqRepo data proxy URI (``seqrepo+file://...`` or ``seqrepo+http(s)://...``).",
    )
    UTA_DB_URL: str | None = Field(
        default=None,
        description="UTA database URL. Needed for projection; cool-seq-tool also reads it.",
    )

    # --- features ---
    ANYVAR_ENABLE_PROJECTION: bool = Field(
        default=False,
        description="Store transcript/protein projections during registration. Needs the ``projection`` extra.",
    )
    ANYVAR_VCF_ASYNC_WORK_DIR: Path | None = Field(
        default=None,
        description="Shared directory for async VCF files. Async VCF endpoints are disabled when unset.",
    )

    # --- REST service ---
    ANYVAR_SERVICE_INFO: Path | None = Field(
        default=None, description="Path to a YAML file overriding ``/service-info``."
    )
    ANYVAR_LOGGING_CONFIG: Path | None = Field(
        default=None, description="Path to a YAML logging configuration file."
    )
    ANYVAR_VCF_ASYNC_FAILURE_STATUS_CODE: int = Field(
        default=500,
        description="HTTP status returned when polling a failed async VCF run.",
    )
    ANYVAR_VARIATIONS_ASYNC_FAILURE_STATUS_CODE: int = Field(
        default=500,
        description="HTTP status returned when polling a failed async variations run.",
    )
    ANYVAR_EXPECTED_VRS_IDS_PER_SECOND: int = Field(
        default=500,
        description="Throughput estimate used to compute retry-after for async VCF runs.",
    )
    ANYVAR_EXPECTED_VARIATIONS_PER_SECOND: int = Field(
        default=100,
        description="Throughput estimate used to compute retry-after for async variation runs.",
    )
    ANYVAR_SHOW_PYDANTIC_WARNINGS: bool = Field(
        default=False, description="Show pydantic warnings instead of filtering them."
    )

    # --- authentication (list values are comma-separated; disabled when nothing is set) ---
    ANYVAR_AUTH_TOKEN_LIST: CommaSeparatedSecretList = Field(
        default_factory=list, description="Literal bearer tokens that are accepted."
    )
    ANYVAR_AUTH_ISSUER_URL: str | None = Field(
        default=None, description="Required JWT issuer (``iss`` claim)."
    )
    ANYVAR_AUTH_JWKS_URI: str | None = Field(
        default=None, description="JWKS URI used to validate JWT signatures."
    )
    ANYVAR_AUTH_AUDIENCES: CommaSeparatedList = Field(
        default_factory=list, description="Allowed JWT audiences (``aud`` claim)."
    )
    ANYVAR_AUTH_APPIDS: CommaSeparatedList = Field(
        default_factory=list, description="Allowed app IDs (``appid`` claim)."
    )
    ANYVAR_AUTH_SCOPES: CommaSeparatedList = Field(
        default_factory=list, description="Required scopes (``scope`` claim)."
    )
    ANYVAR_AUTH_EMAILS: CommaSeparatedList = Field(
        default_factory=list,
        description="Allowed emails (``email`` claim). Compared case-insensitively.",
    )
    ANYVAR_AUTH_SUBJECTS: CommaSeparatedList = Field(
        default_factory=list, description="Allowed subjects (``sub`` claim)."
    )

    # --- Celery (queueing is enabled only when CELERY_BROKER_URL is set
    #     and the ``queueing`` extra is installed) ---
    CELERY_BROKER_URL: str | None = Field(
        default=None,
        description="Celery broker URL, e.g. ``redis://localhost:6379/0``. Leave unset to disable async endpoints.",
    )
    CELERY_BACKEND_URL: str | None = Field(
        default=None,
        description="Celery result backend URL. Defaults to ``CELERY_BROKER_URL``.",
    )
    CELERY_TASK_DEFAULT_QUEUE: str = Field(
        default="anyvar_q", description="Name of the default task queue."
    )
    CELERY_EVENT_QUEUE_PREFIX: str = Field(
        default="anyvar_ev", description="Prefix for Celery event queues."
    )
    CELERY_TIMEZONE: str = Field(default="UTC", description="Celery timezone.")
    CELERY_RESULT_EXPIRES: int = Field(
        default=7200, description="Seconds before stored task results expire."
    )
    CELERY_BROKER_TRANSPORT_OPTIONS_VISIBILITY_TIMEOUT: int = Field(
        default=7200,
        description="Seconds before an unacknowledged task is redelivered to another worker.",
    )
    CELERY_TASK_ACKS_LATE: bool = Field(
        default=True,
        description="Acknowledge tasks after they finish instead of when they start.",
    )
    CELERY_TASK_REJECT_ON_WORKER_LOST: bool = Field(
        default=False,
        description="Requeue a task if its worker process dies while running it.",
    )
    CELERY_WORKER_PREFETCH_MULTIPLIER: int = Field(
        default=1, description="Number of tasks each worker process prefetches."
    )
    CELERY_TASK_TIME_LIMIT: int = Field(
        default=3900, description="Hard time limit in seconds for a task."
    )
    CELERY_SOFT_TIME_LIMIT: int = Field(
        default=3600, description="Soft time limit in seconds for a task."
    )
    CELERY_WORKER_SEND_TASK_EVENTS: bool = Field(
        default=False, description="Send task events for monitoring tools (Flower)."
    )

    # --- table name overrides (one per ORM class in anyvar.storage.orm) ---
    ANYVAR_VRS_OBJECTS_TABLE_NAME: str = "vrs_objects"
    ANYVAR_SEQUENCE_REFERENCES_TABLE_NAME: str = "sequence_references"
    ANYVAR_LOCATIONS_TABLE_NAME: str = "locations"
    ANYVAR_ALLELES_TABLE_NAME: str = "alleles"
    ANYVAR_EXTENSIONS_TABLE_NAME: str = "extensions"
    ANYVAR_VARIATION_MAPPINGS_TABLE_NAME: str = "variation_mappings"
    ANYVAR_CANONICAL_ALLELES_TABLE_NAME: str = "canonical_alleles"
    ANYVAR_PROTEIN_SEQUENCE_CONSEQUENCES_TABLE_NAME: str = (
        "protein_sequence_consequences"
    )

    @property
    def celery_result_backend_url(self) -> str | None:
        """Return the Celery result backend URL, falling back to the broker URL."""
        return self.CELERY_BACKEND_URL or self.CELERY_BROKER_URL


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, read from the environment on first call.

    :return: the cached settings
    """
    return Settings()
