# Multi-Tenant SaaS API Platform

A scalable, secure, and feature-rich API platform designed for multi-tenant SaaS applications.

## Features

- **Multi-tenancy**: Complete tenant isolation with flexible tenant resolution strategies
- **Authentication & Authorization**: Comprehensive auth system with API keys, JWT, and role-based access control
- **Rate Limiting**: Configurable rate limiting per endpoint and tenant
- **Structured Logging**: Advanced logging with correlation IDs and tenant context
- **Health Checks**: Detailed health and readiness checks for the application and dependencies
- **Error Handling**: Standardized error responses with error codes and detailed messages
- **Internationalization**: Built-in localization support
- **Database Migrations**: Safe migration strategy with distributed lock management
- **Comprehensive Documentation**: OpenAPI specification, postman collections, and interactive documentation
- **Developer Tools**: SDK generation, CLI tools, and sandbox environment

## Technology Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL with SQLAlchemy ORM and Alembic migrations
- **Caching**: Redis
- **Authentication**: JWT, API keys, OAuth2
- **Containerization**: Docker with multi-stage builds
- **CI/CD**: GitHub Actions
- **Infrastructure**: Kubernetes with Terraform IaC

## Quick Start

### Prerequisites

- Python 3.9+
- PostgreSQL 13+
- Redis 6+

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/multi-tenant-saas-api.git
   cd multi-tenant-saas-api
   ```

2. Set up a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt  # For development
   ```

4. Configure environment variables (copy from example):
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. Run database migrations:
   ```bash
   alembic upgrade head
   ```

6. Start the development server:
   ```bash
   uvicorn main:app --reload
   ```

7. Visit `http://localhost:8000/docs` for the interactive API documentation.

### Using Docker

Alternatively, you can run the application using Docker:

```bash
docker build -t multi-tenant-saas-api .
docker run -p 8000:8000 --env-file .env multi-tenant-saas-api
```

Or with Docker Compose:

```bash
docker-compose up
```

## Development Guide

### Project Structure

```
├── .github/workflows/      # CI/CD workflows
├── config/                 # Application configuration
├── data/                   # Data files (fixtures, etc.)
├── database/               # Database migrations and models
├── documentation/          # Documentation files
├── infrastructure/         # Infrastructure as Code (Terraform)
├── scripts/                # Utility scripts
├── src/                    # Application source code
│   ├── audit/              # Audit logging
│   ├── auth/               # Authentication and authorization
│   ├── endpoints/          # API endpoints
│   ├── events/             # Event handling
│   ├── exceptions/         # Custom exceptions
│   ├── integrations/       # Third-party integrations
│   ├── lib/                # Common utilities
│   ├── middleware/         # Middleware components
│   ├── models/             # Database models
│   ├── permissions/        # Permission definitions
│   ├── schemas/            # Pydantic schemas
│   ├── sessions/           # Session management
│   └── webhooks/           # Webhook handling
├── static/                 # Static assets
├── templates/              # Template files
├── tests/                  # Test suite
│   ├── api/                # API tests
│   └── unit/               # Unit tests
├── tools/                  # Developer tools
├── main.py                 # Application entrypoint
├── requirements.txt        # Production dependencies
└── requirements-dev.txt    # Development dependencies
```

### Running Tests

```bash
# Run all tests
pytest

# Run specific test category
pytest tests/unit/

# Run with coverage report
pytest --cov=src
```

### Code Style

We follow PEP 8 guidelines and use Black for code formatting:

```bash
# Format code
black src/ tests/

# Check linting
flake8 src/ tests/

# Check typing
mypy src/
```

## API Documentation

- Interactive API documentation is available at `/docs` when running the application
- OpenAPI specification is available at `/openapi.json`
- Postman collection is available in `documentation/api/postman_collection.json`

## Deployment

See the [Deployment Guide](documentation/ops/deployment_strategy.md) for detailed instructions on deploying the application.

## Contributing

Please see [CONTRIBUTING.md](CONTRIBUTING.md) for details on our code of conduct and the process for submitting pull requests.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details. 