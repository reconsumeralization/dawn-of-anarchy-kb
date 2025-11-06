# System Architecture Overview

This diagram illustrates the high-level components and interactions within the Multi-Tenant SaaS platform.

```mermaid
graph TD
    subgraph User/Client Interfaces
        Frontend[Optional Frontend App]
        CLI[CLI Tool]
        SDK[Generated SDKs]
        ExtAPI[External API Consumers]
    end

    subgraph Cloud Infrastructure (Conceptual)
        APIGW[API Gateway / Load Balancer]
        subgraph Core Services
            FastAPI[FastAPI Application (Core Service)]
            CeleryWorker[Celery Workers]
        end
        subgraph Data Stores
            Postgres[PostgreSQL Primary]
            PostgresReplica[PostgreSQL Read Replica]
            Redis[Redis Cache / Celery Backend]
            MQ[Message Queue (e.g., RabbitMQ/Kafka - Optional)]
        end
        subgraph Observability
            Logging[Logging Aggregator (e.g., CloudWatch Logs)]
            Metrics[Metrics Store (e.g., Prometheus/CloudWatch)]
            Tracing[Tracing System (e.g., Jaeger/X-Ray)]
        end
    end

    subgraph External Dependencies
        PaymentGW[Payment Gateway (e.g., Stripe)]
        OtherExtSvc[Other External Services]
    end

    User/Client Interfaces --> APIGW
    APIGW --> FastAPI

    FastAPI --> Postgres
    FastAPI --> PostgresReplica
    FastAPI --> Redis
    FastAPI --> CeleryBroker(Celery Task Broker)
    FastAPI --> MQ
    FastAPI --> PaymentGW
    FastAPI --> OtherExtSvc
    FastAPI --> Logging
    FastAPI --> Metrics
    FastAPI --> Tracing

    CeleryBroker --> CeleryWorker
    CeleryWorker --> Postgres
    CeleryWorker --> Redis
    CeleryWorker --> MQ
    CeleryWorker --> OtherExtSvc
    CeleryWorker --> Logging
    CeleryWorker --> Metrics
    CeleryWorker --> Tracing

    %% Link observability components
    Logging -- collects --> FastAPI
    Logging -- collects --> CeleryWorker
    Metrics -- collects --> FastAPI
    Metrics -- collects --> CeleryWorker
    Tracing -- collects --> FastAPI
    Tracing -- collects --> CeleryWorker

    %% Define Broker connection for clarity
    Redis -- Serves As --> CeleryBroker

```

**Component Descriptions:**

*   **User/Client Interfaces:** How users and external systems interact (Web App, CLI, SDKs, Direct API calls).
*   **API Gateway / Load Balancer:** Manages incoming traffic, SSL termination, routing, potentially basic rate limiting/auth.
*   **Core Services (FastAPI App):** The main application logic, handling API requests, business rules.
*   **Celery Workers:** Asynchronous task processors handling background jobs (webhook delivery, report generation, etc.).
*   **Database (PostgreSQL):** Primary data persistence (Primary instance for writes, Read Replica for reporting/read-heavy loads).
*   **Cache (Redis):** In-memory store for caching responses, session data, and potentially serving as the Celery Broker/Backend.
*   **Message Queue (Optional):** Dedicated queue (like RabbitMQ/Kafka) for inter-service communication or event-driven patterns if needed beyond Celery's scope.
*   **Observability Stack:** Tools for logging, metrics collection, and distributed tracing.
*   **External Dependencies:** Third-party services like payment gateways. 