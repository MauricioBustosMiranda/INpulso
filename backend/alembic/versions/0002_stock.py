from alembic import op

revision = "0002_stock"
down_revision = "0001_core"


def upgrade():
    op.execute("""
      CREATE TABLE inpulso_core.productos_empresa (
        id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
        codigo varchar NOT NULL, nombre varchar NOT NULL, categoria varchar NOT NULL,
        costo integer NOT NULL, precio integer NOT NULL, activo boolean NOT NULL,
        creado timestamptz NOT NULL DEFAULT now(), UNIQUE(empresa_id,codigo),
        CHECK(costo >= 0 AND precio > 0)
      );
      CREATE INDEX ix_inpulso_core_productos_empresa_empresa_id ON inpulso_core.productos_empresa(empresa_id);
      CREATE TABLE inpulso_core.inventario (
        producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
        sucursal_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id),
        cantidad integer NOT NULL CHECK(cantidad >= 0), minimo integer NOT NULL,
        PRIMARY KEY(producto_id,sucursal_id)
      );
      CREATE TABLE inpulso_core.movimientos_stock (
        id uuid PRIMARY KEY, producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
        sucursal_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id), usuario_id uuid NOT NULL,
        cantidad integer NOT NULL, motivo varchar NOT NULL, creado timestamptz NOT NULL DEFAULT now()
      );
      CREATE INDEX ix_inpulso_core_movimientos_stock_producto_id ON inpulso_core.movimientos_stock(producto_id);
    """)
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'inpulso_api') THEN
        GRANT SELECT, INSERT, UPDATE ON inpulso_core.productos_empresa, inpulso_core.inventario, inpulso_core.movimientos_stock TO inpulso_api;
        END IF; END $$""")


def downgrade():
    op.execute("DROP TABLE inpulso_core.movimientos_stock, inpulso_core.inventario, inpulso_core.productos_empresa")
