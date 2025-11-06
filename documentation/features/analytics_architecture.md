# Reporting & Analytics Architecture

This document outlines the architectural decisions for the reporting and analytics engine.

## Goals

*   Provide a mechanism to query and aggregate application data for insights.
*   Isolate reporting workload from the primary transactional database.
*   Ensure data isolation between tenants.
*   Provide a foundation for future enhancements (e.g., user-defined reports, near real-time analytics).

## Data Source Decision: Read Replica

**Chosen Source:** A dedicated **Read Replica** of the primary PostgreSQL database.

**Justification:**

1.  **Performance Isolation:** Running potentially complex and long-running analytical queries directly against the primary database poses a significant risk to the performance and responsiveness of the main application, impacting user experience. A read replica isolates this read-heavy workload.
2.  **Data Freshness:** Provides reasonably up-to-date data (replication lag is usually minimal, seconds to minutes) suitable for many operational reporting needs.
3.  **Simplicity:** Compared to setting up a full Data Warehouse (DW) or Data Lake (DL) with ETL/CDC pipelines, using a read replica is significantly simpler to provision and manage initially, leveraging existing database technology.
4.  **Consistency:** Uses the same schema as the primary database, simplifying query development initially.

**Alternatives Considered:**

*   **Primary Database:** Rejected due to high risk of performance degradation for the main application.
*   **Data Warehouse/Data Lake:** Considered the ideal long-term solution for complex analytics, historical analysis, and integrating data from multiple sources. However, it introduces significant complexity (ETL/CDC pipeline development, schema management (e.g., star schema), infrastructure cost, potential data latency). This is a viable *future evolution* but overkill for the initial requirement.

**Implementation Notes:**

*   The read replica URL should be configured via environment variables (e.g., `DATABASE_READ_REPLICA_URL` in `@config/settings.py`).
*   The reporting engine (`@src/lib/reporting/query_engine.py`) will be configured to connect specifically to this read replica.
*   Monitoring of replication lag will be important.

## Future Evolution: Data Warehouse

As reporting needs grow more complex or require integrating external data, migrating to a dedicated Data Warehouse (e.g., Snowflake, BigQuery, Redshift) populated via Change Data Capture (CDC) tools (like Debezium) or batch ETL processes will be the next logical step. This allows for optimized analytical schemas and better scalability for heavy analytical workloads. 