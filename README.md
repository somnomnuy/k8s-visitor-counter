# Kubernetes Visitor Counter

![CI](https://github.com/somnomnuy/k8s-visitor-counter/actions/workflows/ci.yml/badge.svg)

A small Flask web app that counts page visits using Redis, deployed on a local Kubernetes cluster (minikube).
I built this personal project to learn core Kubernetes concepts hands-on: containerization, health probes, self-healing, rolling updates, autoscaling and CI.

## Architecture

```mermaid
flowchart LR
    U[User] --> WS[Service: web<br/>NodePort]
    WS --> W1[Pod: web 1]
    WS --> W2[Pod: web 2]
    W1 --> RS[Service: redis<br/>ClusterIP]
    W2 --> RS
    RS --> R[Pod: redis]
```

## Tech Stack

| Area | Tools |
|------|-------|
| App | Python, Flask, Gunicorn |
| Data | Redis |
| Container | Docker |
| Orchestration | Kubernetes (minikube) |
| CI | GitHub Actions |

## Features

- **Deployment with 2 replicas** behind a Service (load balanced). Each page shows the Pod name that served the request.
- **ConfigMap** for configuration (`REDIS_HOST`, `APP_TITLE`) so config is separate from the image.
- **Readiness and liveness probes** (`/readyz`, `/livez`). Traffic only goes to Pods that can reach Redis.
- **Resource requests and limits** on the web containers.
- **Horizontal Pod Autoscaler**: scales 2 to 5 Pods at 50% CPU.
- **Rolling updates and rollback** with zero downtime.
- **GitHub Actions** builds the Docker image on every push.

## Project Structure

```
k8s-visitor-counter/
├── app.py
├── requirements.txt
├── Dockerfile
├── k8s/
│   ├── redis.yaml
│   ├── web.yaml
│   └── hpa.yaml
└── .github/workflows/ci.yml
```

## Prerequisites

- Docker
- kubectl
- minikube

## How to Run

```bash
# 1. Start the cluster
minikube start --driver=docker

# 2. Build the image inside minikube
minikube image build -t visitor-app:1.0 .

# 3. Deploy
kubectl apply -f k8s/redis.yaml -f k8s/web.yaml
kubectl get pods        # wait until all Pods are Running and READY 1/1

# 4. Open the app (keep this terminal open)
minikube service web --url
```

Refresh the page a few times. The visit counter goes up and the Pod name changes as requests are balanced across Pods.

To clean up:

```bash
kubectl delete -f k8s/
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
minikube image build -t visitor-app:1.1 .
kubectl set image deployment/web web=visitor-app:1.1
kubectl rollout status deployment/web
kubectl rollout undo deployment/web
```
 
![rolling-update](docs/rolling-update.png)
 
### 3. Autoscaling
 
```bash
minikube addons enable metrics-server
kubectl apply -f k8s/hpa.yaml
kubectl run load --image=busybox:1.36 --restart=Never -- sh -c "while true; do wget -qO- http://web; done"
kubectl get hpa -w
kubectl delete pod load
```
 
![hpa](docs/hpa.png)



## Challenges and Solutions

| Problem | Cause | Solution |
|---------|-------|----------|
| HPA shows `<unknown>` CPU | metrics-server was not enabled | Ran `minikube addons enable metrics-server` |

## Limitations and Future Improvements
- Redis runs as a single Pod without persistent storage, so the counter resets if the Redis Pod restarts.
- Next steps:
  - Add a PersistentVolumeClaim and enable Redis persistence
  - Package the manifests as a Helm chart
  - Push the image to a registry in CI and deploy automatically
  - Add Prometheus and Grafana for monitoring

## What I Learned
- Why readiness and liveness probes are separate
- How Kubernetes keeps the desired state (self-healing, scaling, rollouts)
- How to debug with `kubectl describe`, `logs` and `get events`
