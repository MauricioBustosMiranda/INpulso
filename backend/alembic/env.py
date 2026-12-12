from alembic import context
from app.core.database import engine

with engine().begin() as connection:
    connection.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS inpulso_core")
    context.configure(connection=connection, version_table_schema="inpulso_core")
    with context.begin_transaction():
        context.run_migrations()
