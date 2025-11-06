# Deployment Strategy

This document outlines the Continuous Deployment (CD) strategy for the Multi-Tenant SaaS API.

## Goals

*   Automate deployments to various environments.
*   Minimize downtime during updates.
*   Provide a reliable rollback mechanism.
*   Ensure consistency between environments.

## Environments

1.  **Development (`develop` branch):** Automatically built by CI, but not typically deployed automatically. Used for feature development and local testing.
2.  **Staging (`main` branch / `staging` tag):** Represents the pre-production environment. Deployed automatically after successful CI on the `main` branch (or manually triggered from `main`). Used for QA, UAT, and integration testing with other staging services.
3.  **Production (`production` tag / manual trigger):** The live environment serving end-users. Deployment is typically triggered manually after successful validation in Staging (e.g., by tagging a specific commit from `main` or using a release branch strategy).

## Deployment Strategy: Rolling Update

We will use a **Rolling Update** strategy, primarily managed by Kubernetes (or the chosen container orchestrator).

### How it Works:

1.  **Trigger:** A new Docker image push (from CI) to the registry for the target environment (Staging/Production) triggers the update process (or it's triggered manually via `kubectl set image` or GitOps tools like ArgoCD/Flux).
2.  **Instance Replacement:** The orchestrator gradually replaces old instances (Pods in Kubernetes) with new instances running the updated image.
3.  **Controlled Rollout:** The update proceeds instance by instance or in small batches.
    *   A new instance is started with the new image.
    *   Health checks (readiness probes in Kubernetes) are performed on the new instance.
    *   Once the new instance is healthy and ready to serve traffic, an old instance is terminated.
4.  **Availability:** This ensures that the application remains available throughout the update process, as traffic is only directed to healthy instances (old and new).
5.  **Configuration (Kubernetes Example):**
    *   `strategy: type: RollingUpdate`
    *   `rollingUpdate:`
        *   `maxUnavailable`: Controls how many instances can be unavailable during the update (e.g., `25%`).
        *   `maxSurge`: Controls how many extra instances can be created above the desired count during the update (e.g., `25%`).

### Advantages:

*   Zero (or minimal) downtime if health checks are configured correctly.
*   Simple to implement and manage with standard orchestrator features.
*   Gradual rollout allows monitoring for issues.

### Disadvantages:

*   Rollback can take as long as the initial rollout.
*   Temporarily runs mixed versions, which might cause issues if there are incompatible API or data changes between versions (requires careful design).
*   Potential for brief periods of reduced capacity if not configured carefully.

## Rollback Procedure

Rollback is typically handled by the orchestrator:

1.  **Trigger:** Initiated manually (e.g., `kubectl rollout undo deployment/your-app-deployment`) or automatically if monitoring detects critical failures during the rollout.
2.  **Action:** The orchestrator performs another rolling update, this time deploying the *previous* known-good version of the application image.
3.  **Speed:** Rollback follows the same gradual process as the initial deployment.

## Alternative Strategies (Considered)

*   **Blue/Green Deployment:** Maintains two identical environments (Blue - live, Green - idle). New version deployed to Green, tested, then traffic switched instantly. Fast rollback by switching back to Blue. Requires more infrastructure resources.
*   **Canary Deployment:** Rolls out the new version to a small subset of users/requests first. Monitor closely, then gradually increase exposure if stable. More complex to manage traffic splitting.

**Decision:** Rolling Update provides a good balance of simplicity, availability, and resource usage for the initial phase of this project.

## Database Migrations

Database schema changes (migrations) are handled separately *before* the application deployment to ensure compatibility. See `@documentation/ops/database_migrations.md` for details. 