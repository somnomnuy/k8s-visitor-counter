# Kubernetes Visitor Counter

![CI](https://github.com/YOUR_USERNAME/k8s-visitor-counter/actions/workflows/ci.yml/badge.svg)

A small Flask web app that counts page visits using Redis, deployed on a local Kubernetes cluster (minikube) and monitored with Prometheus and Grafana.

I built this personal project in two stages to learn Kubernetes hands-on. Stage 1 covers deploying and running an app. Stage 2 covers observing it: metrics, dashboards, alerts and persistent storage.

## Project Evolution

| | v1.0: Deploy | v2.0: Observe |
|---|---|---|
| Goal | Run a containerized app on Kubernetes | Monitor the app and make data durable |
| App | Flask + Redis | Added custom Prometheus metrics (`/metrics`) |
| Storage | Redis in memory (data lost on restart) | Redis with PersistentVolumeClaim and AOF |
| Reliability | Health probes, resource limits, rolling updates | Alerts for 5xx error rate and no available pods |
| Scaling | HPA (2 to 5 Pods on CPU) | Scaling visible in Grafana during load tests |
| Tooling | Docker, kubectl, minikube | + Helm, Prometheus, Grafana, ServiceMonitor |
| CI | Build Docker image | + Validate Kubernetes manifests with kubeconform |

Source for each stage: tags `v1.0` and `v2.0`

## Architecture (v2.0)

```mermaid
flowchart LR
    U[User] --> WS[Service: web<br/>NodePort]
    WS --> W1[Pod: web 1]
    WS --> W2[Pod: web 2]
    W1 --> RS[Service: redis<br/>ClusterIP]
    W2 --> RS
    RS --> R[Pod: redis]
    R --- PVC[(PVC: redis-data)]
    P[Prometheus] -. scrape /metrics .-> W1
    P -. scrape /metrics .-> W2
    P --> G[Grafana]
    P --> A[Alert rules]
```

## Tech Stack

| Area | Tools |
|------|-------|
| App | Python, Flask, Gunicorn, prometheus-client |
| Data | Redis (with persistent volume) |
| Container | Docker |
| Orchestration | Kubernetes (minikube), Helm |
| Monitoring | Prometheus, Grafana (kube-prometheus-stack) |
| CI | GitHub Actions, kubeconform |

## Features

### v1.0
- Deployment with 2 replicas behind a Service. Each page shows the Pod name that served the request.
- ConfigMap for configuration (`REDIS_HOST`, `APP_TITLE`)
- Readiness and liveness probes (`/readyz`, `/livez`)
- Resource requests and limits
- Horizontal Pod Autoscaler (2 to 5 Pods at 50% CPU)
- Rolling updates and rollback with no downtime

### v2.0
- Custom metrics: request count, error count and latency histogram
- Prometheus and Grafana installed with Helm
- ServiceMonitor so Prometheus discovers the app automatically
- Grafana dashboard exported as code (`grafana/web-dashboard.json`)
- Alert rules: `HighErrorRate` and `WebDown`
- Redis data survives Pod restarts (PVC and append-only file)

## Project Structure

```
k8s-visitor-counter/
├── app.py
├── requirements.txt
├── Dockerfile
├── k8s/
│   ├── redis.yaml
│   ├── web.yaml
│   ├── hpa.yaml
│   ├── servicemonitor.yaml
│   └── alerts.yaml
├── grafana/
│   └── web-dashboard.json
├── docs/                      # screenshots
└── .github/workflows/ci.yml
```

## Prerequisites

- Docker, kubectl, minikube, Helm

## How to Run

```bash
# 1. Start the cluster (extra resources for the monitoring stack)
minikube start --driver=docker --cpus=2 --memory=4096
minikube addons enable metrics-server

# 2. Build the image inside minikube
minikube image build -t visitor-app:2.0 .

# 3. Deploy the app
kubectl apply -f k8s/redis.yaml -f k8s/web.yaml
kubectl get pods        # wait until all Pods are Running and READY 1/1

# 4. Install Prometheus and Grafana
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace

# 5. Connect monitoring to the app
kubectl apply -f k8s/servicemonitor.yaml -f k8s/alerts.yaml

# 6. Open the app (keep this terminal open)
minikube service web --url
```

Open Grafana (keep this terminal open), then go to http://localhost:3000 with user `admin`:

```bash
kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80
kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 -d
```

Open Prometheus at http://localhost:9090:

```bash
kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090
```

To import the dashboard: Grafana → Dashboards → New → Import → upload `grafana/web-dashboard.json`.

Clean up:

```bash
kubectl delete -f k8s/
helm uninstall monitoring -n monitoring
minikube stop
```

## Demos

### 1. Self-healing
Delete a Pod and Kubernetes recreates it automatically.

```bash
kubectl delete pod -l app=web
kubectl get pods -w
```

![self-healing](docs/self-healing.png)

### 2. Rolling update and rollback

```bash
minikube image build -t visitor-app:2.1 .
kubectl set image deployment/web web=visitor-app:2.1
kubectl rollout status deployment/web
kubectl rollout undo deployment/web
```
![rolling-update](docs/rolling-update.png)

### 3. Persistent storage
Open the app until the counter shows 12, delete the Redis Pod, and the counter continues from 12->13.

```bash
kubectl delete pod -l app=redis
```

Before

![rolling-update](docs/before-delete.png)
After

![rolling-update](docs/after-delete.png)

### 4. Prometheus scraping the app
Both web Pods appear as UP targets.

![targets](docs/kube-etcd.png)

### 5. Grafana dashboard
Panels: requests per second, 5xx error rate, p95 latency and CPU per Pod.

| Panel | PromQL |
|-------|--------|
| Requests per second | `sum(rate(http_requests_total{job="web"}[1m]))` |
| Error rate (5xx) | `sum(rate(http_requests_total{job="web",status=~"5.."}[1m]))` |
| Latency p95 | `histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{job="web"}[5m])) by (le))` |
| CPU per Pod | `sum(rate(container_cpu_usage_seconds_total{pod=~"web-.*"}[2m])) by (pod)` |

![dashboard](docs/grafana-dashboard.png)

### 6. Alert firing
Generate errors with the `/error` endpoint, and `HighErrorRate` goes to Firing after about 1 to 2 minutes.

```bash
kubectl run load --image=busybox:1.36 --restart=Never -- sh -c "while true; do wget -qO- http://web/error; wget -qO- http://web/; done"
kubectl delete pod load
```

![alert](docs/high-error-rate-firing.png)

### 7. Autoscaling under load
Increase traffic and watch request rate, CPU and Pod count rise together.

```bash
kubectl apply -f k8s/hpa.yaml
kubectl run load --image=busybox:1.36 --restart=Never -- sh -c "while true; do wget -qO- http://web; done"
kubectl get hpa -w
kubectl delete pod load
```

![hpa](docs/load-test-autoscaling.png)


## Limitations and Future Improvements

- Alerts are only visible in Prometheus and are not sent to Slack/LINE (Alertmanager receivers are not configured)
- Runs on a local cluster, not a production environment

Next steps:
- Package the manifests as a Helm chart
- Add Redis Exporter and a Redis dashboard
- Add Loki for centralized logs

## What I Learned

- The difference between Pod, Deployment, Service and PersistentVolumeClaim
- Why readiness and liveness probes are separate
- How Prometheus works (pull model, counters vs histograms, `rate()`)
- How to turn metrics into dashboards and alerts, and verify them with load tests
- How to debug with `kubectl describe`, `logs` and `get events`
