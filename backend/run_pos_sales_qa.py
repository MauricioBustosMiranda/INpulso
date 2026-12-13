"""Ejecuta las pruebas de concurrencia POS en PostgreSQL desechable."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import psycopg


def main():
    pg=Path(os.environ['INPULSO_QA_PG_BIN'])
    root=Path(tempfile.mkdtemp(prefix='inpulso-pos-qa-'))
    data=root/'db'
    env=os.environ.copy()
    env['DATABASE_URL']='postgresql+psycopg://fase1_qa@127.0.0.1:55473/fase1_qa'
    started=False
    try:
        subprocess.run([str(pg/'initdb.exe'),'-D',str(data),'-U','fase1_qa','-A','trust'],stdout=subprocess.DEVNULL,check=True)
        subprocess.run([str(pg/'pg_ctl.exe'),'-D',str(data),'-o','-h 127.0.0.1 -p 55473','-l',str(root/'pg.log'),'start','-w'],stdout=subprocess.DEVNULL,check=True)
        started=True
        with psycopg.connect('postgresql://fase1_qa@127.0.0.1:55473/postgres',autocommit=True) as db:
            db.execute('CREATE DATABASE fase1_qa')
        subprocess.run([os.sys.executable,'-m','alembic','upgrade','head'],cwd=Path(__file__).parent,env=env,check=True)
        subprocess.run([os.sys.executable,'-m','pytest','-q','test_pos_sales.py','test_postgres_stock.py','--tb=short'],cwd=Path(__file__).parent,env=env,check=True)
    finally:
        if started:
            subprocess.run([str(pg/'pg_ctl.exe'),'-D',str(data),'stop','-m','fast','-w'],stdout=subprocess.DEVNULL,check=True)
        shutil.rmtree(root,ignore_errors=True)


if __name__=='__main__': main()
