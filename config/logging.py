"""
Structured logging configuration using structlog.

This module provides consistent structured logging for the application.
"""
import logging
import sys
import time
from typing import Any, Dict, List, Optional

import structlog
from structlog.types import Processor

from .settings import settings

def timestamper(logger: Any, log_method: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Add timestamps in both ISO8601 and UNIX format."""
    event_dict["timestamp"] = time.time()
    event_dict["isotime"] = time.strftime("%Y-%m-%dT%H:%M:%S.%fZ", time.gmtime())
    return event_dict

def add_app_context(logger: Any, log_method: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Add application context to log entries."""
    event_dict["app_name"] = settings.app.name
    event_dict["environment"] = settings.app.environment
    event_dict["version"] = settings.app.version
    return event_dict

def setup_logging() -> None:
    """Configure structlog based on environment."""
    log_level = settings.logging.level.upper()
    log_format = settings.logging.format.lower()
    
    # Define shared processors
    shared_processors: List[Processor] = [
        structlog.contextvars.merge_contextvars,  # Add context from contextvars
        structlog.stdlib.add_log_level,           # Add log level
        structlog.stdlib.add_logger_name,         # Add logger name
        add_app_context,                          # Add app context
        timestamper,                              # Add timestamp
        structlog.processors.format_exc_info,     # Format exception info
    ]
    
    # Configure output-specific processors based on format
    if log_format == "json":
        # Production: JSON for structured logging systems
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,  # Convert exceptions to dict
            structlog.processors.JSONRenderer(sort_keys=True),
        ]
        formatter_processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(sort_keys=True),
        ]
    else:
        # Development: Human-readable console output
        processors = shared_processors + [
            structlog.dev.set_exc_info,
            structlog.dev.ConsoleRenderer(colors=True),
        ]
        formatter_processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]
    
    # Configure stdlib and structlog integration
    handler = logging.StreamHandler(sys.stdout)
    
    # Create formatter for stdlib logging
    formatter = structlog.stdlib.ProcessorFormatter(
        processor=formatter_processors[-1],  # Extract renderer
        foreign_pre_chain=formatter_processors[:-1]  # Use shared processors
    )
    
    handler.setFormatter(formatter)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(log_level)
    
    # Set levels for specific libraries
    if settings.logging.silence_loggers:
        for logger_name in settings.logging.silence_loggers:
            logging.getLogger(logger_name).setLevel(logging.WARNING)
    
    # Configure structlog
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    logger = structlog.get_logger("logging")
    logger.info(
        "Logging configured",
        level=log_level,
        format=log_format,
    )

# Optional: Add a convenience function to get a logger
def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a structured logger with the given name."""
    return structlog.get_logger(name)

# Call setup on import? Or call explicitly in main app setup.
# setup_logging() 