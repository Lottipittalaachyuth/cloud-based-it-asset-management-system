# AWS deployment

`itam.yml` defines a TLS load balancer, private ECS Fargate tasks, CloudWatch Logs, and a private, encrypted, versioned S3 archive. It uses an existing VPC. The optional `data.yml` template adds private Amazon RDS for PostgreSQL, ElastiCache for Redis, and Amazon MQ for RabbitMQ. The template has been statically validated. Live AWS provisioning and smoke testing require an approved deployment.

## Prerequisites

- A VPC with two public and two private subnets in separate availability zones. Private subnets need outbound access through NAT or the appropriate VPC endpoints for image pulls, AWS Logs, Secrets Manager, and S3.
- An ACM certificate in the same region and a DNS name covered by it. Limit the load balancer's ingress to a trusted client CIDR.
- PostgreSQL, Redis, and RabbitMQ endpoints reachable from the ECS task security group. Suitable managed services are Amazon RDS, ElastiCache, and Amazon MQ. Configure TLS for each service and restrict ingress to the task security group.
- Secrets Manager entries for the PostgreSQL SQLAlchemy URL, the AMQPS URL, the Redis TLS URL, the JWT signing key, and the Fernet key. The template accepts full secret ARNs and expects each value to be a plain string. Add explicit KMS decrypt permission for any customer-managed key in use.
- Release images in accessible ECR repositories. The GitHub release job publishes SHA tags to GHCR. Copy those released images to ECR and pass ECR digest references to CloudFormation. This deployment does not rely on a GitHub token in ECS.

## Stateful services

If you use `data.yml`, start it before the ECS stack. It creates single-instance services for a small deployment and retains PostgreSQL snapshots on deletion or replacement. Use the generated operator secrets to bootstrap dedicated application credentials. Create runtime URL secrets from those credentials and the outputs. Use `sslmode=verify-full&sslrootcert=/etc/ssl/itam-rds-bundle.pem` for RDS, `rediss://` for Redis, and `amqps://` for RabbitMQ. The backend image ships the checksum-verified commercial RDS trust bundle. Refresh the pinned checksum during an intentional CA bundle update.

Allow TCP 5432, 6379, and 5671 from `TasksSecurityGroupId` into `DataSecurityGroupId`. Make the operator bootstrap through a trusted private management host or equivalent. AWS availability and pricing vary by region.

## Rollout

1. Run `cfn-lint infra/itam.yml infra/data.yml`. Review a CloudFormation change set and AWS costs before executing it. On first deployment, keep `StartServices=no`.
2. Allow the stack's `TasksSecurityGroupId` to reach the stateful services, then run the `MigrationTaskArn` once in Fargate using `ClusterName`, the private subnets, and that security group. Wait for the task to exit and check that the migration container exit code is zero.
3. Update the stack to `StartServices=yes`. Create the DNS alias for the HTTPS load balancer and verify the target is healthy. Check sign-in, asset assignment, inbox delivery, and reconciliation archive upload using a disposable test account.
4. For subsequent incompatible schema changes, stage a maintenance window. Set `StartServices=no`, update task definitions with new digests, run the new migration, then reenable services. Keep the prior digests and back up PostgreSQL before changes. Check schema compatibility before rolling back images.

The API's `POST /api/v1/inventory/reconciliations/{id}/archive` endpoint writes an encrypted JSON report and returns a five-minute signed download URL. Treat the URL as confidential for its lifetime.
