import os, sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal
from pathlib import Path
from fastapi.staticfiles import StaticFiles

DB=os.getenv('INPULSO_DB','inpulso-demo.db')
app=FastAPI(title='INpulso MVP — demo local')
app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_methods=['*'],allow_headers=['*'])
@contextmanager
def db():
    c=sqlite3.connect(DB, timeout=10); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.close()

def now(): return datetime.now(ZoneInfo('America/Santiago')).isoformat()
def init():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, barcode TEXT UNIQUE NOT NULL, name TEXT NOT NULL, cost INTEGER NOT NULL, price INTEGER NOT NULL, stock INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products(id), delta INTEGER NOT NULL, reason TEXT NOT NULL, date TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY, request_id TEXT UNIQUE NOT NULL, date TEXT NOT NULL, payment TEXT NOT NULL, total INTEGER NOT NULL, cost INTEGER NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS lines(sale_id INTEGER REFERENCES sales(id), product_id INTEGER REFERENCES products(id), qty INTEGER NOT NULL, price INTEGER NOT NULL, cost INTEGER NOT NULL);''')
init()
class Product(BaseModel):
    barcode:str=Field(min_length=1,max_length=64)
    name:str=Field(min_length=1,max_length=200)
    cost:int=Field(ge=0)
    price:int=Field(gt=0)
class Movement(BaseModel):
    product_id:int
    delta:int
    reason:Literal['recepcion','ajuste','merma']
class Line(BaseModel):
    product_id:int
    qty:int=Field(gt=0)
class Sale(BaseModel):
    request_id:str=Field(min_length=8,max_length=100)
    payment:Literal['efectivo','debito','credito','transferencia']
    lines:list[Line]=Field(min_length=1,max_length=200)
@app.get('/health')
def health(): return {'status':'ok','mode':'local_demo'}
@app.get('/products')
def products():
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM products ORDER BY name')]
@app.post('/products',status_code=201)
def create(p:Product):
    with db() as c:
        try: id=c.execute('INSERT INTO products(barcode,name,cost,price) VALUES(?,?,?,?)',(p.barcode,p.name,p.cost,p.price)).lastrowid
        except sqlite3.IntegrityError: raise HTTPException(409,'Código ya registrado')
        return {'id':id}
@app.put('/products/{id}')
def update(id:int,p:Product):
    with db() as c:
        try: r=c.execute('UPDATE products SET barcode=?,name=?,cost=?,price=? WHERE id=?',(p.barcode,p.name,p.cost,p.price,id))
        except sqlite3.IntegrityError: raise HTTPException(409,'Código ya registrado')
        if not r.rowcount: raise HTTPException(404,'Producto inexistente')
        return {'id':id}
@app.post('/movements')
def movement(m:Movement):
    if m.delta==0 or (m.reason=='recepcion' and m.delta<0) or (m.reason=='merma' and m.delta>0): raise HTTPException(422,'Movimiento inválido')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        r=c.execute('UPDATE products SET stock=stock+? WHERE id=? AND stock+?>=0',(m.delta,m.product_id,m.delta))
        if not r.rowcount: raise HTTPException(409,'Producto inexistente o stock insuficiente')
        c.execute('INSERT INTO movements(product_id,delta,reason,date) VALUES(?,?,?,?)',(m.product_id,m.delta,m.reason,now()))
        return {'ok':True}
@app.post('/sales')
def sale(s:Sale):
    import json
    qty={}
    for l in s.lines: qty[l.product_id]=qty.get(l.product_id,0)+l.qty
    payload=json.dumps([s.payment,sorted(qty.items())])
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        existing=c.execute('SELECT * FROM sales WHERE request_id=?',(s.request_id,)).fetchone()
        if existing:
            if existing['payload']!=payload: raise HTTPException(409,'Identificador reutilizado con datos diferentes')
            return {'id':existing['id'],'total':existing['total'],'duplicate':True}
        rows=[]
        for id,n in qty.items():
            p=c.execute('SELECT * FROM products WHERE id=?',(id,)).fetchone()
            if not p or p['stock']<n: raise HTTPException(409,'Stock insuficiente o producto inexistente')
            rows.append((p,n))
        total=sum(p['price']*n for p,n in rows); cost=sum(p['cost']*n for p,n in rows); date=now()
        id=c.execute('INSERT INTO sales(request_id,date,payment,total,cost,payload) VALUES(?,?,?,?,?,?)',(s.request_id,date,s.payment,total,cost,payload)).lastrowid
        for p,n in rows:
            c.execute('INSERT INTO lines VALUES(?,?,?,?,?)',(id,p['id'],n,p['price'],p['cost']))
            c.execute('UPDATE products SET stock=stock-? WHERE id=?',(n,p['id']))
            c.execute('INSERT INTO movements(product_id,delta,reason,date) VALUES(?,?,?,?)',(p['id'],-n,'venta',date))
        return {'id':id,'total':total,'duplicate':False}
@app.get('/dashboard')
def dashboard():
    with db() as c:
        r=dict(c.execute('SELECT COUNT(*) tickets, COALESCE(SUM(total),0) sales, COALESCE(SUM(cost),0) cost FROM sales').fetchone())
        r['ticket_average']=round(r['sales']/r['tickets']) if r['tickets'] else None
        r['gross_difference']=r['sales']-r['cost']; r['inventory_value']=c.execute('SELECT COALESCE(SUM(stock*cost),0) FROM products').fetchone()[0]
        return r
@app.get('/recommendations')
def recommendations():
    result=[]
    with db() as c:
        for p in c.execute('SELECT * FROM products'):
            if p['stock']==0: result.append({'product':p['name'],'message':'Sin stock: revisar necesidad de reposición'})
            elif p['stock']<=3: result.append({'product':p['name'],'message':'Stock bajo (umbral demo: 3 unidades)'})
            if p['price']<=p['cost']: result.append({'product':p['name'],'message':'Precio no supera el costo registrado'})
    return result

web_build = Path(os.environ.get('INPULSO_DEMO_WEB', Path(__file__).resolve().parents[1] / 'frontend' / 'dist'))
if web_build.is_dir():
    app.mount('/', StaticFiles(directory=web_build, html=True), name='web')
