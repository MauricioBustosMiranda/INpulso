from alembic import op
from app.core.model_v1 import Profile, Company, Membership, Branch

revision = "0001_core"
down_revision = None


def upgrade():
    op.execute("REVOKE ALL ON SCHEMA inpulso_core FROM PUBLIC")
    for model in (Profile, Company, Membership, Branch):
        model.__table__.create(op.get_bind())


def downgrade():
    for model in (Branch, Membership, Company, Profile):
        model.__table__.drop(op.get_bind())
