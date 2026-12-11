"""Azure adapters and a SQLite implementation for local development."""
import json, os, sqlite3, time
from contextlib import contextmanager
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


class Local:
    def __init__(self):
        self.path = os.getenv('LOCAL_DB', 'bestbuy.db')
        with self.db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, doc TEXT);
              CREATE TABLE IF NOT EXISTS queue (seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT);
              CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, doc TEXT);''')

    @contextmanager
    def db(self):
        c = sqlite3.connect(self.path, timeout=15)
        try:
            with c:
                yield c
        finally:
            c.close()

    def create(self, doc):
        with self.db() as c:
            c.execute('INSERT INTO orders VALUES (?,?)', (doc['id'], json.dumps(doc)))

    def get(self, id):
        with self.db() as c:
            r = c.execute('SELECT doc FROM orders WHERE id=?', (id,)).fetchone()
        return json.loads(r[0]) if r else None

    def list(self):
        with self.db() as c:
            return sorted([json.loads(r[0]) for r in c.execute('SELECT doc FROM orders')], key=lambda x:x['created_at'], reverse=True)[:100]

    def fulfill(self, id):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            r = c.execute('SELECT doc FROM orders WHERE id=?', (id,)).fetchone()
            if not r:
                return None
            doc = json.loads(r[0])
            if doc['status'] != 'Fulfilled':
                doc.update(status='Fulfilled', fulfilled_at=now())
                c.execute('UPDATE orders SET doc=? WHERE id=?', (json.dumps(doc), id))
            return doc

    def enqueue(self, id):
        with self.db() as c:
            c.execute('INSERT INTO queue(id) VALUES (?)', (id,))

    def consume(self, handler):
        # Single local worker only. Remove the message after successful processing.
        with self.db() as c:
            row = c.execute('SELECT seq,id FROM queue ORDER BY seq LIMIT 1').fetchone()
        if not row:
            time.sleep(.25)
            return False
        handler(row[1])
        with self.db() as c:
            c.execute('DELETE FROM queue WHERE seq=?', (row[0],))
        return True

    def publish(self, event):
        with self.db() as c:
            c.execute('INSERT OR IGNORE INTO events VALUES (?,?)', (event['order_id'], json.dumps(event)))


class Azure:
    def __init__(self):
        from azure.cosmos import CosmosClient
        from azure.servicebus import ServiceBusClient
        self.cosmos = CosmosClient(os.environ['COSMOS_ENDPOINT'], credential=os.environ['COSMOS_KEY'])
        self.orders = self.cosmos.get_database_client(os.getenv('COSMOS_DATABASE','bestbuy')).get_container_client(os.getenv('COSMOS_CONTAINER','orders'))
        self.bus = ServiceBusClient.from_connection_string(os.environ['SERVICEBUS_CONNECTION_STRING'])
        self.queue = os.getenv('SERVICEBUS_QUEUE','fulfillment')
        self.events = None

    def create(self, doc):
        self.orders.create_item(body=doc)

    def get(self, id):
        from azure.cosmos.exceptions import CosmosResourceNotFoundError
        try:
            return self.orders.read_item(item=id, partition_key=id)
        except CosmosResourceNotFoundError:
            return None

    def list(self):
        return list(self.orders.query_items(query='SELECT TOP 100 * FROM c ORDER BY c.created_at DESC', enable_cross_partition_query=True))

    def fulfill(self, id):
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import CosmosHttpResponseError
        for _ in range(5):
            doc = self.get(id)
            if not doc or doc['status'] == 'Fulfilled':
                return doc
            try:
                return self.orders.patch_item(item=id, partition_key=id,
                    patch_operations=[{'op':'set','path':'/status','value':'Fulfilled'}, {'op':'set','path':'/fulfilled_at','value':now()}],
                    etag=doc['_etag'], match_condition=MatchConditions.IfNotModified)
            except CosmosHttpResponseError as exc:
                if exc.status_code != 412:
                    raise
        raise RuntimeError('Order update concurrency conflict')

    def enqueue(self, id):
        from azure.servicebus import ServiceBusMessage
        with self.bus.get_queue_sender(queue_name=self.queue) as sender:
            sender.send_messages(ServiceBusMessage(json.dumps({'order_id':id}), message_id=id, content_type='application/json'))

    def consume(self, handler):
        with self.bus.get_queue_receiver(queue_name=self.queue, max_wait_time=5) as receiver:
            messages = receiver.receive_messages(max_message_count=1, max_wait_time=5)
            for message in messages:
                try:
                    handler(json.loads(str(message))['order_id'])
                    receiver.complete_message(message)
                except Exception:
                    receiver.abandon_message(message)
                    raise
            return bool(messages)

    def publish(self, event):
        from azure.storage.blob import BlobServiceClient
        from azure.core.exceptions import ResourceExistsError
        if self.events is None:
            client = BlobServiceClient.from_connection_string(os.environ['STORAGE_CONNECTION_STRING'])
            self.events = client.get_container_client(os.getenv('EVENTS_CONTAINER', 'events'))
        # One immutable JSON blob per order; retries do not create duplicate blobs.
        try:
            self.events.upload_blob(name=f"{event['order_id']}.json",
                                    data=json.dumps(event) + '\n', overwrite=False)
        except ResourceExistsError:
            pass


def backend():
    return Local() if os.getenv('APP_MODE','local') == 'local' else Azure()
