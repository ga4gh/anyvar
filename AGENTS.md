# AGENTS.md

AnyVar: Python library and FastAPI service that validates, normalizes, identifies and registers GA4GH VRS variation objects, and records liftover and projection mappings between them. Source is in `src/anyvar/`. Commands are in the `Makefile` and `pyproject.toml`. Contributor setup is in `docs/source/contributing.rst`.

## Setup and checks

- Quickest environment, a superset of what CI installs: `uv sync --group test --group dev --extra queueing --extra duckdb`, then prefix commands with `uv run`. Add `--extra postgres` / `--extra projection` as needed. `make devready` is the pip/venv route.
- Before calling a change done, run `ruff format && ruff check --fix`, `pytest -m ci_ok` and `uv run --frozen prek run --all-files`.
- `uv.lock` is committed, and CI installs with `uv sync --locked`. After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock`. Plain `uv run` silently rewrites a stale lock, which hides the `uv-lock-check` pre-commit hook's failure. So run prek as `uv run --frozen prek` or `.venv/bin/prek`.
- Ruff runs with `select = ["ALL"]`, so expect docstring, annotation and naming rules. Fix the code. Narrow `# noqa: <RULE>` comments are used only for deliberate patterns, mainly `PLC0415` on optional-dependency imports (see below). Per-file ignores live in `pyproject.toml`.
- `pytest -m ci_ok` is the subset CI runs. The tests without the `ci_ok` mark need live SeqRepo and UTA (`SEQREPO_DATAPROXY_URI`, `UTA_DB_URL`; see `.env.example`). Mark a new test `@pytest.mark.ci_ok` when it needs only the test database and a running Redis (`CELERY_BROKER_URL`).

## Architecture

The layers, outermost first:

1. `restapi/`: FastAPI app (`main.py`) and one router per area (variations, objects, VCF, categorical variants, meta). The lifespan in `main.py` builds one `AnyVar` and puts it on `app.state.anyvar`. Routers read it from there.
2. `anyvar.py`: the `AnyVar` facade (translator + storage + optional projector) and the `create_storage` / `create_translator` / `create_projector` factories, which are configured by env vars.
3. `translate/register.py`: the registration pipeline, shared by `PUT /variation`, `PUT /variations` and the Celery `register_variations` task:
   1. translate the input (`VrsPythonTranslator` → VRS-Python + SeqRepo)
   2. `put_objects`
   3. add a `creation_timestamp` extension
   4. GRCh37↔GRCh38 liftover (`mapping/liftover.py`, agct)
   5. projection, if enabled

   Change registration behaviour here, not in a router, so the REST and async paths stay the same. Other write paths have their own logic, so check each one when registration behaviour changes:
   - `PUT /vrs_variation` (`variations_router.py`): put, liftover, projection; no timestamp.
   - `PUT /categorical_variants/canonical_alleles`: liftover and projection of the defining allele.
   - VCF annotate and ingest (`vcf/ingest.py`): `put_objects` only.
