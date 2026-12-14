"""Alembic: runs the migrations of adminbox/migrations/versions on the database Adminbox uses."""
from alembic import context

from adminbox.tables import Base

connection = context.config.attributes["connection"]
context.configure(connection=connection, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
