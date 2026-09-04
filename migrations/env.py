"""Alembic environment.

TWO EDITS TO THE GENERATED FILE, both deliberate — do not regenerate over them.

1. MIGRATIONS RUN ON DIRECT_URL, NEVER ON THE APP'S ENGINE.
   Flask-Migrate binds Alembic to SQLALCHEMY_DATABASE_URI, which config.py
   ENFORCES to be Neon's pooled (PgBouncer) endpoint. Neon's pooler runs in
   transaction mode, which leaks session state between clients and corrupts
   migrations — decision 32 says so, and .env.example says so. So this file
   builds its own engine from DIRECT_URL instead.
   tests/test_models.py::test_alembic_uses_the_direct_url fails if this is
   ever undone.

2. POSTGIS AND PGVECTOR SYSTEM OBJECTS ARE EXCLUDED FROM AUTOGENERATE.
   CREATE EXTENSION postgis installs spatial_ref_sys and friends into the same
   schema. Alembic compares the live database against our models, sees tables
   it does not know, and writes DROP TABLE for them. Running that would break
   PostGIS.
"""

import logging
from logging.config import fileConfig

from flask import current_app
from sqlalchemy import create_engine, pool

from alembic import context


# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
fileConfig(config.config_file_name)
logger = logging.getLogger('alembic.env')


def direct_url():
    """DIRECT_URL from the app Flask-Migrate loaded — NOT the Config class.

    create_app() takes a config parameter, and app.config.from_object() copies
    the value in. Reading the base class here would ignore a subclass, so
    running the app on a staging config and then migrating would land the
    schema change on the production Neon branch — silently, and successfully.
    """
    return current_app.config["DIRECT_URL"]


def get_engine_url():
    # DIRECT_URL, not the app's pooled engine. See note 1 at the top.
    return direct_url().replace('%', '%%')


def include_object(object_, name, type_, reflected, compare_to):
    """Leave alone any table this project does not define. See note 2.

    Stated as a rule rather than a list of PostGIS table names, so it covers
    every extension including ones nobody thought of. TWO trade-offs, both
    stated because both are silent:

    1. A table deliberately removed from models/ is not auto-dropped. Write
       that DROP by hand — which is the right way to lose a table anyway.
    2. RENAMING a table is the dangerous one. Change a __tablename__ and
       autogenerate emits CREATE TABLE for the new name, while the old name —
       reflected but absent from metadata — is skipped by this rule, so there
       is no DROP and no rename. The migration runs clean and the application
       then reads an EMPTY new table while every existing row sits in the
       orphaned old one. **A rename must be hand-written as op.rename_table.**
    """
    if type_ == 'table' and reflected and name not in get_metadata().tables:
        return False
    return True


# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
config.set_main_option('sqlalchemy.url', get_engine_url())
target_db = current_app.extensions['migrate'].db

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_metadata():
    if hasattr(target_db, 'metadatas'):
        return target_db.metadatas[None]
    return target_db.metadata


def run_migrations_offline():
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url, target_metadata=get_metadata(), literal_binds=True
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    # this callback is used to prevent an auto-migration from being generated
    # when there are no changes to the schema
    # reference: http://alembic.zzzcomputing.com/en/latest/cookbook.html
    def process_revision_directives(context, revision, directives):
        if getattr(config.cmd_opts, 'autogenerate', False):
            script = directives[0]
            if script.upgrade_ops.is_empty():
                directives[:] = []
                logger.info('No changes in schema detected.')

    conf_args = current_app.extensions['migrate'].configure_args
    if conf_args.get("process_revision_directives") is None:
        conf_args["process_revision_directives"] = process_revision_directives
    conf_args.setdefault("include_object", include_object)

    # A fresh engine on DIRECT_URL, bypassing the app's pooled engine entirely.
    # NullPool because a migration is one short-lived connection, and Neon may
    # have to wake up to answer it.
    connectable = create_engine(
        direct_url(),
        poolclass=pool.NullPool,
        connect_args={"connect_timeout": 30},
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=get_metadata(),
            **conf_args
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
