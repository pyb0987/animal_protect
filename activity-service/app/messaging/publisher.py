import json
import logging
import os

import pika
from pika.spec import BasicProperties

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
EXCHANGE_NAME = "activities_exchange"


def publish_event(event_data: dict, event_type: str, correlation_id: str | None = None):

    try:
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(host=RABBITMQ_HOST)
        )
        channel = connection.channel()

        channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type="fanout")

        message_body = json.dumps(event_data, default=str)

        properties = BasicProperties(correlation_id=correlation_id)

        channel.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=event_type,  # fanout 타입에서는 무시되지만, 명시적으로 타입을 전달
            body=message_body,
            properties=properties,
        )
        logger.info(f" [x] Sent event '{event_type}': {message_body}")
        connection.close()
    except pika.exceptions.AMQPConnectionError as e:
        logger.error(f"Failed to connect to RabbitMQ: {e}")
    except Exception as e:
        logger.error(f"Error publishing event: {e}")
