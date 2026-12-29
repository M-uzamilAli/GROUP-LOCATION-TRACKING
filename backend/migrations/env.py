from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.models import Base

# The tests pass their own address, so they can never touch the app's database.
url = context.config.attributes.get("database_url") or get_settings().database_url

engine = create_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
