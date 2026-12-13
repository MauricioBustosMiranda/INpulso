from alembic import op

revision = "0007_operaciones"
down_revision = "0006_acceso_sucursales"


def upgrade():
    op.execute("""
      CREATE TABLE inpulso_core.operaciones_idempotentes (
        solicitud_id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
        usuario_id uuid NOT NULL, tipo text NOT NULL, resumen text NOT NULL,
        respuesta json NOT NULL, creado timestamptz NOT NULL DEFAULT now()
      );
      ALTER TABLE inpulso_core.catalogo_maestro ADD COLUMN actualizado timestamptz NOT NULL DEFAULT now();
      DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='inpulso_api') THEN
        GRANT SELECT,INSERT,UPDATE ON inpulso_core.operaciones_idempotentes TO inpulso_api;
      END IF; END $$;
    """)


def downgrade():
    op.execute("DROP TABLE inpulso_core.operaciones_idempotentes")
    op.execute("ALTER TABLE inpulso_core.catalogo_maestro DROP COLUMN actualizado")
