import asyncio
import aio_pika
from app.constant.queue import exchange, queue
from app.module.document import store_callback
from app.util import log
from app.core import config
from dotenv import load_dotenv


async def main():
    load_dotenv()

    connection = await aio_pika.connect_robust(
        f"amqp://guest:guest@{config.mq.host}:{config.mq.port}/"
    )

    async with connection:
        channel = await connection.channel()

        await channel.declare_exchange(exchange.documentTopic, "topic", durable=True)
        q = await channel.declare_queue(
            queue.documentStore,
            durable=True,
            arguments={
                "x-queue-type": "quorum",
            },
        )

        await q.bind(exchange.documentTopic, "document.*")
        await q.consume(store_callback)

        log.logger.info("consumer starting")
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.logger.info("consumer stopped")
