"""
Logging configuration for the application.

Sets up structured logging with appropriate formatters and handlers.
"""
import logging
import sys
from typing import Optional

import structlog
from structlog.types import Processor

from config.settings import settings


def configure_logging(log_level: Optional[str] = None) -> None:
    """
    Configure the logging system.
    
    Args:
        log_level: Override the log level from settings if provided
    """
    # Set log level from settings or parameter
    level = log_level or settings.logging.level
    level_name = level.upper() if isinstance(level, str) else level.name
    log_level_num = getattr(logging, level_name)
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        level=log_level_num,
        stream=sys.stdout,
    )
    
    # Configure shared processors for structlog
    shared_processors: list[Processor] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
    ]
    
    # Add JSON formatter for production or pretty formatter for development
    if settings.logging.json_format:
        # JSON formatter for production
        shared_processors.append(structlog.processors.format_exc_info)
        shared_processors.append(structlog.processors.JSONRenderer())
    else:
        # Console formatter for development
        shared_processors.append(structlog.dev.ConsoleRenderer(colors=True))
    
    # Configure structlog
    structlog.configure(
        processors=shared_processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Suppress noisy loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    
    # Log configuration completed
    logger = structlog.get_logger(__name__)
    logger.info(
        "Logging configured",
        log_level=level_name,
        json_format=settings.logging.json_format
    )

# Example usage: Get a logger instance
# logger = structlog.get_logger(__name__)
# logger.info("Example structured log.", key="value") 