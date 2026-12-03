from locust import HttpUser, between, task


class MonitoringReader(HttpUser):
    wait_time = between(0.05, 0.15)

    @task(2)
    def list_websites(self):
        self.client.get("/websites?limit=20", name="/websites")

    @task(1)
    def health(self):
        self.client.get("/health")