4. `mapping/`: liftover (stores `LIFTOVER_TO` mappings in both directions, and only if the round trip returns the original ID) and projection (`projection.py`: genomic → transcript → protein through cool-seq-tool/UTA, stored as `TRANSCRIBE_TO` / `TRANSLATE_TO` mappings). Projection reports results as projections, failures or not-applicable outcomes (`projection_models.py`). Keep "failure" (couldn't compute it) separate from "not applicable" (no biological projection exists).
5. `storage/`: see below.
6. `queueing/celery_worker.py`: Celery tasks for async VCF annotate/ingest and bulk registration. Each worker process holds a global `AnyVar` built from env vars, with no projector, so async registration never projects.
7. `vcf/ingest.py`: VRS-Python `VcfAnnotator` subclass that registers objects in batches of 10k while annotating.
8. `core/`: domain types:
   - `objects.py`: the `SupportedVrsObject` union and `recursive_identify`
   - `metadata.py`: `Extension`, `VariationMapping`
   - `categorical_variants.py`: CanonicalAllele / ProteinSequenceConsequence, which are single-`DefiningAlleleConstraint` Cat-VRS objects

### Configuration

- Read configuration through `anyvar.config.get_settings()`. Ruff bans `os.environ` / `os.getenv` outside `config.py` and tests.
- To add a variable, add a `Settings` field named exactly like it, with a type, default and description, and an entry in `.env.example`; `tests/unit/test_config.py` checks they match. An `ANYVAR_*` variable that isn't a field stops startup.
- `anyvar.startup.init_process()` loads `.env` in the REST app and the Celery worker. Read settings inside functions, not at import.

### Optional dependencies

The extras `postgres`, `duckdb`, `queueing` (celery, aiofiles) and `projection` (cool-seq-tool) are optional. A base install has to import and run without them. Follow the existing pattern:
- import an extra's package inside the function that uses it, with `# noqa: PLC0415`; in the routers, import the queueing packages at module level inside `if has_async_imports:`
- gate the feature on a capability check: `has_async_imports` (`restapi/__init__.py`), `has_queueing_enabled()` / `has_variations_queueing_enabled()`, or `create_projector()` returning `None`

Async routes return 400 when queueing isn't configured.

### Concurrency

- Write new endpoints that do blocking SeqRepo or database work as plain `def`, so FastAPI runs them in its threadpool. Most existing ones are; bulk `PUT /variations` and the VCF routes are `async def` and block the event loop on their synchronous paths.
- `VariantProjector` runs cool-seq-tool's async calls on its own event-loop thread, because those sync endpoints can't use uvicorn's loop. Reuse `_run_async_projection` for new UTA calls.

## Storage backends

- `Storage` (`storage/base.py`) is the interface and its docstrings are the contract. Postgres and DuckDB both build on `storage/sqlalchemy.py`. `no_db.py` is a no-op store: writes are dropped, reads return nothing.
- How data is stored:
  - Domain objects (VRS-Python / pydantic models) become ORM rows through `mappers.py` + `mapper_registry.py`.
  - Alleles are taken apart into `allele` → `location` → `sequence_reference` rows, which are inserted in that dependency order with `ON CONFLICT DO NOTHING`.
  - Deletes don't cascade.
- Objects passed to `add_objects` need correct GA4GH IDs on themselves and on every nested object (use `core.objects.recursive_identify`). Storage raises `IncompleteVrsObjectError` for a missing ID or a nested object given only as an IRI reference, but it stores a wrong ID as given.
- `get_mappings` and `get_extensions` silently return at most `SqlAlchemyStorage.MAX_ROWS` (100) rows.
- Table names can be overridden per deployment with `ANYVAR_<TABLE>_TABLE_NAME` (`orm.Base.__tablename__`). Reference tables through the ORM classes, not hard-coded names.

### Schema changes

- The two backends create their schema in different ways:
  - DuckDB calls `orm.Base.metadata.create_all`.
  - Postgres runs the Alembic migrations in `alembic/versions/`, and only when the database is empty. Existing databases need `alembic upgrade head`.
- So any change to `storage/orm.py` needs a matching Alembic revision. Generate it against a Postgres database with `alembic revision --autogenerate`. Without one, Postgres drifts while the DuckDB tests still pass.
- Postgres-only indexes (e.g. the GiST range index used for allele search) live in `PostgresObjectStore._create_indices`.

### Adding a storable object type

Touch every one of these:
- `core/objects.SupportedVrsObject`. If it's a variation, also update `SupportedVrsVariation` and add it to `restapi/schema.SupportedVariationType` (enforced by `tests/unit/restapi/test_schema.py`).
- The ORM model, with a `get_disassembler` override if it nests other stored objects.
- A mapper, registered in `mapper_registry`.
- `AnyVar._get_object_polymorphic` (`anyvar.py`), which has its own list of types to search by ID.
- `SqlAlchemyStorage`: `_VRS_OBJECT_INSERT_ORDER`, `get_objects`, `delete_objects`, `wipe_db`. DuckDB overrides `wipe_db`, so change it there too.
- `NoObjectStore`.
- An Alembic revision.
- Shared tests (below), and `variation_class_map` in `tests/conftest.py` for a variation.

## Tests

- Tests use `ANYVAR_TEST_STORAGE_URI`, not `ANYVAR_STORAGE_URI`. The default is `postgresql://postgres:postgres@localhost:5432/anyvar_test`. For a run with no database to set up, use `ANYVAR_TEST_STORAGE_URI=duckdb:///:memory:`. Tests marked `postgresql` are then skipped, and the reverse holds for tests marked `duckdb`. Redis still has to be running.
- `tests/conftest.py` loads `.env` automatically, so local `.env` values leak into test runs.
- Behaviour shared by all backends is tested once in `tests/unit/storage/storage_test_funcs.py` and called from each backend's test file. Add new storage tests there and wire them into both `test_postgres.py` and `test_duckdb.py`.
- Allele fixtures live in `tests/data/variations.json`, keyed by VRS ID. The liftover chain files in `tests/data/` are found through `WAGS_TAILS_DIR`, which is set in `conftest.py`.
- `restapi_client` assigns `app.state.anyvar` directly and doesn't run the app lifespan.
- The Celery tests start their own workers and point them at the test database by patching `ANYVAR_STORAGE_URI`. They need a broker (`CELERY_BROKER_URL`, Redis) and break if an AnyVar Celery worker is already running.

## Docs, packaging, release

- The API reference uses a hand-maintained autosummary list in `docs/source/api/index.rst`. Add new public modules there.
- The version comes from git tags (`setuptools_scm`). There is no version string to bump.
- The Docker image is built from committed `HEAD` (`git reset --hard` inside the build), so uncommitted changes never reach an image. Publishing a GitHub release pushes to PyPI and GHCR (`.github/workflows/release.yml`).

## Commits and PRs

- Use Conventional Commits (`fix(storage): ...`, `build: ...`, `chore!: ...`). Branch from `main`. PRs are squash-merged with the PR number in the title.
