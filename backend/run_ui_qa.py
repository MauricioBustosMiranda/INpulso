"""Ejecuta recorridos UI solo contra PostgreSQL y FastAPI desechables locales."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

import httpx
import psycopg


def main():
    project = Path(__file__).resolve().parents[1]
    pg = Path(os.environ['INPULSO_QA_PG_BIN'])
    root = Path(tempfile.mkdtemp(prefix='inpulso-ui-qa-'))
    data = root/'db'
    env = os.environ.copy()
    env['DATABASE_URL'] = 'postgresql+psycopg://fase1_qa@127.0.0.1:55473/fase1_qa'
    env['INPULSO_UI_TEST'] = '1'
    if os.environ.get('INPULSO_QA_WEB_BUILD'):
        env['INPULSO_WEB_BUILD']=os.environ['INPULSO_QA_WEB_BUILD']
    server = None
    started = False
    try:
        subprocess.run([str(pg/'initdb.exe'),'-D',str(data),'-U','fase1_qa','-A','trust'],check=True,stdout=subprocess.DEVNULL)
        subprocess.run([str(pg/'pg_ctl.exe'),'-D',str(data),'-o','-h 127.0.0.1 -p 55473','-l',str(root/'postgres.log'),'start','-w'],check=True,stdout=subprocess.DEVNULL)
        started = True
        with psycopg.connect('postgresql://fase1_qa@127.0.0.1:55473/postgres',autocommit=True) as db:
            db.execute('CREATE DATABASE fase1_qa')
        subprocess.run([os.sys.executable,'-m','alembic','upgrade','head'],cwd=project/'backend',env=env,check=True)
        server = subprocess.Popen([os.sys.executable,'-m','uvicorn','qa_ui_server:app','--host','127.0.0.1','--port','8003'],
            cwd=project/'backend',env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(30):
            if server.poll() is not None:
                raise RuntimeError('No arrancó el servidor aislado de QA')
            try:
                if httpx.get('http://127.0.0.1:8003/api/v1/health',trust_env=False,timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('El servidor aislado de QA no respondió')
        frontend = project/'frontend'
        subprocess.run([os.sys.executable,'tests/create-xlsx.py'],cwd=frontend,check=True)
        tests = os.environ.get('INPULSO_QA_TESTS', 'stock-ui.cjs,stock-import-ui.cjs,stock-retry-ui.cjs,stock-states-ui.cjs,pos-cart-ui.cjs,pos-cash-ui.cjs,pos-sale-ui.cjs,pos-sale-retry-ui.cjs,pos-cash-retry-ui.cjs').split(',')
        for test in tests:
            subprocess.run(['node','tests/'+test],cwd=frontend,env=env,check=True)
        if 'pos-cash-ui.cjs' in tests:
            with psycopg.connect('postgresql://fase1_qa@127.0.0.1:55473/fase1_qa') as db:
                count = db.execute("SELECT count(*) FROM inpulso_core.pos_turnos WHERE estado='cerrado' AND fondo_inicial=20000 AND efectivo_esperado=20500 AND efectivo_contado=20400 AND diferencia=-100").fetchone()[0]
                assert count == 5, f'Se esperaban cinco cierres persistidos; encontrados: {count}'
                print('PostgreSQL: cinco arqueos y diferencias persistidos correctamente', flush=True)
        if 'pos-sale-ui.cjs' in tests:
            with psycopg.connect('postgresql://fase1_qa@127.0.0.1:55473/fase1_qa') as db:
                sale=db.execute("SELECT count(*) FROM inpulso_core.pos_ventas WHERE total=620 AND estado='devuelta_parcial'").fetchone()[0]
                assert sale == 1, f'Se esperaba una venta persistida; encontradas: {sale}'
                refund=db.execute("SELECT count(*) FROM inpulso_core.pos_devoluciones WHERE total=110").fetchone()[0]
                assert refund == 1, f'Se esperaba una devolución persistida; encontradas: {refund}'
                cancelled=db.execute("SELECT count(*) FROM inpulso_core.pos_ventas WHERE total=400 AND estado='anulada'").fetchone()[0]
                assert cancelled == 1, f'Se esperaba una anulación persistida; encontradas: {cancelled}'
                print('PostgreSQL: venta, pagos y devolución persistidos correctamente', flush=True)
        if 'pos-sale-retry-ui.cjs' in tests:
            with psycopg.connect('postgresql://fase1_qa@127.0.0.1:55473/fase1_qa') as db:
                count=db.execute("SELECT count(*) FROM inpulso_core.pos_ventas WHERE total=220 AND estado='confirmada'").fetchone()[0]
                assert count==1, f'Se esperaba una venta recuperada sin duplicados; encontradas: {count}'
                print('PostgreSQL: reintento de venta sin duplicados',flush=True)
        if 'pos-cash-retry-ui.cjs' in tests:
            with psycopg.connect('postgresql://fase1_qa@127.0.0.1:55473/fase1_qa') as db:
                count=db.execute("SELECT count(*) FROM inpulso_core.pos_movimientos_caja WHERE motivo='QA IDP' AND monto=1000").fetchone()[0]
                assert count==1, f'Se esperaba un movimiento recuperado sin duplicados; encontrados: {count}'
                print('PostgreSQL: reintento de caja sin duplicados',flush=True)
    finally:
        if server:
            server.terminate()
            server.wait(timeout=15)
        if started:
            subprocess.run([str(pg/'pg_ctl.exe'),'-D',str(data),'stop','-m','fast','-w'],stdout=subprocess.DEVNULL,check=True)
        shutil.rmtree(root,ignore_errors=True)


if __name__ == '__main__':
    main()
