from alembic import op

revision = '0008_pos_cajas'
down_revision = '0007_operaciones'


def upgrade():
    op.execute('''
    CREATE TABLE inpulso_core.pos_cajas (
      id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
      sucursal_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id), nombre text NOT NULL,
      asignado_id uuid REFERENCES inpulso_core.usuarios(id), activa boolean NOT NULL,
      UNIQUE(empresa_id,sucursal_id,nombre));
    CREATE INDEX ix_pos_cajas_empresa_id ON inpulso_core.pos_cajas(empresa_id);
    CREATE TABLE inpulso_core.pos_turnos (
      id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES inpulso_core.empresas(id),
      sucursal_id uuid NOT NULL REFERENCES inpulso_core.sucursales(id),
      caja_id uuid NOT NULL REFERENCES inpulso_core.pos_cajas(id),
      usuario_id uuid NOT NULL REFERENCES inpulso_core.usuarios(id),
      fondo_inicial integer NOT NULL CHECK(fondo_inicial >= 0), estado text NOT NULL,
      abierto timestamptz NOT NULL DEFAULT now(), cerrado timestamptz,
      efectivo_contado integer, efectivo_esperado integer, diferencia integer);
    CREATE INDEX ix_pos_turnos_empresa_id ON inpulso_core.pos_turnos(empresa_id);
    CREATE UNIQUE INDEX uq_pos_turno_caja_abierto ON inpulso_core.pos_turnos(caja_id) WHERE estado='abierto';
    CREATE TABLE inpulso_core.pos_movimientos_caja (
      id uuid PRIMARY KEY, turno_id uuid NOT NULL REFERENCES inpulso_core.pos_turnos(id),
      usuario_id uuid NOT NULL REFERENCES inpulso_core.usuarios(id),
      tipo text NOT NULL CHECK(tipo IN ('ingreso','retiro')), monto integer NOT NULL CHECK(monto>0),
      motivo text NOT NULL, creado timestamptz NOT NULL DEFAULT now());
    CREATE INDEX ix_pos_movimientos_caja_turno_id ON inpulso_core.pos_movimientos_caja(turno_id);
    DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='inpulso_api') THEN
      GRANT SELECT,INSERT,UPDATE ON inpulso_core.pos_cajas,inpulso_core.pos_turnos,inpulso_core.pos_movimientos_caja TO inpulso_api;
    END IF; END $$;
    ''')


def downgrade():
    op.execute('DROP TABLE inpulso_core.pos_movimientos_caja')
    op.execute('DROP TABLE inpulso_core.pos_turnos')
    op.execute('DROP TABLE inpulso_core.pos_cajas')
