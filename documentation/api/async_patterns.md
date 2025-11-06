# Asynchronous API Patterns

For operations that may take a significant amount of time to complete (e.g., generating large reports, complex data processing, calling slow third-party services), a synchronous request/response model can lead to timeouts and poor user experience. This document outlines standard asynchronous patterns to handle such long-running tasks.

## Core Problem

When a client makes an API request that triggers a long-running process, holding the HTTP connection open until completion is often infeasible due to:

*   **HTTP Timeouts:** Proxies, load balancers, and clients often have connection timeouts (e.g., 30-60 seconds).
*   **Resource Consumption:** Keeping connections open consumes server resources.
*   **Client Experience:** Clients (especially web UIs) appear unresponsive.

## Recommended Patterns

### 1. Accepted (202) + Polling

This is often the **preferred and simplest** pattern for many use cases within this platform.

**Flow:**

1.  **Client Request:** Client sends a request to initiate the long-running task (e.g., `POST /api/v1/reports`).
2.  **Server Acknowledgment (202 Accepted):** The server immediately:
    *   Validates the request.
    *   Creates a task/job record in the database with a unique ID (e.g., `job_id`) and an initial status (e.g., `PENDING`).
    *   Enqueues the actual task processing logic (e.g., using Celery).
    *   Returns a `202 Accepted` status code.
    *   Includes a `Location` header pointing to a status endpoint for the job (e.g., `Location: /api/v1/jobs/{job_id}`).
    *   Optionally includes a `Retry-After` header suggesting how long the client should wait before polling (e.g., `Retry-After: 10`).
3.  **Client Polling:** The client periodically sends `GET` requests to the status endpoint (`/api/v1/jobs/{job_id}`).
4.  **Server Status Update:** The status endpoint returns the current status of the job (`PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`) and potentially progress information.
5.  **Completion/Result:** Once the status is `COMPLETED`, the response from the status endpoint can either:
    *   Include the final result directly (if small enough).
    *   Include a URL pointing to the location of the result (e.g., a download link for a generated file: `result_url: /api/v1/reports/{report_id}/download`).
    *   If `FAILED`, include error details using the standard [Error Handling Format](error_handling.md).

**Pros:**

*   Relatively simple to implement on both client and server.
*   Stateless from the server's perspective after the initial acknowledgment.
*   Widely understood and supported.
*   Allows clients to control the polling frequency.

**Cons:**

*   Polling can be inefficient, generating extra network traffic.
*   Client needs to implement polling logic.
*   Potential delay in client receiving the final result after completion.

**Example Code Snippets (Conceptual):**

```python
# Server: Initial Request Handler (FastAPI)
from fastapi import FastAPI, status, BackgroundTasks
from fastapi.responses import JSONResponse
import uuid

app = FastAPI()

@app.post("/reports", status_code=status.HTTP_202_ACCEPTED)
async def create_report(report_request: ReportRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    # 1. Create job record in DB (status=PENDING)
    await db.create_job(job_id=job_id, status="PENDING")
    
    # 2. Enqueue background task
    background_tasks.add_task(process_report, job_id, report_request)
    
    # 3. Return 202 with Location header
    status_url = f"/api/v1/jobs/{job_id}"
    headers = {"Location": status_url, "Retry-After": "10"}
    return JSONResponse(content={"job_id": job_id, "status": "PENDING", "status_url": status_url}, headers=headers)

# Server: Status Endpoint
@app.get("/jobs/{job_id}")
async def get_job_status(job_id: str):
    job = await db.get_job(job_id)
    if not job:
        raise NotFoundException(resource_type="Job", resource_id=job_id)
    
    response_data = {"job_id": job.id, "status": job.status}
    if job.status == "COMPLETED":
        response_data["result_url"] = f"/api/v1/reports/{job.result_report_id}/download"
    elif job.status == "FAILED":
        response_data["error"] = job.error_details # Assuming error stored on job
        return JSONResponse(content=response_data, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR) # Or map based on error
        
    return response_data

# Background Task (e.g., Celery task)
def process_report(job_id: str, request_data: ReportRequest):
    try:
        await db.update_job_status(job_id, "PROCESSING")
        # ... Perform long-running report generation ...
        report_id = generate_actual_report(request_data)
        await db.update_job_status(job_id, "COMPLETED", result_report_id=report_id)
    except Exception as e:
        await db.update_job_status(job_id, "FAILED", error_details=str(e))
```

