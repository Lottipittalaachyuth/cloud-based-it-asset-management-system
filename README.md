# Cloud-Based IT Asset Management System

A FastAPI and PostgreSQL backend for recording, searching, updating, and archiving IT assets. Categories and assets are available under `/api/v1`. The [architecture notes](docs/architecture.md) describe the planned modules.

## Run locally

From the repository root, copy `.env.example` to `.env` and set local development passwords. Start PostgreSQL with `docker compose up -d --wait postgres`.

```sh
cd backend
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or [check service health](http://127.0.0.1:8000/health). Keep this development server on loopback. Set `JWT_SIGNING_KEY` in the ignored root `.env` to a randomly generated secret of at least 32 bytes. Use a separate secret per deployment.

Register with `POST /api/v1/auth/register`, sign in with `POST /api/v1/auth/login`, and use the returned access token in the `Authorization: Bearer` header. Registration creates employee accounts. Employees can retrieve their profile and read categories. Managers and admins can manage categories and assets. From a trusted operator shell in `backend/`, promote an existing account with `python -m app.manage_roles user@example.org manager`.

## Test with isolated PostgreSQL

From the repository root, start a disposable database on a separate port.

```sh
docker run --rm -d --name itam-qa-postgres \
  -e POSTGRES_DB=asset_management_test -e POSTGRES_USER=ci \
  -e POSTGRES_PASSWORD=ci_ephemeral -p 127.0.0.1:55432:5432 postgres:16
docker exec itam-qa-postgres pg_isready -U ci -d asset_management_test
```

Once PostgreSQL accepts connections, use the Python environment from the setup above.

```sh
cd backend
TEST_DATABASE_URL=postgresql+psycopg://ci:ci_ephemeral@127.0.0.1:55432/asset_management_test \
  python -m pytest -q
docker stop itam-qa-postgres
```

The test suite applies Alembic migrations in a randomly named schema, rolls back each test transaction, and removes the schema on teardown. GitHub Actions runs the same suite with PostgreSQL 16.
