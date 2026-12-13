from alembic import op

revision = "0006_acceso_sucursales"
down_revision = "0005_movimiento_idempotente"


def upgrade():
    op.execute("""
      CREATE TABLE inpulso_core.accesos_sucursal (
        usuario_id uuid NOT NULL, empresa_id uuid NOT NULL, sucursal_id uuid NOT NULL,
        PRIMARY KEY(usuario_id,empresa_id,sucursal_id),
        FOREIGN KEY(usuario_id,empresa_id) REFERENCES inpulso_core.usuarios_empresa(usuario_id,empresa_id),
        FOREIGN KEY(sucursal_id) REFERENCES inpulso_core.sucursales(id)
      );
      DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='inpulso_api') THEN
        GRANT SELECT,INSERT,DELETE ON inpulso_core.accesos_sucursal TO inpulso_api;
      END IF; END $$;
    """)


def downgrade():
    op.execute("DROP TABLE inpulso_core.accesos_sucursal")
