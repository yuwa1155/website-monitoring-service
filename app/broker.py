import json
import os

import pika
from sqlalchemy import select

from app.store import Job, Session, Website, now

QUEUE = "website_checks"


def connect():
    connection = pika.BlockingConnection(pika.ConnectionParameters(
        host="rabbitmq", credentials=pika.PlainCredentials("monitor", os.environ["RABBITMQ_PASSWORD"]),
        heartbeat=60, blocked_connection_timeout=5, socket_timeout=5, stack_timeout=10,
    ))
    try:
        channel = connection.channel()
        channel.queue_declare(QUEUE, durable=True, arguments={
            "x-queue-type": "quorum", "x-delivery-limit": 5,
        })
        return connection, channel
    except Exception:
        connection.close()
        raise


def publish_pending():
    with Session.begin() as db:
        rows = db.execute(select(Job, Website.url).join(Website).where(
            Job.published_at.is_(None)
        ).order_by(Job.created_at).limit(100).with_for_update(of=Job, skip_locked=True)).all()
        if not rows:
            return
        connection, channel = connect()
        try:
            channel.confirm_delivery()
            for job, url in rows:
                channel.basic_publish("", QUEUE, json.dumps({
                    "job_id": job.id, "website_id": job.website_id, "url": url,
                }).encode(), pika.BasicProperties(content_type="application/json", delivery_mode=2),
                    mandatory=True)
                job.published_at = now()
        finally:
            connection.close()
