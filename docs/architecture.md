# Proposed architecture

Modular monolith: HTTP routers delegate to services, which coordinate repositories and transactional writes. PostgreSQL is authoritative; Redis is a disposable cache. An outbox supports reliable delivery to RabbitMQ and Celery. Private S3 stores documents.

```mermaid
flowchart TD
  React --> FastAPI
  FastAPI --> Services
  Services --> Repositories
  Repositories --> PostgreSQL
  Services --> Redis
  Services --> S3
  PostgreSQL --> OutboxRelay
  OutboxRelay --> RabbitMQ
  RabbitMQ --> Celery
```

Public registration grants employee access only. Managers have inventory permissions; admins manage roles and audit access. Enforce ownership on employee queries. Use Argon2id, short-lived JWTs, rotating hashed refresh tokens, TOTP with encrypted secrets, and private S3 objects. Use unique asset tags and a partial unique index on active assignments. Archive rather than hard-delete assets. No cloud provisioning in Phase 1.
