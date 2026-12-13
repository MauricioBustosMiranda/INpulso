from alembic import op

revision = '0009_pos_ventas'
down_revision = '0008_pos_cajas'


def upgrade():
    op.execute('''
    CREATE TABLE inpulso_core.pos_ventas (
      id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
      sucursal_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id),
      caja_id uuid NOT NULL REFERENCES inpulso_core.pos_cajas(id),
      turno_id uuid NOT NULL REFERENCES inpulso_core.pos_turnos(id),
      usuario_id uuid NOT NULL REFERENCES inpulso_core.usuarios(id),
      solicitud_id uuid NOT NULL UNIQUE, folio text NOT NULL UNIQUE,
      subtotal numeric(18,2) NOT NULL, descuento numeric(18,2) NOT NULL, descuento_tipo text NOT NULL,
      descuento_valor numeric(18,2) NOT NULL,
      neto numeric(18,2) NOT NULL, impuesto numeric(18,2) NOT NULL, tasa_iva numeric(5,2) NOT NULL, referencia_tributaria text,
      total numeric(18,2) NOT NULL CHECK(total >= 0), costo numeric(18,2) NOT NULL,
      costo_neto numeric(18,2) NOT NULL, margen_bruto numeric(18,2) NOT NULL,
      estado text NOT NULL, fecha timestamptz NOT NULL DEFAULT now());
    CREATE INDEX ix_pos_ventas_empresa_id ON inpulso_core.pos_ventas(empresa_id);
    CREATE INDEX ix_pos_ventas_turno_id ON inpulso_core.pos_ventas(turno_id);
    CREATE TABLE inpulso_core.pos_detalle_ventas (
      id uuid PRIMARY KEY, venta_id uuid NOT NULL REFERENCES inpulso_core.pos_ventas(id),
      producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id),
      nombre text NOT NULL, codigo text NOT NULL, cantidad integer NOT NULL CHECK(cantidad > 0),
      precio_original numeric(18,2) NOT NULL, costo_unitario numeric(18,2) NOT NULL,
      promocion text NOT NULL, promocion_id uuid, promocion_nombre text, precio_promocional numeric(18,2), descuento_tipo text NOT NULL,
      descuento_valor numeric(18,2) NOT NULL, descuento_general numeric(18,2) NOT NULL,
      descuento numeric(18,2) NOT NULL, total numeric(18,2) NOT NULL,
      neto numeric(18,2) NOT NULL, impuesto numeric(18,2) NOT NULL,
      costo_neto numeric(18,2) NOT NULL, margen_bruto numeric(18,2) NOT NULL);
    CREATE INDEX ix_pos_detalle_ventas_venta_id ON inpulso_core.pos_detalle_ventas(venta_id);
    CREATE TABLE inpulso_core.pos_pagos_venta (
      id uuid PRIMARY KEY, venta_id uuid NOT NULL REFERENCES inpulso_core.pos_ventas(id),
      medio text NOT NULL, monto numeric(18,2) NOT NULL CHECK(monto > 0),
      recibido numeric(18,2) NOT NULL, vuelto numeric(18,2) NOT NULL);
    CREATE INDEX ix_pos_pagos_venta_venta_id ON inpulso_core.pos_pagos_venta(venta_id);
    CREATE TABLE inpulso_core.pos_devoluciones (
      id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
      venta_id uuid NOT NULL REFERENCES inpulso_core.pos_ventas(id), turno_id uuid NOT NULL REFERENCES inpulso_core.pos_turnos(id),
      usuario_id uuid NOT NULL REFERENCES inpulso_core.usuarios(id), solicitud_id uuid NOT NULL UNIQUE,
      motivo text NOT NULL, medio text NOT NULL, total numeric(18,2) NOT NULL CHECK(total >= 0),
      fecha timestamptz NOT NULL DEFAULT now());
    CREATE INDEX ix_pos_devoluciones_empresa_id ON inpulso_core.pos_devoluciones(empresa_id);
    CREATE INDEX ix_pos_devoluciones_venta_id ON inpulso_core.pos_devoluciones(venta_id);
    CREATE INDEX ix_pos_devoluciones_turno_id ON inpulso_core.pos_devoluciones(turno_id);
    CREATE TABLE inpulso_core.pos_detalle_devoluciones (
      id uuid PRIMARY KEY, devolucion_id uuid NOT NULL REFERENCES inpulso_core.pos_devoluciones(id),
      detalle_venta_id uuid NOT NULL REFERENCES inpulso_core.pos_detalle_ventas(id),
      cantidad integer NOT NULL CHECK(cantidad > 0), importe numeric(18,2) NOT NULL CHECK(importe >= 0), apto boolean NOT NULL);
    CREATE INDEX ix_pos_detalle_devoluciones_devolucion_id ON inpulso_core.pos_detalle_devoluciones(devolucion_id);
    CREATE INDEX ix_pos_detalle_devoluciones_detalle_venta_id ON inpulso_core.pos_detalle_devoluciones(detalle_venta_id);
    CREATE TABLE inpulso_core.pos_promociones (
      id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
      producto_id uuid NOT NULL REFERENCES inpulso_core.productos_empresa(id), nombre text NOT NULL,
      tipo text NOT NULL CHECK(tipo IN ('2x1','3x2','precio')), precio numeric(18,2),
      inicio timestamptz, fin timestamptz, activa boolean NOT NULL);
    CREATE INDEX ix_pos_promociones_empresa_id ON inpulso_core.pos_promociones(empresa_id);
    CREATE INDEX ix_pos_promociones_producto_id ON inpulso_core.pos_promociones(producto_id);
    ALTER TABLE inpulso_core.pos_detalle_ventas ADD CONSTRAINT fk_pos_detalle_promocion FOREIGN KEY(promocion_id) REFERENCES inpulso_core.pos_promociones(id);
    DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='inpulso_api') THEN
      GRANT SELECT,INSERT,UPDATE ON inpulso_core.pos_ventas,inpulso_core.pos_detalle_ventas,inpulso_core.pos_pagos_venta,inpulso_core.pos_devoluciones,inpulso_core.pos_detalle_devoluciones,inpulso_core.pos_promociones TO inpulso_api;
    END IF; END $$;
    ''')


def downgrade():
    op.execute('ALTER TABLE inpulso_core.pos_detalle_ventas DROP CONSTRAINT fk_pos_detalle_promocion')
    op.execute('DROP TABLE inpulso_core.pos_promociones')
    op.execute('DROP TABLE inpulso_core.pos_detalle_devoluciones')
    op.execute('DROP TABLE inpulso_core.pos_devoluciones')
    op.execute('DROP TABLE inpulso_core.pos_pagos_venta')
    op.execute('DROP TABLE inpulso_core.pos_detalle_ventas')
    op.execute('DROP TABLE inpulso_core.pos_ventas')
