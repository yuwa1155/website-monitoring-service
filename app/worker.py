import json
import logging
import socket
from time import sleep

from sqlalchemy.exc import SQLAlchemyError

from app.broker import QUEUE, connect
from app.monitor import check
from app.store import Job, Result, Session, Website, now

LOG = logging.getLogger("worker")
WORKER = socket.gethostname()


def handle(channel, delivery, _properties, body):
    tag = delivery.delivery_tag
    try:
        task = json.loads(body)
        job_id, site_id, url = task["job_id"], task["website_id"], task["url"]
        if not isinstance(job_id, str) or not isinstance(site_id, int) or not isinstance(url, str):
            raise ValueError("Invalid task fields")
    except (KeyError, TypeError, ValueError):
        LOG.warning("worker=%s status=invalid_message", WORKER)
        channel.basic_reject(tag, requeue=False)
        return

    try:
        with Session.begin() as db:
            job = db.get(Job, job_id, with_for_update=True)
            if job is not None and job.website_id == site_id and job.status == "pending":
                site = db.get(Website, site_id)
                if not site.enabled or site.url != url:
                    job.status = "failed"
                    job.error_message = "Website disabled or task URL does not match"
                else:
                    result = check(url)
                    db.add(Result(job_id=job.id, website_id=site_id, **result))
                    job.status = "completed"
                    LOG.info("worker=%s job_id=%s website_id=%s status=%s error=%r",
                             WORKER, job_id, site_id, result["status"], result["error_message"])
                job.completed_at = now()
    except SQLAlchemyError:
        LOG.exception("worker=%s job_id=%s website_id=%s status=db_retry", WORKER, job_id, site_id)
        sleep(1)
        channel.basic_nack(tag, requeue=True)
        return
    channel.basic_ack(tag)


def run():
    while True:
        try:
            connection, channel = connect()
            try:
                channel.basic_qos(prefetch_count=1)
                channel.basic_consume(QUEUE, handle)
                LOG.info("worker=%s status=ready", WORKER)
                channel.start_consuming()
            finally:
                if connection.is_open:
                    connection.close()
        except Exception:
            LOG.exception("worker=%s status=reconnecting", WORKER)
            sleep(3)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    run()
