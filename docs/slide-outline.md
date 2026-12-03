# Six slides for the recorded demo

1. **Cloud-Based Website Uptime and Performance Monitoring Service**  
   Yuxiang Wang · CSCI 5253 Datacenter Scale Computing · Individual project
2. **A job ID lets the client retrieve a check later**  
   Register an HTTP(S) URL. Run manual or periodic checks. Read availability, status, response time and history.
3. **The queue lets workers check targets independently**  
   Use the architecture diagram in the report. Walk through client → API → PostgreSQL → Scheduler → RabbitMQ → Worker → target → PostgreSQL → results API.
4. **Acknowledge the task after the database commits**  
   Transactional job creation, confirmed publication, one outstanding delivery per worker, persistent result and duplicate protection. Then switch to the live demo.
5. **Four workers completed 100 jobs in 7.44 seconds**  
   Show 3.72, 7.12 and 13.44 jobs/s for 1, 2 and 4 workers. All 300 checks completed successfully. At 50 Locust users, the read API handled 439.46 requests/s with p95 of 37 ms and zero errors over 20 seconds.
6. **The results describe a local single-host workload**  
   Slow targets, fixed dispatch polling, database connections and a single host bound the design. The next experiments would repeat the runs and isolate infrastructure pressure.
