import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.config import get_database_url
from app.db.session import get_db
from app.main import app


@pytest.fixture(scope="session")
def test_engine():
    url = make_url(os.environ["TEST_DATABASE_URL"])
    if url.drivername != "postgresql+psycopg" or not (url.database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must use postgresql+psycopg and a database ending in _test")
    app_url = get_database_url()
    if url.database == app_url.database:
        pytest.fail("Use a separate database for integration tests")

    schema = f"test_{uuid4().hex}"
    admin_engine = create_engine(url)
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        with admin_engine.begin() as connection:
            connection.execute(CreateSchema(schema))
        try:
            backend_dir = Path(__file__).resolve().parents[1]
            config = Config(str(backend_dir / "alembic.ini"))
            config.set_main_option("script_location", str(backend_dir / "alembic"))
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
            yield engine
        finally:
            engine.dispose()
            with admin_engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin_engine.dispose()


@pytest.fixture
def db(test_engine):
    with test_engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            bind=connection,
            autoflush=False,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            try:
                yield session
            finally:
                session.close()
                transaction.rollback()


@pytest.fixture
def api(db):
    app.dependency_overrides[get_db] = lambda: db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def account(api, monkeypatch):
    monkeypatch.setenv("JWT_SIGNING_KEY", uuid4().hex + uuid4().hex)
    credentials = {"email": "qa@example.org", "password": "qa-password-only-for-tests"}
    result = api.post("/api/v1/auth/register", json={"full_name": "QA User", **credentials})
    assert result.status_code == 201
    return result.json(), credentials


@pytest.fixture
def manager_headers(api, db, account):
    from uuid import UUID

    from app.models.user import User

    profile, credentials = account
    db.get(User, UUID(profile["id"])).role = "manager"
    db.commit()
    result = api.post("/api/v1/auth/login", json=credentials)
    assert result.status_code == 200
    return {"Authorization": f"Bearer {result.json()['access_token']}"}
