import os
from contextlib import asynccontextmanager
from datetime import timedelta
from urllib.parse import quote, urlunsplit

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.monitor import resolve_target, validate_url
from app.store import Base, Job, Result, Session, Website, engine, now


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Website Uptime Monitoring", lifespan=lifespan)


class WebsiteInput(BaseModel):
    url: str = Field(max_length=2048)
    interval_seconds: int = Field(default=int(os.getenv("DEFAULT_INTERVAL", "60")), ge=5, le=86400)


def database():
    with Session() as db:
        yield db


def record(row):
    return {column.key: getattr(row, column.key) for column in row.__table__.columns}


def get_site(db, site_id, lock=False):
    site = db.get(Website, site_id, with_for_update=lock)
    if site is None:
        raise HTTPException(404, "Website not found")
    return site


@app.get("/health")
def health(db=Depends(database)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/websites", status_code=201)
def register(data: WebsiteInput, db=Depends(database)):
    try:
        address = validate_url(data.url)
        host = address.hostname.encode("idna").decode().lower().rstrip(".")
        host = f"[{host}]" if ":" in host else host
        default_port = 443 if address.scheme == "https" else 80
        netloc = f"{host}:{address.port}" if address.port and address.port != default_port else host
        url = urlunsplit((address.scheme, netloc, quote(address.path or "/", safe="/%:@!$&'()*+,;=-._~"),
                          quote(address.query, safe="/%?:@!$&'()*+,;=-._~"), ""))
        if len(url) > 2048:
            raise ValueError("Normalized URL is too long")
        resolve_target(validate_url(url))
    except (ValueError, OSError) as exc:
        raise HTTPException(422, str(exc)) from exc
    site = db.scalars(insert(Website).values(
        url=url, interval_seconds=data.interval_seconds,
        next_check_at=now() + timedelta(seconds=data.interval_seconds),
    ).on_conflict_do_nothing(index_elements=[Website.url]).returning(Website)).first()
    if site is None:
        raise HTTPException(409, "Website already registered")
    db.commit()
    return record(site)


@app.get("/websites")
def websites(offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db=Depends(database)):
    return [record(site) for site in db.scalars(select(Website).order_by(Website.id).offset(offset).limit(limit))]


@app.get("/websites/{id}")
def website(id: int, db=Depends(database)):
    return record(get_site(db, id))


@app.post("/websites/{id}/check", status_code=202)
def enqueue(id: int, db=Depends(database)):
    site = get_site(db, id, lock=True)
    if not site.enabled:
        raise HTTPException(409, "Monitoring is disabled")
    job = Job(website_id=id)
    db.add(job)
    db.commit()
    return {"job_id": job.id, "status": job.status}


@app.get("/jobs/{job_id}")
def job_status(job_id: str, db=Depends(database)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return record(job)


def results_query(db, site_id, limit, offset=0):
    get_site(db, site_id)
    return db.scalars(select(Result).where(Result.website_id == site_id)
                      .order_by(Result.checked_at.desc(), Result.id.desc()).offset(offset).limit(limit))


@app.get("/websites/{id}/latest")
def latest(id: int, db=Depends(database)):
    result = results_query(db, id, 1).first()
    if result is None:
        raise HTTPException(404, "No checks recorded")
    return record(result)


@app.get("/websites/{id}/results")
def results(id: int, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
            db=Depends(database)):
    return [record(result) for result in results_query(db, id, limit, offset)]


@app.delete("/websites/{id}", status_code=204)
def disable(id: int, db=Depends(database)):
    get_site(db, id, lock=True).enabled = False
    db.commit()
