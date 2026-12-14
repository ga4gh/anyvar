Contributing to AnyVar
!!!!!!!!!!!!!!!!!!!!!!

Installing For Development
==========================

Clone and enter the repo, use the ``devready`` Makefile target to set up a virtual environment, then activate it and install pre-commit hooks. This installs the ``test``, ``dev``, and ``docs`` dependency groups from the local ``pyproject.toml``; these groups are not available as PyPI extras. The Makefile uses pip's dependency-group support (pip 25.1 or newer).

.. code-block:: shell

    git clone https://github.com/ga4gh/anyvar.git
    cd anyvar
    make devready
    source venv/3.11/bin/activate
    prek install

Alternatively, `uv <https://docs.astral.sh/uv/>`_ installs the exact dependency versions that CI tests against from the committed ``uv.lock``:

.. code-block:: shell

    uv sync --group test --group dev --extra queueing --extra postgres

CI runs ``uv sync --locked``, which fails if ``uv.lock`` is out of date with ``pyproject.toml``. After changing dependencies in ``pyproject.toml``, run ``uv lock`` and commit the updated ``uv.lock``. Dependabot opens a weekly pull request that refreshes the lockfile to the newest compatible releases.

Pre-commit Hooks
================

The hooks in ``.pre-commit-config.yaml`` are run by `prek <https://github.com/j178/prek>`_, a faster drop-in replacement for `pre-commit <https://pre-commit.com/>`_ that reads the same config. It's in the ``dev`` dependency group. ``prek install`` runs the hooks on every ``git commit``. To run all of them by hand:

.. code-block:: shell

    prek run --all-files

The ``uv-lock-check`` hook runs ``uv lock --check`` when ``pyproject.toml`` or ``uv.lock`` changes. It needs ``uv`` on your ``PATH``.

.. note::

    Don't run the hooks through plain ``uv run prek``. ``uv run`` updates a stale ``uv.lock`` before running anything, so ``uv-lock-check`` passes against a lock you haven't committed. Use ``uv run --frozen prek`` or ``.venv/bin/prek`` instead.

Testing
=======

Some configuration is required to run tests:

* **Install test dependencies** - in your AnyVar environment, install the local ``test`` dependency group by running ``make testready`` in the root directory. This also installs the ``postgres`` and ``queueing`` PyPI extras.
* **Configure test database** - unit and integration tests will set up a storage instance using the connection string defined by the environment variable ``ANYVAR_TEST_STORAGE_URI`` (not ``ANYVAR_STORAGE_URI``!), which defaults to ``"postgresql://postgres:postgres@localhost:5432/anyvar_test"``.

.. note::

    Ensure that the database and role are available in the PostgreSQL instance.

    For example, to support the connection string ``"postgresql://anyvar_test_user:anyvar_test_pw@localhost:5432/anyvar_test_db"``, run

    .. code-block:: shell

        psql -U postgres -c "CREATE USER anyvar_test_user WITH PASSWORD 'anyvar_test_pw';"
        psql -U postgres -c "CREATE DATABASE anyvar_test_db WITH OWNER anyvar_test_user;"

* **Ensure Celery backend and broker are available, and that Celery workers are NOT running** - the task queueing tests create and manage their own Celery workers, but they do require access to a broker/backend for message transport and result storage. See `async task queuing setup instructions <todo>`_ for more. If an existing AnyVar Celery worker is running, they may not function properly.

.. TODO fix celery reference above

Tests are invoked with the ``pytest`` command. The project Makefile includes an easy shortcut:

.. code-block:: shell

   make test

Documentation
=============

To build documentation, use the ``docs`` Makefile target from the project root directory:

.. code-block::

   make docs

HTML output is built in the subdirectory ``docs/build/html/``.

The docs use `Sphinx GitHub Changelog <https://github.com/ewjoachim/sphinx-github-changelog>`_ to automatically generate the :doc:`changelog <changelog>` page. A GitHub API token must be provided for the Sphinx build process to fetch GitHub release history and generate this page. If not provided, an error will be logged during the build and the page will be blank.
