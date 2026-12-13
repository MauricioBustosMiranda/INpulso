from alembic import op

revision = "0004_compras"
down_revision = "0003_catalogo"


def upgrade():
    op.execute("""
      ALTER TABLE inpulso_core.productos_empresa ADD COLUMN marca text NOT NULL DEFAULT '';
      ALTER TABLE inpulso_core.productos_empresa ADD COLUMN imagen_url text;
      ALTER TABLE inpulso_core.productos_empresa ADD COLUMN ean text NOT NULL DEFAULT '';
      INSERT INTO inpulso_core.codigos_barras(id,empresa_id,producto_id,codigo,tipo)
        SELECT gen_random_uuid(),empresa_id,id,codigo,'interno' FROM inpulso_core.productos_empresa;
      INSERT INTO inpulso_core.historial_precios(id,producto_id,precio,fecha)
        SELECT gen_random_uuid(),id,precio,creado FROM inpulso_core.productos_empresa;
      INSERT INTO inpulso_core.historial_costos(id,producto_id,costo,fecha)
        SELECT gen_random_uuid(),id,costo,creado FROM inpulso_core.productos_empresa;
      CREATE TABLE inpulso_core.proveedores (
        id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
        nombre text NOT NULL, rut text NOT NULL DEFAULT '', contacto text NOT NULL DEFAULT '',
        UNIQUE(empresa_id,nombre)
      );
      CREATE TABLE inpulso_core.compras (
        id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
        sucursal_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id),
        proveedor_id uuid NOT NULL REFERENCES inpulso_core.proveedores(id),
        usuario_id uuid NOT NULL, estado text NOT NULL DEFAULT 'pendiente',
        creado timestamptz NOT NULL DEFAULT now(), recibido timestamptz
      );
      CREATE TABLE inpulso_core.detalle_compras (
        compra_id uuid NOT NULL REFERENCES inpulso_core.compras(id),
        producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
        cantidad integer NOT NULL CHECK(cantidad > 0), costo integer NOT NULL CHECK(costo >= 0),
        PRIMARY KEY(compra_id,producto_id)
      );
      CREATE TABLE inpulso_core.transferencias (
        id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
        origen_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id),
        destino_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id),
        producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
        cantidad integer NOT NULL CHECK(cantidad > 0), usuario_id uuid NOT NULL,
        creado timestamptz NOT NULL DEFAULT now(), CHECK(origen_id <> destino_id)
      );
      DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='inpulso_api') THEN
        GRANT SELECT,INSERT,UPDATE ON inpulso_core.proveedores,inpulso_core.compras,
          inpulso_core.detalle_compras,inpulso_core.transferencias TO inpulso_api;
      END IF; END $$;
    """)


def downgrade():
    op.execute("DROP TABLE inpulso_core.transferencias, inpulso_core.detalle_compras, inpulso_core.compras, inpulso_core.proveedores")
    op.execute("ALTER TABLE inpulso_core.productos_empresa DROP COLUMN marca, DROP COLUMN imagen_url, DROP COLUMN ean")
