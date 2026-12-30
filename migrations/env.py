from alembic import context
from sqlalchemy import create_engine

from ioc_pipeline.config import Settings
from ioc_pipeline.models import Base

if context.is_offline_mode():
    raise SystemExit("modo offline não suportado: rode com o MySQL no ar")

with create_engine(Settings().database_url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
