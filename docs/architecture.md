# Architecture

FastAPI exposes the inventory API. The React dashboard uses the same origin through Nginx. PostgreSQL stores users, assets, assignments, maintenance, reconciliation results, audit events, and the notification inbox. Redis limits authentication attempts when configured. Celery Beat schedules an outbox scan and RabbitMQ carries delivery tasks.

```mermaid
flowchart LR
  Browser --> Nginx
  Nginx --> React
  Nginx --> FastAPI
  FastAPI --> PostgreSQL
  FastAPI --> Redis
  FastAPI --> S3["Private S3 reconciliation archive"]
  Beat["Celery Beat"] --> RabbitMQ
  RabbitMQ --> Worker["Celery worker"]
  Worker --> RabbitMQ
  Worker --> PostgreSQL
```

```mermaid
stateDiagram-v2
  [*] --> Available
  Available --> Assigned: Assign
  Assigned --> Available: Return
  Available --> Maintenance: Start maintenance
  Maintenance --> Available: Complete maintenance
  Available --> Archived: Archive
  Archived --> [*]
```

Inventory transitions lock the asset row. Partial unique indexes enforce at most one active assignment or maintenance record per asset. Asset and workflow audit entries share the transaction with the change they record. A reconciliation compares the submitted tags with all active asset records at the specified location and persists the difference without changing asset records.

Assignment and return write notification records in the same transaction as the asset transition. The worker claims pending rows with `FOR UPDATE SKIP LOCKED`, publishes delivery messages with confirmation, and retries stale queued records. Delivery updates are idempotent. The application exposes delivered records only to their recipient.

Passwords are hashed with Argon2id. The 15-minute access token is an HS256 JWT with issuer, audience, expiry, and an account version. Each authenticated request rechecks the user's current role and activation state. TOTP secrets are encrypted with a separate key, and row locking prevents repeated codes from accepting concurrent logins.

## AWS topology and boundaries

```mermaid
flowchart TD
  User -->|HTTPS| ALB
  subgraph PrivateSubnets["Private subnets"]
    Web["ECS web task: Nginx and FastAPI"]
    Worker["ECS worker"]
    Beat["ECS scheduler"]
    Migrate["ECS one-off migration"]
    PostgreSQL
    Redis
    RabbitMQ
  end
  ALB --> Web
  Web --> PostgreSQL
  Web --> Redis
  Migrate --> PostgreSQL
  Worker --> PostgreSQL
  Worker --> RabbitMQ
  Beat --> RabbitMQ
  Web --> S3["Private S3 bucket"]
```

The CloudFormation stack accepts existing PostgreSQL, Redis, RabbitMQ, and VPC infrastructure. The task execution role reads named Secrets Manager entries. The web task role can access only the reconciliation object prefix in its private bucket.
