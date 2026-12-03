import logging
from datetime import timedelta
from time import sleep

from sqlalchemy import select

from app.broker import publish_pending
from app.store import Job, Session, Website, now

LOG = logging.getLogger("scheduler")


def schedule_due():
    with Session.begin() as db:
        cutoff = now()
        sites = db.scalars(select(Website).where(
            Website.enabled.is_(True), Website.next_check_at <= cutoff
        ).order_by(Website.next_check_at).limit(100).with_for_update(skip_locked=True))
        for site in sites:
            db.add(Job(website_id=site.id))
            site.next_check_at = cutoff + timedelta(seconds=site.interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    while True:
        try:
            schedule_due()
            publish_pending()
        except Exception:
            LOG.exception("scheduler tick failed")
        sleep(1)
