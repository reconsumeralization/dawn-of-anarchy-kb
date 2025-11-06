#!/usr/bin/env python3
"""
Safe Alembic migration script for deployments.

This script runs Alembic migrations in a safe manner, with leader election
to prevent multiple instances running migrations simultaneously and proper
logging and error handling.
"""

import argparse
import logging
import os
import socket
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta

import redis
import structlog
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = structlog.get_logger(__name__)

# Set up Redis lock configuration
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
LOCK_KEY = "migration_lock"
LOCK_TTL = 300  # Lock expires after 5 minutes
LOCK_RETRY_INTERVAL = 5  # Retry acquiring lock every 5 seconds
LOCK_RETRY_MAX = 12  # Retry for up to 1 minute

class MigrationLockError(Exception):
    """Exception raised when unable to acquire migration lock."""
    pass

@contextmanager
def acquire_migration_lock(redis_client, hostname):
    """
    Acquire a distributed lock to ensure only one instance runs migrations.
    
    Args:
        redis_client: Redis client
        hostname: Current hostname for lock identification
        
    Raises:
        MigrationLockError: If unable to acquire the lock
    """
    lock_acquired = False
    retry_count = 0
    
    # Try to acquire the lock
    while not lock_acquired and retry_count < LOCK_RETRY_MAX:
        # Try to set the lock with NX (only if it doesn't exist)
        lock_acquired = redis_client.set(
            LOCK_KEY,
            f"{hostname}:{datetime.now().isoformat()}",
            nx=True,
            ex=LOCK_TTL
        )
        
        if lock_acquired:
            logger.info("Migration lock acquired", hostname=hostname)
            break
            
        # If lock exists, check who holds it
        current_lock = redis_client.get(LOCK_KEY)
        logger.warning(
            "Migration lock already held",
            holder=current_lock,
            retry_count=retry_count
        )
        
        # Wait before retrying
        retry_count += 1
        time.sleep(LOCK_RETRY_INTERVAL)
    
    if not lock_acquired:
        raise MigrationLockError(
            f"Failed to acquire migration lock after {retry_count} attempts."
        )
    
    try:
        # Yield control back to the caller
        yield
    finally:
        # Release the lock
        redis_client.delete(LOCK_KEY)
        logger.info("Migration lock released", hostname=hostname)

def wait_for_database(db_url, max_retries=20, retry_interval=3):
    """
    Wait for the database to be available.
    
    Args:
        db_url: Database URL
        max_retries: Maximum number of retries
        retry_interval: Seconds between retries
        
    Returns:
        bool: True if database is available, False otherwise
    """
    engine = create_engine(db_url)
    retries = 0
    
    logger.info("Checking database connection")
    
    while retries < max_retries:
        try:
            connection = engine.connect()
            result = connection.execute(text("SELECT 1"))
            result.close()
            connection.close()
            logger.info("Database is available")
            return True
        except OperationalError as e:
            retries += 1
            logger.warning(
                "Database not available yet, retrying...",
                retry_count=retries,
                max_retries=max_retries,
                error=str(e)
            )
            time.sleep(retry_interval)
    
    logger.error(
        "Database connection failed after maximum retries",
        max_retries=max_retries
    )
    return False

def check_migration_status(alembic_cfg):
    """
    Check if migrations are up to date.
    
    Args:
        alembic_cfg: Alembic configuration
        
    Returns:
        bool: True if migrations are up to date, False otherwise
    """
    try:
        # We can use alembic.script.ScriptDirectory to check the migration status,
        # but for simplicity, we'll use alembic check command here
        result = command.check(alembic_cfg)
        return result
    except Exception as e:
        logger.error("Failed to check migration status", error=str(e))
        return False

def run_migrations(alembic_cfg, migration_type="upgrade", revision="head"):
    """
    Run the migrations.
    
    Args:
        alembic_cfg: Alembic configuration
        migration_type: Type of migration to run (upgrade, downgrade)
        revision: Migration revision target
    """
    logger.info("Running Alembic migrations", migration_type=migration_type, revision=revision)
    
    try:
        if migration_type == "upgrade":
            command.upgrade(alembic_cfg, revision)
        elif migration_type == "downgrade":
            command.downgrade(alembic_cfg, revision)
        elif migration_type == "stamp":
            command.stamp(alembic_cfg, revision)
        else:
            logger.error("Unknown migration type", migration_type=migration_type)
            return
            
        logger.info("Migrations completed successfully")
    except SQLAlchemyError as e:
        logger.error("Database error during migration", error=str(e))
        raise
    except Exception as e:
        logger.error("Migration failed", error=str(e))
        raise

def main():
    """Run the migration script."""
    parser = argparse.ArgumentParser(description="Run Alembic migrations safely")
    parser.add_argument(
        "--alembic-ini",
        default="alembic.ini",
        help="Path to alembic.ini file"
    )
    parser.add_argument(
        "--revision",
        default="head",
        help="Migration revision target (default: head)"
    )
    parser.add_argument(
        "--type",
        choices=["upgrade", "downgrade", "stamp"],
        default="upgrade",
        help="Migration type (default: upgrade)"
    )
    parser.add_argument(
        "--skip-lock",
        action="store_true",
        help="Skip distributed locking (not recommended in production)"
    )
    
    args = parser.parse_args()
    
    # Get database URL from environment or use the one in alembic.ini
    db_url = os.environ.get("DATABASE_URL")
    
    # Create Alembic configuration
    alembic_cfg = Config(args.alembic_ini)
    if db_url:
        # Override URL from environment if provided
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    
    # Get hostname for lock identification
    hostname = socket.gethostname()
    
    try:
        # Wait for the database to be available
        if not wait_for_database(
            db_url or alembic_cfg.get_main_option("sqlalchemy.url")
        ):
            logger.error("Database not available, aborting migrations")
            sys.exit(1)
        
        # Acquire distributed lock if not skipping
        if args.skip_lock:
            logger.warning("Skipping distributed lock (not recommended in production)")
            run_migrations(alembic_cfg, args.type, args.revision)
        else:
            # Connect to Redis
            redis_client = redis.from_url(REDIS_URL)
            
            # Acquire lock and run migrations
            with acquire_migration_lock(redis_client, hostname):
                # Check if migrations are needed
                if check_migration_status(alembic_cfg):
                    logger.info("Database schema already up to date")
                else:
                    run_migrations(alembic_cfg, args.type, args.revision)
    
    except MigrationLockError as e:
        logger.error("Lock acquisition failed", error=str(e))
        sys.exit(1)
    except Exception as e:
        logger.error("Migration script failed", error=str(e))
        sys.exit(1)

if __name__ == "__main__":
    main() 