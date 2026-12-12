import os,tempfile
folder=tempfile.TemporaryDirectory(); os.environ['INPULSO_DB']=folder.name+'/test.db'
from main import app
from fastapi.testclient import TestClient
client=TestClient(app)
def test_flow():
    p={'barcode':'000123','name':'Demo','price':1500,'cost':900}
    r=client.post('/products',json=p); assert r.status_code==201
    id=r.json()['id']; assert client.post('/products',json=p).status_code==409
    assert client.post('/movements',json={'product_id':id,'delta':5,'reason':'recepcion'}).status_code==200
    s={'request_id':'demo-sale-001','payment':'efectivo','lines':[{'product_id':id,'qty':2}]}
    assert client.post('/sales',json=s).json()['total']==3000
    assert client.post('/sales',json=s).json()['duplicate'] is True
    assert client.get('/products').json()[0]['stock']==3
    s['request_id']='demo-sale-002'; s['lines'][0]['qty']=4
    assert client.post('/sales',json=s).status_code==409
    assert client.get('/dashboard').json()['gross_difference']==1200
    assert client.get('/recommendations').json()
    p['price']=2000; assert client.put(f'/products/{id}',json=p).status_code==200
    assert client.get('/dashboard').json()['sales']==3000
