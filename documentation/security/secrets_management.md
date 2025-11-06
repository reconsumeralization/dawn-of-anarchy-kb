# Secrets Management Strategy

This document outlines the strategy for managing sensitive information (secrets) such as API keys, database credentials, and application secret keys.

## Goals

*   Prevent secrets from being hardcoded in source code or configuration files.
*   Store secrets securely at rest and manage access control.
*   Provide a reliable way for the application and CI/CD pipelines to access necessary secrets.
*   Facilitate secret rotation.

## Chosen Strategy: AWS Secrets Manager

Given the target infrastructure is AWS (as outlined in `@documentation/ops/infrastructure.md`), **AWS Secrets Manager** is the recommended solution.

### Advantages:

*   **Managed Service:** Reduces operational overhead of managing a secrets infrastructure.
*   **Secure Storage:** Secrets are encrypted at rest using AWS KMS.
*   **Fine-Grained Access Control:** Integrates with AWS IAM for defining which users, roles, or services can access specific secrets.
*   **Rotation:** Supports automatic rotation for certain types of secrets (e.g., RDS database credentials).
*   **Auditing:** Access is logged via AWS CloudTrail.

## Implementation Details

1.  **Secret Creation:**
    *   Secrets will be created in AWS Secrets Manager within the appropriate AWS account and region for each environment (staging, production).
    *   Secrets will be named logically, e.g.:
        *   `/staging/app/database-credentials`
        *   `/production/app/database-credentials`
        *   `/production/app/jwt-secret`
        *   `/production/app/stripe-secret-key`
    *   Secrets containing multiple key-value pairs (like database credentials) will be stored as JSON strings.

2.  **Access Control (IAM):**
    *   **Application (EKS Pods):** An IAM role will be created for the application's Kubernetes Service Account (using IRSA - IAM Roles for Service Accounts). This role will be granted `secretsmanager:GetSecretValue` permission ONLY for the specific secrets the application needs in that environment.
    *   **CI/CD Pipeline (GitHub Actions):** An IAM role will be configured for GitHub Actions (using OIDC) allowing it to assume roles in AWS. This role will be granted `secretsmanager:GetSecretValue` permission for secrets needed during the build or deployment process (e.g., database URL for migrations, registry credentials if stored in Secrets Manager).
    *   **Developers/Ops:** Access for manual inspection will be granted via specific IAM user/group policies following the principle of least privilege.

3.  **Application Integration:**
    *   The application will use the AWS SDK (Boto3) to fetch secrets during startup or on-demand.
    *   The `@config/settings.py` loader will be modified to attempt fetching values from Secrets Manager if an environment variable placeholder indicates it (e.g., `AWS_SECRET:/path/to/secret:key_name`).
    *   Fetched secrets will populate the Pydantic settings models.
    *   Credentials will *not* be logged.

4.  **Database Migrations (CD):**
    *   The migration job (e.g., Kubernetes Job) will run with an IAM role (IRSA) allowing it to fetch the database credentials from Secrets Manager.
    *   The database URL will be constructed using the fetched credentials before running `alembic upgrade`.

## Alternative Strategies Considered

*   **HashiCorp Vault:** Powerful, feature-rich, cloud-agnostic. Requires self-hosting or using HashiCorp Cloud Platform, adding operational overhead compared to AWS Secrets Manager within an AWS environment.
*   **Encrypted Environment Variables:** Using tools like `chamber` or `ssm-env` to inject secrets stored in SSM Parameter Store (potentially encrypted) into environment variables. Simpler for some use cases but less feature-rich than Secrets Manager (e.g., limited rotation capabilities).
*   **Kubernetes Secrets:** Native Kubernetes objects. Base64 encoded by default, not truly encrypted at rest without additional configuration (e.g., etcd encryption, integration with external KMS). Less ideal for sensitive production secrets compared to dedicated managers.

**Decision:** AWS Secrets Manager provides the best balance of security, manageability, and integration within the target AWS ecosystem. 