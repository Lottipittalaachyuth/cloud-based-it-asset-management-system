# Cloud-Based IT Asset Management System

An IT inventory application with a React dashboard, FastAPI, PostgreSQL, and a background notification inbox. Managers can create and archive assets, assign and return them, record maintenance, and reconcile a location against scanned asset tags. Employees see their own assignments and notifications. Administrators can query inventory audit events.

See the [architecture](docs/architecture.md) and the [AWS deployment runbook](infra/README.md).

![Inventory dashboard with synthetic QA data](docs/screenshots/itam-inventory.jpg)

[Sign-in screenshot](docs/screenshots/itam-sign-in.jpg) · [Reconciliation screenshot](docs/screenshots/itam-reconciliation.jpg)

## Run the full stack with Docker

Copy `.env.example` to `.env`. Replace the development passwords and add the JWT and Fernet keys described below. Start the stack from the repository root.

```sh
docker compose -f docker-compose.yml -f docker-compose.app.yml up --build -d --wait
```

Open [the dashboard](http://127.0.0.1:8080) and register a local account. Promote that account from the trusted operator shell.

```sh
docker compose -f docker-compose.yml -f docker-compose.app.yml \
  exec api python -m app.manage_roles manager@example.org manager
```

Sign in again to load the manager navigation. The Compose stack includes PostgreSQL, Redis, RabbitMQ, the migration job, the API, the worker, the scheduler, and the dashboard. The inbox receives assignment and return notifications.

## Run the backend outside Docker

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


### Authenticator MFA

Set `MFA_ENCRYPTION_KEY` in the ignored root `.env` to a Fernet key generated with `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'`. Preserve this key so enrolled accounts can continue to sign in.

1. Call `POST /api/v1/auth/mfa/setup` with a bearer token and the account password. Import the returned `provisioning_uri` into an authenticator.
2. Send the six-digit code as `otp_code` to `POST /api/v1/auth/mfa/confirm` with the same bearer token. Confirmation invalidates existing access tokens for the account.
3. Sign in with email, password, and a fresh `otp_code`.

MFA is opt-in. The container stack enables Redis-backed authentication throttling. The frontend keeps access tokens in memory. Refresh tokens and self-service MFA recovery are outside the implemented release.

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


## Delivery

GitHub Actions runs the PostgreSQL suite, builds the React bundle, checks CloudFormation, and exercises the Compose stack through the Nginx proxy. Published GitHub releases build and push backend and frontend images to GHCR with commit-SHA tags. See the [AWS runbook](infra/README.md) for copying those images to ECR, running migrations, and enabling the ECS services.
