import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import ForeignKey, String, create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

try:
    from app.database.models import Branch, Stock  # type: ignore[no-redef]
except ImportError:

    class _Base(DeclarativeBase):
        pass

    class Branch(_Base):  # type: ignore[no-redef]
        __tablename__ = "branches"

        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str] = mapped_column(String(100), unique=True)
        location: Mapped[str] = mapped_column(String(255))

    class Stock(_Base):  # type: ignore[no-redef]
        __tablename__ = "stock"

        id: Mapped[int] = mapped_column(primary_key=True)
        branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
        product_id: Mapped[str] = mapped_column(String(64))
        quantity: Mapped[int] = mapped_column(default=0)


_ENGINE: Engine | None = None
_ENGINE_URL: str | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_database_url() -> str | None:
    url = (
        os.getenv("STOCK_DATABASE_URL")
        or os.getenv("BACKOFFICE_DATABASE_URL")
        or os.getenv("DATABASE_URL")
    )
    if url and url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def require_deployed_stock_database() -> None:
    error = "Set STOCK_DATABASE_URL to the deployed PostgreSQL URL in ai_service/.env."
    database_url = get_database_url()
    if not database_url:
        raise RuntimeError(error)
    try:
        url = make_url(database_url)
    except ArgumentError:
        raise RuntimeError(error) from None
    if url.get_backend_name() != "postgresql" or not url.host:
        raise RuntimeError(error)


def _get_session_factory() -> tuple[sessionmaker[Session] | None, str | None]:
    global _ENGINE, _ENGINE_URL, _SESSION_FACTORY

    db_url = get_database_url()
    if not db_url:
        return None, "STOCK_DB_NOT_CONFIGURED"

    if _SESSION_FACTORY is None or _ENGINE_URL != db_url:
        if _ENGINE is not None:
            _ENGINE.dispose()
        connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        engine = create_engine(
            db_url,
            connect_args=connect_args,
            pool_pre_ping=True,
            future=True,
        )
        _ENGINE = engine
        _ENGINE_URL = db_url
        _SESSION_FACTORY = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            future=True,
        )

    return _SESSION_FACTORY, None


@contextmanager
def get_session() -> Iterator[tuple[Session | None, str | None]]:
    factory, err = _get_session_factory()
    if factory is None:
        yield None, err
        return

    try:
        with factory() as session:
            yield session, None
    except Exception as exc:
        yield None, f"STOCK_DB_ERROR: {type(exc).__name__}"