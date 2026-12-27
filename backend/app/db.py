from collections.abc import Generator
import logging

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

logger = logging.getLogger("hirynex.db")

IS_SQLITE = settings.database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if IS_SQLITE else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            # WAL improves concurrent reads/writes on persistent files (skip for :memory:)
            if settings.database_url not in {"sqlite://", "sqlite:///:memory:"}:
                cursor.execute("PRAGMA journal_mode=WAL")
        except Exception as exc:  # pragma: no cover
            logger.debug("SQLite pragma setup skipped: %s", exc)
        finally:
            cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


# Lightweight additive migrations so existing SQLite volumes upgrade without data loss.
_ADDITIVE_COLUMNS: dict[str, dict[str, str]] = {
    "candidates": {
        "notes": "TEXT DEFAULT ''",
        "updated_at": "DATETIME",
    },
    "voice_calls": {
        "error_detail": "TEXT DEFAULT ''",
    },
    "outreach_messages": {
        "error_detail": "TEXT DEFAULT ''",
    },
    "attendance_events": {
        "identity_verified": "VARCHAR(16) DEFAULT 'unknown'",
    },
}


def ensure_schema_columns() -> None:
    """Ensure newly introduced additive columns exist on older SQLite/Postgres databases."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_tables_names() if hasattr(inspector, "get_tables_names") else inspector.get_table_names())
    with engine.begin() as conn:
        for table_name, columns in _ADDITIVE_COLUMNS.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_ddl in columns.items():
                if col_name not in existing_cols:
                    logger.info("Adding column %s.%s", table_name, col_name)
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
