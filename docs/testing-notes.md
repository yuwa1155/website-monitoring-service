# Verification results

Measured December 3, 2026, using Docker Desktop Linux containers on Windows. Host CPU was Intel Core i7-14700K. Docker reported 28 logical CPUs and 16,611,610,624 bytes RAM (15.47 GiB). The application image used Python 3.12. Docker Compose was v5.1.1. All benchmark traffic stayed inside the test project.

## Functional verification

`python -m pytest -q` inside the API container ran **14 tests in 18.56 seconds**, all passing. It covered address validation, a simulated DNS failure, API health, registration, duplicate detection, job publication, 200/404/500 responses, timeout, latest and historical results, soft disabling, and automatic scheduling.

Additional recovery checks passed:

- A standalone AMQP consumer took a real queued job and exited before ACK. After starting two workers, the expected job produced exactly one UP result.
- Restarting PostgreSQL and FastAPI retained that result.
- Stopping the mock after registration produced a DOWN result with a DNS error. The mock was then restarted.

Initial troubleshooting included a stopped Docker engine and a Windows Python app alias that did not launch. Starting Docker Desktop outside the sandbox restored the engine. Running Python and installing requirements in the application image gave the test and application processes a shared environment.

## Worker scaling

One sample per worker count, 100 submitted jobs each, fixed 0.25 s target delay. Wall time includes submission, dispatch and result polling. Mean job time is the average from job creation to database completion timestamp. Queue depth is the maximum ready count sampled through RabbitMQ management during polling and can miss peaks. Runs used the same Compose stack.

| Workers | Jobs | Wall time (s) | Successful jobs/s | Mean job time (s) | Sampled ready peak | Failed | Missing |
|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | 100 | 26.870 | 3.722 | 13.705 | 82 | 0 | 0 |
| 2 | 100 | 14.051 | 7.117 | 7.413 | 98 | 0 | 0 |
| 4 | 100 | 7.443 | 13.435 | 3.937 | 22 | 0 | 0 |

Four workers processed 3.61 times as many successful jobs per second as one. Each worker can only handle one HTTP check at a time, so overlap reduced waiting behind slow responses. The one-second scheduler tick and the time needed to submit or poll jobs affect the reported throughput. Queue samples are snapshots, so the 2-worker sample being higher than the 1-worker sample does not establish a larger true peak.

## API read workload

Locust 2.37.10, one 20-second run per user count, with a 25 users/s spawn rate and 50–150 ms user think time. Each run mixed `GET /websites?limit=20` and `GET /health` with weights 2:1. The Locust process ran in the API container. Values come from the aggregated rows and Locust's rounded latency display.

| Users | Requests | Requests/s | Mean (ms) | p95 (ms) | Failures |
|--:|--:|--:|--:|--:|--:|
| 10 | 1,928 | 97.02 | 2 | 4 | 0 (0.00%) |
| 25 | 4,809 | 241.84 | 3 | 8 | 0 (0.00%) |
| 50 | 8,738 | 439.46 | 10 | 37 | 0 (0.00%) |

The 50-user run showed higher tail latency. The tests did not isolate CPU, database contention, or another specific cause. They establish observed throughput for the short local workloads, rather than sustainable maximum capacity or the latency of scheduling and completing a check. No public targets were used for performance testing.
