"""Prueba aislada: dos instancias oficiales de Supabase Auth y PostgreSQL temporal.

Requiere INPULSO_AUTH_EXE, INPULSO_AUTH_SOURCE y INPULSO_PG_BIN. Las claves
se generan en memoria; la base se crea en un directorio temporal nuevo.
"""
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time

import httpx
import psycopg


def main():
    pg = Path(os.environ['INPULSO_PG_BIN'])
    auth = os.environ['INPULSO_AUTH_EXE']
    source = Path(os.environ['INPULSO_AUTH_SOURCE'])
    config = json.loads((Path(os.environ['LOCALAPPDATA']) / 'INpulso' / 'core.json').read_text(encoding='utf-8-sig'))
    root = Path(tempfile.mkdtemp(prefix='inpulso-auth-test-'))
    data = root / 'pg'
    pw = root / 'pw'
    password = secrets.token_hex(20)
    pw.write_text(password, encoding='ascii')
    processes = []
    started = False
    try:
        subprocess.run([str(pg/'initdb.exe'), '-D', str(data), '-U', 'qa', '--pwfile', str(pw), '-A', 'scram-sha-256'], check=True, stdout=subprocess.DEVNULL)
        pw.unlink()
        subprocess.run([str(pg/'pg_ctl.exe'), '-D', str(data), '-o', '-h 127.0.0.1 -p 55474', '-l', str(root/'postgres.log'), 'start', '-w'], check=True, stdout=subprocess.DEVNULL)
        started = True
        connection = f'postgresql://qa:{password}@127.0.0.1:55474/postgres'
        with psycopg.connect(connection, autocommit=True) as db:
            db.execute('CREATE ROLE postgres SUPERUSER')
            for name in ('auth_a', 'auth_b'):
                db.execute('CREATE DATABASE ' + name)
                db.execute('ALTER DATABASE ' + name + ' SET search_path TO auth, public')
        for name in ('auth_a', 'auth_b'):
            with psycopg.connect(connection.rsplit('/', 1)[0]+'/'+name, autocommit=True) as db:
                db.execute('CREATE SCHEMA auth')
        for index, name in enumerate(('auth_a', 'auth_b')):
            port = 9998 + index
            env = os.environ.copy()
            env.update({'GOTRUE_JWT_SECRET': secrets.token_hex(32), 'GOTRUE_JWT_EXP': '12' if index == 0 else '120',
                        'GOTRUE_JWT_AUD':'authenticated', 'GOTRUE_JWT_DEFAULT_GROUP_NAME':'authenticated',
                        'GOTRUE_JWT_ADMIN_ROLES':'supabase_admin,service_role', 'GOTRUE_DB_DRIVER':'postgres',
                        'DB_NAMESPACE':'auth', 'DATABASE_URL':connection.rsplit('/',1)[0]+'/'+name,
                        'API_EXTERNAL_URL':f'http://127.0.0.1:{port}', 'GOTRUE_SITE_URL':f'http://127.0.0.1:{port}',
                        'GOTRUE_API_HOST':'127.0.0.1', 'PORT':str(port), 'GOTRUE_MAILER_AUTOCONFIRM':'true',
                        'GOTRUE_EXTERNAL_EMAIL_ENABLED':'true', 'GOTRUE_DB_MIGRATIONS_PATH':str(source/'migrations')})
            subprocess.run([auth, 'migrate'], cwd=source, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            log = (root / (name+'.log')).open('w')
            processes.append((subprocess.Popen([auth, 'serve'], cwd=source, env=env, stdout=log, stderr=log), log))
        for index, (process, _) in enumerate(processes):
            for _ in range(90):
                if process.poll() is not None:
                    raise RuntimeError(f'Auth {index} no iniciÃƒÂ³; log temporal: {root}')
                try:
                    if httpx.get(f'http://127.0.0.1:{9998+index}/health', timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError(f'Auth {index} no respondiÃƒÂ³; log temporal: {root}')
        env = os.environ.copy()
        env.update({'INPULSO_AUTH_A':'http://127.0.0.1:9998', 'INPULSO_AUTH_B':'http://127.0.0.1:9999',
                    'INPULSO_TARGET_URL':config['url'], 'INPULSO_TARGET_KEY':config['publicKey']})
        subprocess.run([os.sys.executable, '-m', 'pytest', '-q', 'test_local_auth_integration.py'], cwd=Path(__file__).parent, env=env, check=True)
    finally:
        if pw.exists():
            pw.unlink()
        for process, log in processes:
            process.terminate()
            process.wait(timeout=15)
            log.close()
        if started:
            subprocess.run([str(pg/'pg_ctl.exe'), '-D', str(data), 'stop', '-m', 'fast', '-w'], stdout=subprocess.DEVNULL, check=True)
        shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    main()
