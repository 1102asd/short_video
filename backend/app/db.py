from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy import inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import Settings


class Base(DeclarativeBase):
    pass


def create_engine_and_session(settings: Settings):
    connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
    engine = create_engine(
        settings.database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, session_factory


def session_scope(session_factory) -> Generator[Session, None, None]:
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def ensure_runtime_schema(engine) -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    additions_by_table = {
        "projects": {
            "aspect_ratio": "VARCHAR(12) NOT NULL DEFAULT '9:16'",
            "width": "INTEGER NOT NULL DEFAULT 720",
            "height": "INTEGER NOT NULL DEFAULT 1280",
            "template_id": "VARCHAR(40) NOT NULL DEFAULT 'blank'",
        },
        "jobs": {
            "payload_json": "TEXT NOT NULL DEFAULT '{}'",
            "result_count": "INTEGER NOT NULL DEFAULT 0",
        },
        "research_sources": {
            "job_id": "VARCHAR(36)",
        },
        "provider_configs": {
            "group_id": "VARCHAR(80)",
        },
    }
    with engine.begin() as connection:
        for table, additions in additions_by_table.items():
            if table not in tables:
                continue
            existing = {
                column["name"] for column in inspector.get_columns(table)
            }
            for name, ddl in additions.items():
                if name not in existing:
                    connection.execute(
                        text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                    )
        if "provider_configs" in tables:
            connection.execute(
                text(
                    "UPDATE provider_configs "
                    "SET group_id = id "
                    "WHERE group_id IS NULL OR group_id = ''"
                )
            )
