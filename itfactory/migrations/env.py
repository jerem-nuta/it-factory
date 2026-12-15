"""Alembic: runs the migrations of itfactory/migrations/versions on the database IT Factory uses."""
from alembic import context

from itfactory.tables import Base

connection = context.config.attributes["connection"]
context.configure(connection=connection, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
