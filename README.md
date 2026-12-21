# Barakah Store: microservices CI/CD, scaling and monitoring

A small online store built for the DevOps lab project.

```mermaid
flowchart LR
  U[User / Selenium / Locust] --> F[frontend :5000]
  F --> P[product-service :5001]
  F --> O[order-service :5002]
  O -->|reserve stock| P
  P --> DB[(PostgreSQL + PV/PVC)]
  O --> DB
  PR[Prometheus] -.scrapes.-> F & P & O
  G[Grafana] --> PR
```

Pipeline: Code Fetch → Build → Unit Tests → Docker Images (push) → Selenium Tests → Kubernetes Deploy → Monitoring → Cleanup

| Path | Contents |
|---|---|
| `services/` | Three Flask services, each with Dockerfile and pytest tests |
| `tests/functional/` | Selenium tests (screenshot on failure) |
| `Jenkinsfile` | The pipeline |
| `k8s/` | Deployments, Services, PV, PVC, HPA |
| `monitoring/` | Prometheus, kube-state-metrics, Grafana and dashboard |
| `loadtest/`, `experiments/` | Locust load, scaling and fault tests |
| `scripts/` | EC2 setup, deploy, cleanup |

## 1. EC2 server

Ubuntu 24.04, `t3.xlarge` recommended, 30 GB disk, preferably with an Elastic IP so the webhook address stays the same.
An instance of this size is **not** free tier. Stop it when you are not using it.

Security group:

| Port | Open to |
|---|---|
| 22 | your IP only |
| 8080 (Jenkins) | your IP, plus GitHub's webhook ranges (`hooks` list at https://api.github.com/meta) |
| 30080 (app), 30030 (Grafana), 30090 (Prometheus) | your IP only |

```bash
git clone https://github.com/asadalishah1/microservices-devops-cicd
cd microservices-devops-cicd
sudo bash scripts/setup-ec2.sh
```

## 2. Jenkins

1. Open `http://<EC2-IP>:8080`, unlock it and install the suggested plugins.
2. Add the plugins **Docker Pipeline** and **GitHub** (Git, Pipeline, JUnit and Credentials Binding come with the suggested set).
3. Manage Jenkins → Credentials → Global → add:

| ID | Kind | Value |
|---|---|---|
| `dockerhub-creds` | Username with password | DockerHub username and an **access token** |
| `shop-db-password` | Secret text | a database password you choose |
| `grafana-admin-password` | Secret text | a Grafana password you choose |

4. New Item → Pipeline. Tick *GitHub hook trigger for GITScm polling*.
   Definition: *Pipeline script from SCM*, Git, this repository URL, branch `*/main`, script path `Jenkinsfile`.
5. GitHub repo → Settings → Webhooks → Add: URL `http://<EC2-IP>:8080/github-webhook/` (keep the last `/`), content type `application/json`, push events.
6. Click **Build Now** once. After that, every push starts a build.

The DockerHub repositories `shop-frontend`, `shop-product-service` and `shop-order-service` are created by the first push.
Keep them public so Minikube can pull them.

## 3. Open the application

- App: `http://<EC2-IP>:30080`
- Grafana: `http://<EC2-IP>:30030` (user `admin`), dashboard *Barakah Store*
- Prometheus: `http://<EC2-IP>:30090`

## 4. Experiments

Run a build with **SKIP_CLEANUP = true** first. A push-triggered build uses the default (cleanup after 10 minutes), so do not push while measuring.

The `jenkins` user owns the cluster:

```bash
sudo -u jenkins -H bash
cd ~ && git clone https://github.com/asadalishah1/microservices-devops-cicd shop && cd shop
```

**Scaling, before and after HPA** (about 25 minutes)

```bash
bash experiments/scaling.sh        # results/without-hpa.html, results/with-hpa.html, replica and CPU CSVs
kubectl -n shop get hpa -w         # in a second terminal
```

**Fault recovery**

```bash
bash experiments/fault.sh          # results/fault-recovery.txt
```

**Rolling update**

```bash
bash experiments/probe.sh          # leave running; Ctrl+C prints success and failure counts
```

Then change the heading colour in `services/frontend/templates/index.html`, commit and push.
The version printed by the probe changes while requests continue. `kubectl -n shop rollout history deploy/frontend` shows the revisions.

**Optimisation**

```bash
cp -r results results-baseline
kubectl -n shop set env deploy/product-service CACHE_TTL_SECONDS=5
bash experiments/scaling.sh
```

Compare response time, requests per second and CPU with the baseline. Report what you measure, including if the cache makes little difference.
The cache is per pod, so stock shown on the page can be up to 5 seconds old. Order checks always use the database.

## 5. Screenshots for the report

1. EC2 instance and security group
2. Jenkins credentials list and job configuration
3. GitHub webhook delivery with a green tick
4. Pipeline stage view, all stages green
5. Console output of Code Fetch
6. Unit and Selenium test results in Jenkins
7. DockerHub repositories and tags
8. `kubectl -n shop get deploy,pods,svc,hpa,pvc` and `kubectl get pv`
9. The application with an order placed
10. HPA scaling up and down, Locust reports before and after
11. Fault recovery output
12. Rolling update probe output and new version
13. Prometheus targets page and Grafana dashboard under load
14. Cleanup stage output

## Run the unit tests locally

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-test.txt
for s in frontend product-service order-service; do
  pip install -r services/$s/requirements.txt && python -m pytest services/$s/tests
done
```
