# Cloud-Based Website Uptime and Performance Monitoring Service

**Course** — CSCI 5253, Datacenter Scale Computing  
**Author** — Yuxiang Wang  
**Team** — Individual project

FastAPI accepts registrations and queues checks. PostgreSQL holds schedules, jobs and results. A scheduler publishes JSON tasks through RabbitMQ and replicas of the Python worker perform HTTP checks independently.

## 1. Start the service

Install and start Docker Desktop on Windows or Docker Engine with the Compose plugin on Linux. Copy `.env.example` to `.env` and replace both placeholder passwords with separate randomly generated values. Keep the same passwords while reusing the database and broker volumes.

```sh
docker compose up -d --build --wait --scale worker=2
docker compose ps
curl http://localhost:8000/health
```

Open [Swagger UI](http://localhost:8000/docs). The API is bound to the host loopback address. PostgreSQL and RabbitMQ have no host port mapping.

## 2. Submit and inspect a check

Using Swagger, call `POST /websites` with `{"url":"https://example.com","interval_seconds":60}`. Use the returned ID to call `POST /websites/{id}/check`. The response is HTTP 202 with the job ID. Poll `GET /jobs/{job_id}`, then retrieve the result with `GET /websites/{id}/latest`. Use `GET /websites/{id}/results` for history, newest first. List websites with `GET /websites`, inspect one with `GET /websites/{id}`, or disable it using `DELETE /websites/{id}`. A disabled site retains its history.

A manual check and the next periodic check are independent. Registration requires HTTP or HTTPS, a resolvable destination and a unique normalized URL. Duplicates return 409. Use an interval between 5 and 86,400 seconds. Job status is pending while queued or executing, then completed when a monitoring result is recorded or failed if execution is cancelled.

| Result | Meaning |
|---|---|
| UP | HTTP 200–399 |
| HTTP_ERROR | A server responded with an error status, typically HTTP 400–599 |
| DOWN | An HTTP response could not be obtained, for example due to a timeout, DNS or connection failure |

Response time measures through HTTP response headers and includes DNS, TCP and TLS when applicable. The worker pins the connection to a validated IP, keeps the original TLS hostname and records redirects without following them. A completed job can contain an HTTP_ERROR or DOWN result.

## 3. Run tests with the controlled target

Bring the default stack down with `docker compose down` first if port 8000 is in use. The test stack has separate volumes. Its explicitly configured mock target is available only inside Docker.

```sh
docker compose -p uptime-test -f compose.yaml -f compose.test.yaml up -d --build --wait
docker compose -p uptime-test -f compose.yaml -f compose.test.yaml exec -T -e INTEGRATION_API=http://api:8000 api python -m pytest -q
docker compose -p uptime-test -f compose.yaml -f compose.test.yaml logs --tail 30 worker scheduler
```

Use `http://mock:8080/ok`, `/missing`, `/error`, or `/slow?delay=5` for a controlled demo. Test and benchmark traffic must stay inside the Compose test stack. Use [the timed demo guide](docs/demo.md) for recording.

## 4. Repeat the benchmarks

Run the following commands for each replica count, substituting 1, 2 and 4 for both occurrences of the worker count. The benchmark submits 100 jobs to the mock and uses a fixed 250 ms response delay.

```sh
docker compose -p uptime-test -f compose.yaml -f compose.test.yaml up -d --wait --scale worker=1
docker compose -p uptime-test -f compose.yaml -f compose.test.yaml exec -T scheduler python -m benchmarks.worker_benchmark --workers 1
```

Run the API read benchmark with 10, 25 and 50 users. The API benchmark issues requests to `/health` and `/websites`.

```sh
docker compose -p uptime-test -f compose.yaml -f compose.test.yaml exec -T api locust -f benchmarks/locustfile.py --host http://api:8000 --headless -u 10 -r 25 -t 20s --only-summary
```

Read [the architecture](docs/architecture.md), [test evidence](docs/testing-notes.md) and [GCE deployment guide](docs/deployment.md). Use `docker compose down` with the same project and file flags to stop the test stack. Omit the volume-removal option to preserve history.
