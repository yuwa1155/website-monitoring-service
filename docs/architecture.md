# Architecture

```mermaid
flowchart TD
  Client[Swagger UI or curl]
  subgraph Host[Docker Compose on one host]
    API[FastAPI]
    DB[(PostgreSQL · sites, jobs, results)]
    Scheduler[Scheduler and job publisher]
    MQ[RabbitMQ · durable JSON queue]
    W1[Worker replica 1]
    W2[Worker replica 2]
    API <-->|sites, pending jobs, results| DB
    Scheduler <-->|schedules and unpublished jobs| DB
    Scheduler -->|confirmed publish| MQ
    MQ -->|task| W1
    MQ -->|task| W2
    W1 -->|commits result| DB
    W2 -->|commits result| DB
  end
  Client <-->|REST and JSON| API
  W1 <-->|HTTP request and response| Target[Target websites]
  W2 <-->|HTTP request and response| Target
```

A manual check inserts a job before returning HTTP 202. The periodic scheduler inserts due jobs and advances their next-check timestamps in the same PostgreSQL transaction. The publisher reads unpublished jobs with row locks and marks them published only after RabbitMQ confirms acceptance. If the application loses the database transaction after a publish, it may publish that job again. Workers lock the job row and use its terminal status plus a unique result constraint to guard against duplicate results.

Workers fetch one unacknowledged message at a time. A result and its job state commit together before the worker acknowledges the delivery. If a worker exits before committing, PostgreSQL rolls back and RabbitMQ can redeliver the message. If it exits after committing, a redelivery sees the existing terminal state. A prolonged database failure can exhaust RabbitMQ's delivery limit and leave an accepted job pending. A future version should add a dead-letter queue and reconciliation.

Each HTTP request holds a job row lock and occupies a database connection. This keeps duplicate delivery handling simple and can limit high-concurrency scaling. The scheduler opens a broker connection per publication batch and polls once per second. Slow targets, queue backlog and database pressure can increase job latency. All components share one host and are subject to that host's failures.
