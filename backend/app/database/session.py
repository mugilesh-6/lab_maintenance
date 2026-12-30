from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _validate_postgres_url(url: str) -> str:
    if not (url.startswith("postgresql+psycopg://") or url.startswith("postgresql://")):
        raise ValueError(
            "LabPulse requires PostgreSQL 16 (DATABASE_URL must start with 'postgresql+psycopg://'). "
            "SQLite and MongoDB are not permitted."
        )
    return url


engine = create_engine(
    _validate_postgres_url(settings.DATABASE_URL),
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=1800,
    future=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
