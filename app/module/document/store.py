from pika import BasicProperties
from pika.adapters.blocking_connection import BlockingChannel
from app.util.log import logger


def store_callback(ch: BlockingChannel, method, prop: BasicProperties, body: bytes):
    log = logger.bind(service="document_store")
    log.info("receiving message")

    content = body.decode()
    print(content)

    ch.basic_ack(1)
