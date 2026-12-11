"""Creates fresh demo orders; employee fulfillment is optional for repeatable testing."""
import argparse, json, urllib.request, uuid
p=argparse.ArgumentParser();p.add_argument('--url',default='http://localhost:8080');p.add_argument('--fulfill',action='store_true');a=p.parse_args()
run='Demo-'+uuid.uuid4().hex[:6]
for product in ['headphones','speaker','monitor']:
    def post(path, data):
        req=urllib.request.Request(a.url+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req) as r: return json.load(r)
    o=post('/api/orders',{'customer':run,'product_id':product,'quantity':1})
    print(o['id'],o['category'],o['status'])
    if a.fulfill: print(post('/api/orders/'+o['id']+'/fulfill',{}))
print('Expected after fulfillment: Audio 2, Computing 1; use only this clean demo batch when comparing analytics.')