### 2. Webhooks (Callback URLs)

Suitable when the client is also a server capable of receiving HTTP requests.

**Flow:**

1.  **Client Request:** Client sends a request (e.g., `POST /api/v1/process-data`) and includes a `callback_url` in the request body where it expects the result.
2.  **Server Acknowledgment (202 Accepted):** Similar to polling, the server validates, creates/enqueues a task, and returns `202 Accepted`, possibly with a `job_id`.
3.  **Server Processing:** The background task executes.
4.  **Server Callback:** Upon completion (success or failure), the server sends an HTTP POST request to the client-provided `callback_url` containing the results or error details.

**Pros:**

*   More efficient than polling; avoids unnecessary requests.
*   Client receives results proactively.

**Cons:**

*   Client needs to expose a publicly accessible HTTP endpoint.
*   Increased complexity for the client.
*   **Security:** Requires robust security measures:
    *   Validate `callback_url` (e.g., check domain, use HTTPS).
    *   Use signatures (e.g., HMAC-SHA256) to verify the callback payload originates from the server. The client needs a pre-shared secret or public key.
*   **Reliability:** Requires robust retry mechanisms on the server-side for failed callbacks (network issues, client endpoint down).

**When to Use:** Primarily for server-to-server integrations where the client system can reliably receive incoming HTTP requests.

**Platform Implementation:** Our [Webhook System](documentation/api/webhooks.md) can be leveraged for delivering results asynchronously, providing built-in security (HMAC) and retry logic.

### 3. Server-Sent Events (SSE)

Ideal for streaming updates from the server to the client over a single, long-lived HTTP connection.

**Flow:**

1.  **Client Request:** Client initiates a connection to an SSE endpoint (e.g., `GET /api/v1/stream-updates/{job_id}`), typically with `Accept: text/event-stream` header.
2.  **Server Response:** Server keeps the connection open and sends events formatted according to the SSE specification (`event:`, `data:`, `id:`, `retry:` fields).
3.  **Updates:** As the background task progresses or completes, the server pushes events (e.g., `progress`, `completion`, `error`) to the client over the open connection.

**Pros:**

*   Efficient for real-time updates from server to client.
*   Simpler than WebSockets for one-way communication (server-to-client).
*   Built-in browser support via `EventSource` API.
*   Automatic reconnection handling (configurable with `retry`).

**Cons:**

*   One-way communication (server push only).
*   Can consume server resources due to long-lived connections.
*   Less suitable for transmitting large binary data.
*   Proxy/load balancer configuration might be needed to support long-lived connections.

**When to Use:** Good for notifying web frontends about progress, real-time status changes, or events initiated by the server.

### 4. WebSockets

Provides full-duplex, persistent communication between client and server.

**Flow:**

1.  **Client Handshake:** Client initiates a WebSocket connection handshake (e.g., `ws://` or `wss://`).
2.  **Connection Established:** If successful, a persistent, bidirectional connection is established.
3.  **Communication:** Both client and server can send messages to each other at any time.

**Pros:**

*   Lowest latency, real-time, bidirectional communication.
*   Efficient for high-frequency messaging.

**Cons:**

*   Most complex pattern to implement and manage.
*   Requires specific server-side support (e.g., FastAPI supports WebSockets).
*   Stateful connections consume more server resources than stateless HTTP.
*   Requires careful handling of connection lifecycle, errors, and scaling.
*   Proxy/load balancer configuration needed.

**When to Use:** Best suited for highly interactive applications requiring true real-time, two-way communication (e.g., chat applications, collaborative editing, live dashboards with client interaction).

## Platform Preferred Approach

For most asynchronous tasks initiated by API clients, the **Accepted (202) + Polling** pattern is the recommended default due to its simplicity and broad compatibility.

*   Leverage the `Location` header pointing to a `/jobs/{job_id}` status endpoint.
*   Use background task runners like Celery for processing.
*   Provide clear status updates (`PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`).
*   Link to results (e.g., download URLs) upon completion.

**Webhooks** are suitable for server-to-server integrations where the client provides a callback URL, leveraging our existing secure webhook infrastructure.

**SSE** can be considered for specific use cases requiring real-time status updates pushed to clients (especially web UIs) without needing client-to-server communication over the same channel.

**WebSockets** should be reserved for features demanding true bidirectional real-time interaction. 