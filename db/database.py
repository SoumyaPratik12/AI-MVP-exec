from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import close_all_sessions, declarative_base, sessionmaker

from config.settings import DATABASE_URL

Base = declarative_base()


def _create_engine():
    connect_args = {}
    if DATABASE_URL.startswith("sqlite"):
        db_path = DATABASE_URL.replace("sqlite:///", "", 1)
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        connect_args["check_same_thread"] = False
    return create_engine(DATABASE_URL, future=True, connect_args=connect_args)


engine = _create_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def dispose_engine() -> None:
    close_all_sessions()
    engine.dispose()
