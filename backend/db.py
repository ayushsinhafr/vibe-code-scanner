import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base


def _default_sqlite_url() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return f"sqlite:///{os.path.join(base_dir, 'vibescan.db')}"


DATABASE_URL = os.getenv("DATABASE_URL") or _default_sqlite_url()

# SQLite needs check_same_thread=False for FastAPI threaded context
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Import models so metadata is registered
    from models import ScanReport, ApiKey  # noqa: F401

    Base.metadata.create_all(bind=engine)
