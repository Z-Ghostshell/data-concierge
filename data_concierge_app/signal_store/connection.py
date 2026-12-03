from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from data_concierge_app.settings import get_settings

_engine = None
_session_maker = None


def _ensure_engine():
    global _engine, _session_maker
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            settings.SIGNAL_STORE_DATABASE_URL,
            pool_size=settings.SIGNAL_STORE_POOL_SIZE,
            max_overflow=settings.SIGNAL_STORE_MAX_OVERFLOW,
            pool_timeout=settings.SIGNAL_STORE_POOL_TIMEOUT,
            pool_pre_ping=True,
        )
        _session_maker = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    return _engine, _session_maker


def get_signal_store_engine():
    eng, _ = _ensure_engine()
    return eng


@contextmanager
def get_signal_store_session() -> Generator[Session, None, None]:
    _, maker = _ensure_engine()
    db = maker()
    try:
        yield db
    finally:
        db.close()


def reset_signal_store_engine() -> None:
    """Clear cached engine (tests)."""
    global _engine, _session_maker
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_maker = None
