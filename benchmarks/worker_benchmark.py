import argparse
import json
import os
from datetime import datetime
from statistics import mean
from time import monotonic, sleep
from uuid import uuid4

import requests


def run(workers, count, delay):
    api = "http://api:8000"
    with requests.Session() as session:
        def call(method, path, **kwargs):
            response = session.request(method, api + path, timeout=5, **kwargs)
            response.raise_for_status()
            return response.json()
        site = call("POST", "/websites", json={
            "url": f"http://mock:8080/slow?delay={delay}&run={uuid4()}", "interval_seconds": 86400,
        })["id"]
        start = monotonic()
        try:
            ids = {call("POST", f"/websites/{site}/check")["job_id"] for _ in range(count)}
            peak_ready = 0
            while True:
                queue = requests.get(
                    "http://rabbitmq:15672/api/queues/%2F/website_checks",
                    auth=("monitor", os.environ["RABBITMQ_PASSWORD"]), timeout=5,
                )
                if queue.ok:
                    peak_ready = max(peak_ready, queue.json().get("messages_ready", 0))
                results = call("GET", f"/websites/{site}/results?limit=500")
                completed = [row for row in results if row["job_id"] in ids]
                elapsed = monotonic() - start
                if len(completed) == count or elapsed > 120:
                    break
                sleep(.2)
            latencies = []
            for row in completed:
                job = call("GET", f"/jobs/{row['job_id']}")
                queued = datetime.fromisoformat(job["created_at"])
                finished = datetime.fromisoformat(job["completed_at"])
                latencies.append((finished - queued).total_seconds())
            successful = sum(row["status"] == "UP" for row in completed)
            print(json.dumps({
                "workers": workers, "jobs": count, "delay_seconds": delay,
                "wall_seconds": round(elapsed, 3), "successful_jobs_per_sec": round(successful / elapsed, 3),
                "mean_job_seconds": round(mean(latencies), 3) if latencies else None,
                "peak_sampled_ready": peak_ready, "failed": len(completed) - successful,
                "missing": count - len(completed),
            }), flush=True)
        finally:
            session.delete(f"{api}/websites/{site}", timeout=5).raise_for_status()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 501), default=100)
    parser.add_argument("--delay", type=float, default=.25)
    args = parser.parse_args()
    run(args.workers, args.jobs, args.delay)
