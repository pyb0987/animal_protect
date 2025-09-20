import json
import logging
import os
import time

import pika

from app.db.database import SessionLocal
from app.models.activity_log import ActivityLog
from app.shared.correlation_id import correlation_id_var

# 로깅 설정
log = logging.getLogger(__name__)

# --- DB 설정 ---
DATABASE_URL = os.getenv("DATABASE_URL")
SCHEMA_NAME = os.getenv("SCHEMA")
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
EXCHANGE_NAME = "activities_exchange"


def on_message_received(ch, method, properties, body):
    """메시지 수신 시 호출될 콜백 함수"""
    received_corr_id = properties.correlation_id
    id_token = correlation_id_var.set(received_corr_id)

    event_type = method.routing_key

    log.info(f" [x] Received event '{event_type}'")

    db = SessionLocal()
    try:
        activity_data = json.loads(body)

        # 멱등성(Idempotency) 보장: 동일한 활동이 중복 저장되는 것을 방지
        exists = (
            db.query(ActivityLog).filter_by(activity_id=activity_data["id"]).first()
        )
        if exists:
            log.warning(
                f"Activity log with activity_id {activity_data['id']} already exists. Skipping."
            )
        else:
            activity_log = ActivityLog(
                activity_id=activity_data["id"],
                user_id=activity_data["user_id"],
                type=activity_data["type"],
                created_at=activity_data["created_at"],
            )
            db.add(activity_log)
            db.commit()
            log.info(
                f" [x] Saved activity log for user {activity_data['user_id']}, activity {activity_data['id']}"
            )

        # 메시지 처리 완료를 RabbitMQ에 알림 (Acknowledge)
        ch.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as e:
        log.error(f"Error processing message: {e}")
        db.rollback()
        # Nack
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    finally:
        db.close()
        correlation_id_var.reset(id_token)


def start_consuming():
    """RabbitMQ 메시지 구독을 시작하는 함수"""
    log.info("Starting consumer...")
    while True:
        try:
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(host=RABBITMQ_HOST)
            )
            channel = connection.channel()
            channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type="fanout")

            # exclusive=True: Consumer 연결이 끊어지면 큐가 자동으로 삭제됨
            result = channel.queue_declare(queue="", exclusive=True)
            queue_name = result.method.queue
            channel.queue_bind(exchange=EXCHANGE_NAME, queue=queue_name)

            channel.basic_consume(
                queue=queue_name, on_message_callback=on_message_received
            )
            channel.start_consuming()
        except pika.exceptions.AMQPConnectionError as e:
            log.error(f"Consumer: Connection failed: {e}. Retrying in 5 seconds...")
            time.sleep(5)
        except KeyboardInterrupt:
            log.info("Consumer stopped.")
            break
        except Exception as e:
            log.error(f"Consumer: An unexpected error occurred: {e}. Retrying in 5 seconds...")
            time.sleep(5)


if __name__ == "__main__":
    start_consuming()
