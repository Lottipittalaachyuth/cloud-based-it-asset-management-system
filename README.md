# Cloud-Based IT Asset Management System

Phase 1 foundation for an educational portfolio enhancement. Only the health endpoint and OpenAPI smoke tests are implemented. No AWS resources are required.

## Local setup

Copy `.env.example` to `.env`, change the development passwords, then run `docker compose up -d --wait` from the repository root. In `backend/`, create a Python 3.12 virtual environment, install `requirements.txt`, run `python -m pytest -q`, then `python -m uvicorn app.main:app --reload`. Visit http://localhost:8000/health and http://localhost:8000/docs.

## Verification

Two smoke tests passed in the authoring environment (Python 3.13.5). Docker and Python 3.12 installation remain to be verified locally. No business features, performance claims or cloud deployment are verified yet.

See [architecture](docs/architecture.md) for the proposed design.
