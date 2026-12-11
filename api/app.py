import json, logging, os, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from common.backend import backend, now

PRODUCTS = {p['id']:p for p in [
    {'id':'headphones','name':'Wireless headphones','category':'Audio','price_cents':12999},
    {'id':'monitor','name':'27-inch gaming monitor','category':'Computing','price_cents':24999},
    {'id':'keyboard','name':'Mechanical keyboard','category':'Computing','price_cents':8999},
    {'id':'speaker','name':'Bluetooth speaker','category':'Audio','price_cents':5999},
    {'id':'controller','name':'Wireless controller','category':'Gaming','price_cents':7499},
    {'id':'console','name':'Gaming console','category':'Gaming','price_cents':54999},
]}


def new_order(data):
    if not isinstance(data, dict):
        raise ValueError('Expected JSON object')
    product_id = data.get('product_id')
    quantity = data.get('quantity')
    customer = data.get('customer')
    if not isinstance(product_id,str) or product_id not in PRODUCTS:
        raise ValueError('Select a valid product')
    if type(quantity) is not int or not 1 <= quantity <= 10:
        raise ValueError('Quantity must be an integer from 1 to 10')
    if not isinstance(customer,str) or not 1 <= len(customer.strip()) <= 60:
        raise ValueError('Enter a customer name (1–60 characters)')
    p = PRODUCTS[product_id]
    return {'id':str(uuid.uuid4()), 'customer':customer.strip(), 'product_id':product_id,
            'product':p['name'], 'category':p['category'], 'quantity':quantity,
            'total_cents':p['price_cents']*quantity, 'status':'Pending', 'created_at':now()}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code); self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store')
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == '/healthz': return self.reply(200, {'status':'ok'})
            if path == '/api/products': return self.reply(200, list(PRODUCTS.values()))
            if path == '/api/orders': return self.reply(200, self.server.store.list())
            if path == '/':
                body = Path(__file__).with_name('index.html').read_bytes()
                self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8')
                self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body); return
            self.reply(404, {'error':'Not found'})
        except Exception:
            logging.exception('GET failed'); self.reply(503, {'error':'Service unavailable; retry shortly'})

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            if path == '/api/orders':
                size = int(self.headers.get('Content-Length','0'))
                if not 0 < size <= 8192: raise ValueError('Invalid request size')
                order = new_order(json.loads(self.rfile.read(size)))
                self.server.store.create(order)
                return self.reply(201, order)
            parts = path.strip('/').split('/')
            if len(parts)==4 and parts[:2]==['api','orders'] and parts[3]=='fulfill':
                try: id = str(uuid.UUID(parts[2]))
                except ValueError: return self.reply(404, {'error':'Order not found'})
                order = self.server.store.get(id)
                if not order: return self.reply(404, {'error':'Order not found'})
                if order['status']=='Fulfilled': return self.reply(200, {'message':'Already fulfilled'})
                self.server.store.enqueue(id)
                return self.reply(202, {'message':'Fulfillment queued'})
            self.reply(404, {'error':'Not found'})
        except (ValueError, UnicodeError):
            self.reply(400, {'error':'Invalid order data'})
        except Exception:
            logging.exception('POST failed'); self.reply(503, {'error':'Service unavailable; retry shortly'})


def serve(store=None, port=None):
    server = ThreadingHTTPServer(('0.0.0.0', port if port is not None else int(os.getenv('PORT','8080'))), Handler)
    server.store = store if store is not None else backend()
    return server

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    serve().serve_forever()
