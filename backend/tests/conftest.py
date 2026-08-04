from __future__ import annotations

import os
from collections.abc import Generator, Iterator

import psycopg
import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import URL, make_url
from sqlalchemy.orm import Session, sessionmaker


def _base_database_url() -> URL:
    raw = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://drone:drone@localhost:5432/dronedb",
    )
    return make_url(raw)


def _to_psycopg_dsn(url: URL) -> str:
    return url.render_as_string(hide_password=False).replace(
        "postgresql+psycopg://", "postgresql://"
    )


_base_url = _base_database_url()
_test_url = _base_url.set(database=f"{_base_url.database}_test")

# Point the app's Settings/engine at the test database for the rest of this
# process *before* app.db.session (and its module-level engine) get imported.
os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)


def _ensure_test_database_exists() -> None:
    maintenance_dsn = _to_psycopg_dsn(_base_url.set(database="postgres"))
    with psycopg.connect(maintenance_dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (_test_url.database,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{_test_url.database}"')


_ensure_test_database_exists()

from app.db.models import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    engine = create_engine(_test_url, pool_pre_ping=True)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Generator[Session, None, None]:
    TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def app(db_session: Session):
    application = create_app()

    def override_get_db() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db] = override_get_db
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
async def async_client(app):
    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
