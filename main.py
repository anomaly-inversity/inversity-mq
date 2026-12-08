import pika
import threading
from app.constant.queue import exchange, queue
from app.module.document.store import store_callback
from app.util import log


def main():
    connection = pika.Connection(pika.ConnectionParameters(host="localhost"))
    channel = connection.channel()

    channel.exchange_declare(exchange.documentTopic, "topic", durable=True)
    channel.queue_declare(
        queue.documentStore,
        durable=True,
        arguments={
            "x-queue-type": "quorum",
        },
    )

    channel.queue_bind(queue.documentStore, exchange.documentTopic, "document.*")
    channel.basic_consume(queue.documentStore, on_message_callback=store_callback)

    log.logger.info("consumer starting")

    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        log.logger.info("Stopping consumer...")
        connection.close()


if __name__ == "__main__":
    main()
