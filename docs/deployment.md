# Deploy to Google Compute Engine

The functional and performance evidence comes from local Docker Desktop. GCE deployment is pending account and VM authorization.

1. Confirm the GCP project, billing, regional quota and VM estimate in the Cloud Console. Choose or reuse an approved Ubuntu VM with approximately 2 vCPUs and 4–8 GB RAM. Record machine type, zone, CPU, memory and the disk size used. If using a VM without a public IP, arrange outbound network access for packages, images and monitored URLs.
2. Install Docker Engine and the Compose plugin using [Docker's Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/). Confirm with `docker info` and `docker compose version`.
3. Clone the approved GitHub repository. Create `.env` from `.env.example`, set independent random passwords and restrict permissions with `chmod 600 .env`. Keep the benchmark override off the cloud VM.
4. Run `docker compose up -d --build --wait --scale worker=2`. Use `docker compose ps`, then run `curl -f http://127.0.0.1:8000/health` on the VM.
5. Connect through SSH forwarding. If using IAP, configure IAM and SSH ingress per the [Compute Engine IAP guide](https://docs.cloud.google.com/compute/docs/connect/ssh-using-iap). Keep port 8000, RabbitMQ and PostgreSQL off the public firewall.

```sh
gcloud compute ssh VM --project PROJECT --zone ZONE --tunnel-through-iap -- -N -L 8000:127.0.0.1:8000
```

With the tunnel open, visit `http://localhost:8000/docs`. Register `https://example.com` at a low frequency, queue a check and verify its result and history before using the deployment as evidence. Disable the demo registration afterward.
