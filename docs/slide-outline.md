# Seven slides for the recorded demo

1. **Cloud-Based Website Uptime and Performance Monitoring Service**  
   Yuxiang Wang, CSCI 5253 Datacenter Scale Computing, individual project.
2. **Project goals**  
   Register HTTP(S) sites, run manual or periodic checks, and retrieve status and history.
3. **Software and hardware components**  
   FastAPI/Uvicorn, PostgreSQL/SQLAlchemy, RabbitMQ/Pika, Python and Docker Compose. Intel i7-14700K local host. Docker reported 28 logical CPUs and 15.47 GiB RAM.
4. **Architecture and interactions**  
   Trace a registration and a job from the API through PostgreSQL, the scheduler, RabbitMQ, a worker and the target. The worker commits the result before acknowledgment.
5. **How I debugged the service**  
   Check the Docker engine, verify service health, reproduce failures with a mock, and trace a job by ID. Show the working API, results history and worker log.
6. **Benchmark results**  
   1, 2 and 4 workers processed 3.72, 7.12 and 13.44 jobs/s. The 50-user read workload reached 439.46 requests/s with 37 ms p95 and no failures.
7. **What I learned and would do differently**  
   Concurrent workers overlap target waits. Durable job IDs support debugging and recovery. Repeat the benchmark, measure resource pressure and add dead-letter reconciliation.
