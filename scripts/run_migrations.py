from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

BASE_REVISION = "20260320_000001"
HEAD_REVISION = "head"
KNOWN_APP_TABLES = {
    "analysis_runs",
    "audit_logs",
    "knowledge_documents",
    "knowledge_chunks",
    "recommendations",
    "requirements",
    "initiatives",
    "outcomes",
    "innovation_opportunities",
    "connector_states",
    "market_signals",
    "ingested_signals",
    "users",
    "outcome_feedback",
    "user_sessions",
    "learning_weights",
}


def build_config() -> Config:
    repo_root = Path(__file__).resolve().parents[1]
    config = Config(str(repo_root / "alembic.ini"))
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        config.set_main_option("sqlalchemy.url", database_url)
    return config


def ensure_legacy_database_is_stamped(config: Config) -> None:
    database_url = config.get_main_option("sqlalchemy.url")
    engine = create_engine(database_url, future=True)
    try:
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
        if not table_names:
            return
        if "alembic_version" in table_names:
            return
        if not (table_names & KNOWN_APP_TABLES):
            return
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        command.stamp(config, BASE_REVISION)
    finally:
        engine.dispose()


def main() -> None:
    config = build_config()
    ensure_legacy_database_is_stamped(config)
    command.upgrade(config, HEAD_REVISION)


if __name__ == "__main__":
    main()

