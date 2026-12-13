"""Add shared product information and immutable commercial history."""
from alembic import op

revision = "0003_catalogo"
down_revision = "0002_stock"


def upgrade():
    op.execute("""
    CREATE TABLE inpulso_core.categorias (
      id uuid PRIMARY KEY, empresa_id uuid REFERENCES inpulso_core.empresas(id),
      nombre text NOT NULL, parent_id uuid REFERENCES inpulso_core.categorias(id)
    );
    CREATE UNIQUE INDEX categorias_empresa_nombre ON inpulso_core.categorias
      (empresa_id, lower(nombre), COALESCE(parent_id, '00000000-0000-0000-0000-000000000000'::uuid));
    CREATE TABLE inpulso_core.catalogo_maestro (
      id uuid PRIMARY KEY, nombre text NOT NULL, marca text NOT NULL DEFAULT '',
      presentacion text NOT NULL DEFAULT '', categoria text NOT NULL DEFAULT '',
      imagen_url text, origen text NOT NULL, estado_validacion text NOT NULL DEFAULT 'pendiente',
      creado timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE inpulso_core.codigos_barras (
      id uuid PRIMARY KEY, empresa_id uuid REFERENCES inpulso_core.empresas(id),
      producto_id uuid REFERENCES inpulso_core.productos_empresa(id),
      catalogo_id uuid REFERENCES inpulso_core.catalogo_maestro(id),
      codigo text NOT NULL, tipo text NOT NULL,
      CHECK ((empresa_id IS NOT NULL AND producto_id IS NOT NULL AND catalogo_id IS NULL)
          OR (empresa_id IS NULL AND producto_id IS NULL AND catalogo_id IS NOT NULL))
    );
    CREATE UNIQUE INDEX codigos_privados_unicos ON inpulso_core.codigos_barras(empresa_id,codigo) WHERE empresa_id IS NOT NULL;
    CREATE UNIQUE INDEX codigos_maestro_unicos ON inpulso_core.codigos_barras(codigo) WHERE empresa_id IS NULL;
    CREATE TABLE inpulso_core.historial_precios (
      id uuid PRIMARY KEY, producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
      precio integer NOT NULL CHECK(precio > 0), usuario_id uuid, fecha timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE inpulso_core.historial_costos (
      id uuid PRIMARY KEY, producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
      costo integer NOT NULL CHECK(costo >= 0), usuario_id uuid, fecha timestamptz NOT NULL DEFAULT now()
    );
    DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='inpulso_api') THEN
      GRANT SELECT,INSERT,UPDATE ON inpulso_core.categorias,inpulso_core.catalogo_maestro,
        inpulso_core.codigos_barras,inpulso_core.historial_precios,inpulso_core.historial_costos TO inpulso_api;
    END IF; END $$;
    """)


def downgrade():
    op.execute("""DROP TABLE inpulso_core.historial_costos, inpulso_core.historial_precios,
        inpulso_core.codigos_barras, inpulso_core.catalogo_maestro, inpulso_core.categorias""")
