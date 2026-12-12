from alembic import op
from app.core.model_v1 import Base

revision = "0001_core"
down_revision = None


def upgrade():
    op.execute("REVOKE ALL ON SCHEMA inpulso_core FROM PUBLIC")
    Base.metadata.create_all(op.get_bind())


def downgrade():
    Base.metadata.drop_all(op.get_bind())
