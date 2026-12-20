from logging.config import fileConfig

from alembic import context
from app.config import get_settings
from app.database.connection import build_engine
from app.database.models import Base

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def run_migrations() -> None:
    settings = get_settings()
    engine = build_engine(settings.migrator_db_url)
    with engine.connect() as connection:
        sqlite = connection.dialect.name == "sqlite"
        if sqlite:
            # Tables are written again under a new name, which active foreign keys would stop.
            connection.exec_driver_sql("PRAGMA foreign_keys = OFF")
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            # One SQLite file cannot hold a second database, so the version is kept in the same one.
            version_table_schema=None if sqlite else settings.mysql_meta_database,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        if sqlite and (broken := connection.exec_driver_sql("PRAGMA foreign_key_check").all()):
            raise SystemExit(f"The migration left broken links: {broken[:5]}")
    engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported. database/schema.sql is the plain SQL schema.")
run_migrations()
