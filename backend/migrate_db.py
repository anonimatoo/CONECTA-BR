"""Apply versioned changes or adopt the verified schema of an existing pilot."""
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app import Base, engine

config = Config(str(Path(__file__).with_name("alembic.ini")))
with engine.connect() as connection:
    tables = set(inspect(connection).get_table_names())
    adopt = bool(tables) and "alembic_version" not in tables
    if adopt:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
        if differences:
            raise SystemExit("Esquema legado divergente. Nenhum registro de migração foi escrito.")
if adopt:
    command.stamp(config, "0001")
command.upgrade(config, "head")
