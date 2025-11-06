import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata

# TODO: Import your Base model from your application's models
# Example:
# from src.models.base import Base # Assuming you have a Base class
# target_metadata = Base.metadata
target_metadata = None # Set to None initially until models are fully defined with Base

# other values from the config, defined by the needs of env.py,
# can be acquired:s
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_database_url():
    """Gets the database URL from environment variables."""
    # Use the primary database URL for migrations
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL environment variable is not set.")
    return db_url

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    # Get the database URL from environment variable
    db_url = get_database_url()

    # Create SQLAlchemy engine configuration dictionary
    engine_config = {
        "sqlalchemy.url": db_url,
        # Add other engine options if needed, e.g., pool size from settings
        # "pool_size": os.getenv("DB_POOL_SIZE", 10),
        # "max_overflow": os.getenv("DB_MAX_OVERFLOW", 20),
    }

    connectable = engine_from_config(
        engine_config, # Pass the dictionary directly
        prefix="sqlalchemy.",
        poolclass=pool.NullPool, # Use NullPool for migration script
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online() 