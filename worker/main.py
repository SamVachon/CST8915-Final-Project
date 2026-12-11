import logging, time
from common.backend import backend


def process(store, order_id):
    order = store.fulfill(order_id)
    if not order:
        logging.warning('Unknown order %s', order_id)
        return
    # Stable event identity and event time across message retries. ASA counts distinct IDs.
    store.publish({'order_id':order['id'], 'event_type':'fulfilled', 'category':order['category'],
                   'fulfilled_at':order['fulfilled_at']})
    logging.info('Fulfilled %s', order_id)


def main():
    logging.basicConfig(level=logging.INFO)
    store = backend()
    while True:
        try:
            store.consume(lambda order_id: process(store, order_id))
        except Exception:
            logging.exception('Processing failed; retrying')
            time.sleep(3)

if __name__=='__main__': main()
