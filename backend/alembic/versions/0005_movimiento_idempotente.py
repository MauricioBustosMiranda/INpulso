from alembic import op

revision = "0005_movimiento_idempotente"
down_revision = "0004_compras"


def upgrade():
    op.execute("ALTER TABLE inpulso_core.movimientos_stock ADD COLUMN solicitud_id uuid")
    op.execute("CREATE UNIQUE INDEX movimientos_solicitud_unica ON inpulso_core.movimientos_stock(solicitud_id) WHERE solicitud_id IS NOT NULL")


def downgrade():
    op.execute("DROP INDEX inpulso_core.movimientos_solicitud_unica")
    op.execute("ALTER TABLE inpulso_core.movimientos_stock DROP COLUMN solicitud_id")
