"""
Application settings and configuration.

This module loads and validates configuration from environment variables.
"""

import os
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    Field,
    PostgresDsn,
    validator,
)
from pydantic_settings import BaseSettings

class LogLevel(str, Enum):
    """Valid log levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

class Environment(str, Enum):
    """Valid application environments."""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"

class TenantResolverMode(str, Enum):
    """Valid tenant resolver modes."""
    HEADER = "header"
    SUBDOMAIN = "subdomain"
    TOKEN = "token"
    PATH = "path"

class LoggingSettings(BaseModel):
    """Logging configuration settings."""
    level: LogLevel = Field(
        default=LogLevel.INFO,
        description="Logging level"
    )
    json_format: bool = Field(
        default=True,
        description="Whether to use JSON formatting for logs (recommended for production)"
    )
    log_request_body: bool = Field(
        default=False,
        description="Whether to log request bodies (can expose sensitive data)"
    )
    log_response_body: bool = Field(
        default=False,
        description="Whether to log response bodies (can be verbose)"
    )

class DatabaseSettings(BaseModel):
    """Database configuration settings."""
    url: PostgresDsn = Field(
        default="postgresql://postgres:postgres@localhost:5432/multitenant_saas",
        description="PostgreSQL connection string"
    )
    pool_size: int = Field(
        default=5,
        description="Database connection pool size"
    )
    max_overflow: int = Field(
        default=10,
        description="Maximum overflow connections beyond pool size"
    )
    echo: bool = Field(
        default=False,
        description="Whether to echo SQL statements (for debugging)"
    )

class RedisSettings(BaseModel):
    """Redis configuration settings."""
    url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection string"
    )
    enable: bool = Field(
        default=True,
        description="Whether to enable Redis caching"
    )

class TenantSettings(BaseModel):
    """Multi-tenancy configuration settings."""
    resolver_mode: TenantResolverMode = Field(
        default=TenantResolverMode.HEADER,
        description="How to resolve tenant ID from requests"
    )
    header_name: Optional[str] = Field(
        default="X-Tenant-ID",
        description="Header name for tenant ID (if using header mode)"
    )
    domain_template: Optional[str] = Field(
        default="{tenant}.example.com",
        description="Domain template for subdomain resolution (if using subdomain mode)"
    )
    path_param_name: Optional[str] = Field(
        default="tenant_id",
        description="Path parameter name for tenant ID (if using path mode)"
    )
    cache_tenant_info: bool = Field(
        default=True,
        description="Whether to cache tenant information for faster resolution"
    )
    tenant_cache_ttl: int = Field(
        default=300,  # 5 minutes
        description="TTL for tenant cache in seconds"
    )

class SecuritySettings(BaseModel):
    """Security configuration settings."""
    allowed_origins: List[str] = Field(
        default=["*"],
        description="CORS allowed origins"
    )
    jwt_secret: str = Field(
        default="CHANGE_ME_IN_PRODUCTION",
        description="Secret key for JWT signing"
    )
    jwt_algorithm: str = Field(
        default="HS256",
        description="Algorithm for JWT signing"
    )
    access_token_expire_minutes: int = Field(
        default=30,
        description="Access token expiration time in minutes"
    )
    password_min_length: int = Field(
        default=8,
        description="Minimum password length"
    )
    password_reset_token_expire_hours: int = Field(
        default=24,
        description="Password reset token expiration time in hours"
    )
    api_key_prefix: str = Field(
        default="sk_",
        description="Prefix for API keys (for easy identification)"
    )
    
    @validator("allowed_origins", pre=True)
    def parse_allowed_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Parse allowed origins from string or list."""
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

class RateLimitSettings(BaseModel):
    """Rate limiting configuration settings."""
    enabled: bool = Field(
        default=True,
        description="Whether to enable rate limiting"
    )
    default_limit: str = Field(
        default="100/minute",
        description="Default rate limit per minute"
    )
    redis_enabled: bool = Field(
        default=True,
        description="Whether to use Redis for rate limiting (vs. in-memory)"
    )
    strategy: str = Field(
        default="fixed-window",
        description="Rate limiting strategy (fixed-window, sliding-window, etc.)"
    )

class AppSettings(BaseModel):
    """Application-specific settings."""
    name: str = Field(
        default="Multi-Tenant SaaS API",
        description="Application name"
    )
    version: str = Field(
        default="0.1.0",
        description="Application version"
    )

class Settings(BaseSettings):
    """Main settings class that aggregates all settings."""
    app_env: Environment = Field(
        default=Environment.DEVELOPMENT,
        description="Application environment"
    )
    debug: bool = Field(
        default=False,
        description="Debug mode"
    )
    
    logging: LoggingSettings = LoggingSettings()
    db: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    tenant: TenantSettings = TenantSettings()
    security: SecuritySettings = SecuritySettings()
    rate_limit: RateLimitSettings = RateLimitSettings()
    app: AppSettings = AppSettings()
    
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "env_nested_delimiter": "__",
        "case_sensitive": False,
        "validate_assignment": True,
        "extra": "ignore",
        "arbitrary_types_allowed": True
    }

# Create settings instance
settings = Settings()

# Adjust settings based on environment
if settings.app_env == Environment.DEVELOPMENT:
    # Development-specific settings
    settings.debug = True
    settings.logging.level = LogLevel.DEBUG
    settings.logging.json_format = False
elif settings.app_env == Environment.PRODUCTION:
    # Production-specific settings
    settings.debug = False
    settings.logging.level = LogLevel.INFO
    settings.logging.json_format = True

print(f"Settings loaded: {settings.app_env}") 