# Stage 1: Build environment with dependencies
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies if needed (e.g., for C extensions)
# RUN apt-get update && apt-get install -y --no-install-recommends gcc build-essential && rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker cache
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# Stage 2: Production environment
FROM python:3.11-slim

WORKDIR /app

# Create a non-root user for security
RUN groupadd -r appuser && useradd --no-log-init -r -g appuser appuser
RUN chown appuser:appuser /app

# Copy built wheels from builder stage
COPY --from=builder /wheels /wheels

# Install dependencies from wheels
RUN pip install --no-cache /wheels/* && rm -rf /wheels

# Copy application code
COPY --chown=appuser:appuser . .

# Set user
USER appuser

# Expose port (default for FastAPI/Uvicorn)
EXPOSE 8000

# Set environment variables (can be overridden)
ENV APP_ENV=production
ENV PYTHONUNBUFFERED=1

# Command to run the application using Uvicorn
# Assumes your FastAPI app instance is named 'app' in 'main.py'
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"] 