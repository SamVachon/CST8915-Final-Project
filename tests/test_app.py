import json, threading, urllib.request, urllib.error
import pytest
from common.backend import Local
from api.app import serve, new_order
from worker.main import process

@pytest.fixture
def store(tmp_path,monkeypatch):
    monkeypatch.setenv('LOCAL_DB',str(tmp_path/'test.db'))
    return Local()

@pytest.mark.parametrize('quantity',[0,11,True,1.5,'2'])
def test_invalid(quantity):
    with pytest.raises(ValueError): new_order({'customer':'Demo','product_id':'monitor','quantity':quantity})

def test_workflow(store):
    server=serve(store,0); t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    url=f'http://127.0.0.1:{server.server_port}'
    def req(path,data=None):
        body=json.dumps(data).encode() if data is not None else None
        with urllib.request.urlopen(urllib.request.Request(url+path,data=body,headers={'Content-Type':'application/json'})) as r:
            return r.status,json.load(r)
    try:
        assert req('/healthz')[0]==200
        assert len(req('/api/products')[1])==6
        for product in ['headphones','speaker','monitor']:
            status,order=req('/api/orders',{'customer':'Demo','product_id':product,'quantity':2})
            assert status==201 and order['status']=='Pending'
            assert req('/api/orders/'+order['id']+'/fulfill',{})[0]==202
            assert store.get(order['id'])['status']=='Pending'
            assert store.consume(lambda id: process(store,id))
            assert store.get(order['id'])['status']=='Fulfilled'
            process(store,order['id']) # same message redelivered
        assert all(o['status']=='Fulfilled' for o in req('/api/orders')[1])
        with store.db() as c:
            events=[json.loads(r[0]) for r in c.execute('SELECT doc FROM events')]
        assert len(events)==3
        assert sum(e['category']=='Audio' for e in events)==2
        assert sum(e['category']=='Computing' for e in events)==1
        assert all('customer' not in e for e in events)
    finally:
        server.shutdown();server.server_close();t.join()
