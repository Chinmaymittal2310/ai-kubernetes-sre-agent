# AI Kubernetes SRE Agent

An AI-powered Kubernetes monitoring and troubleshooting
assistant that combines real-time Kubernetes evidence,
Prometheus metrics, and Gemini AI to investigate workload
failures and recommend remediation actions.
[![CI Pipeline](https://github.com/Chinmaymittal2310/ai-kubernetes-sre-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Chinmaymittal2310/ai-kubernetes-sre-agent/actions/workflows/ci.yml)

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![AI](https://img.shields.io/badge/AI-Gemini-purple)
![Monitoring](https://img.shields.io/badge/Monitoring-Prometheus-orange)


## Overview

The project demonstrates how Artificial Intelligence can
assist Site Reliability Engineers and DevOps engineers
with Kubernetes monitoring, incident investigation,
root cause analysis, and recovery verification.

## Key Features

- Kubernetes workload health monitoring
- Automated collection of pod events and container logs
- Prometheus CPU, memory, and restart metrics
- Grafana monitoring dashboards
- AI-powered root cause analysis using Gemini
- LangGraph-based investigation workflow
- Interactive chatbot with conversation context
- Evidence-based remediation recommendations
- Human-approved demo remediation
- Kubernetes deployment recovery verification
- Namespace-scoped, read-only Kubernetes RBAC
- Docker containerization
- Kubernetes readiness and liveness probes
- Kubernetes Secret integration
- Local remediation audit logging

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| AI Model | Google Gemini |
| AI Orchestration | LangGraph |
| Backend | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Containerization | Docker |
| Container Orchestration | Kubernetes |
| Local Kubernetes | Minikube |
| Monitoring | Prometheus |
| Visualization | Grafana |
| Package Management | Helm |
| Version Control | Git and GitHub |

## Architecture

```mermaid
flowchart TD
    A[User / SRE Engineer] --> B[Chatbot UI]
    B --> C[FastAPI Backend]
    C --> D[LangGraph Investigation]
    D --> E[Kubernetes API]
    D --> F[Prometheus]
    E --> G[Structured Evidence]
    F --> G
    G --> H[Gemini AI]
    H --> I[Diagnosis and Recommendations]
    I --> J[Human Approval - Demo CLI]
    J --> K[Controlled Remediation]
    K --> L[Recovery Verification]
    F --> M[Grafana Dashboards]
```

## Investigation Workflow

1. Collect Kubernetes workload evidence.
2. Retrieve Prometheus resource metrics.
3. Classify healthy and problematic pods.
4. Investigate problematic workloads.
5. Generate AI-assisted root cause analysis.
6. Validate the diagnosis response structure.
7. Recommend remediation actions.
8. Verify deployment recovery.

## Tested Failure Scenarios

| Scenario | Detection | Diagnosis | Recovery |
|---|---|---|---|
| ImagePullBackOff | Passed | Passed | Passed |
| CrashLoopBackOff | Passed | Passed | Passed |
| OOMKilled | Passed | Passed | Passed |

### ImagePullBackOff

Detected an invalid container image tag using Kubernetes
container status and events.

### CrashLoopBackOff

Identified a failing startup command, non-zero exit codes,
and repeated container restarts.

### OOMKilled

Identified unbounded memory allocation and OOM termination.
Recommended correcting application behavior rather than
simply increasing the memory limit.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | API health check |
| GET | /cluster-summary | Workload health summary |
| GET | /metrics | Prometheus metrics |
| GET | /diagnose | AI investigation workflow |
| POST | /chat | Interactive AI assistant |
| GET | /remediation/plan | Generate demo remediation plan |
| POST | /remediation/verify | Verify demo recovery |
| GET | /ui | Chatbot dashboard |
| GET | /docs | Swagger API documentation |

## Security

- Namespace-scoped Kubernetes RBAC
- Read-only permissions for the deployed agent
- Non-root container execution
- Kubernetes Secret-based API key configuration
- Disabled privilege escalation
- Dropped Linux container capabilities
- Human approval required for demo remediation
- Server-side dry run before remediation
- Local remediation audit records

## Project Structure

    ai-kubernetes-sre-agent/
    ├── agent/
    │   ├── ai_diagnosis.py
    │   ├── api.py
    │   ├── graph.py
    │   ├── kube_auth.py
    │   ├── kubernetes_monitor.py
    │   ├── prometheus_monitor.py
    │   └── remediation.py
    ├── frontend/
    │   └── index.html
    ├── k8s/
    │   ├── deployment.yaml
    │   ├── service.yaml
    │   ├── rbac.yaml
    │   └── oom-test.yaml
    ├── Dockerfile
    ├── requirements.txt
    ├── .dockerignore
    ├── .gitignore
    └── README.md

## Installation and Deployment

### Prerequisites

- Git
- Docker Desktop
- Minikube
- kubectl
- Helm
- Python 3.12
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/Chinmaymittal2310/ai-kubernetes-sre-agent.git
cd ai-kubernetes-sre-agent
```

### 2. Start Kubernetes

```bash
minikube start --driver=docker --cpus=2 --memory=4096
minikube addons enable metrics-server
kubectl create namespace sre-agent
kubectl create namespace monitoring
```

### 3. Install Prometheus and Grafana

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install monitoring prometheus-community/kube-prometheus-stack --namespace monitoring --set grafana.enabled=true --set alertmanager.enabled=false --set prometheus.prometheusSpec.retention=2d --set prometheus.prometheusSpec.resources.requests.memory=256Mi --set prometheus.prometheusSpec.resources.requests.cpu=100m
```

### 4. Configure Gemini API Key

Run the following commands in PowerShell:

```powershell
$env:GEMINI_API_KEY = Read-Host "Enter Gemini API key" -MaskInput

$secret = @{
    apiVersion = "v1"
    kind = "Secret"
    metadata = @{
        name = "sre-agent-gemini"
        namespace = "sre-agent"
    }
    type = "Opaque"
    stringData = @{
        GEMINI_API_KEY = $env:GEMINI_API_KEY
    }
}

$secret | ConvertTo-Json -Depth 6 -Compress | kubectl apply --server-side -f -
Remove-Variable secret
```

Never commit API keys or actual Kubernetes Secret values
to the repository.

### 5. Build and Load the Docker Image

```bash
docker build -t ai-kubernetes-sre-agent:v1.1 .
minikube image load ai-kubernetes-sre-agent:v1.1
```

### 6. Deploy the SRE Agent

```bash
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

Verify the deployment:

```bash
kubectl rollout status deployment/ai-kubernetes-sre-agent -n sre-agent --timeout=180s
kubectl get pods -n sre-agent
kubectl get svc -n sre-agent
```

### 7. Access the Application

```bash
kubectl port-forward svc/ai-kubernetes-sre-agent 8001:8000 -n sre-agent
```

| Interface | URL |
|---|---|
| AI SRE Dashboard | http://localhost:8001/ui |
| Swagger API | http://localhost:8001/docs |
| Health Check | http://localhost:8001/health |
| Cluster Summary | http://localhost:8001/cluster-summary |

### 8. Access Monitoring Dashboards

Run these commands in separate terminals:

```bash
kubectl port-forward svc/monitoring-grafana 3000:80 -n monitoring
```

```bash
kubectl port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090 -n monitoring
```

- Grafana: http://localhost:3000
- Prometheus: http://localhost:9090

## Example Chatbot Questions

- Are there any unhealthy pods?
- Why is my pod in CrashLoopBackOff?
- What caused the OOMKilled error?
- Which pods are consuming the most memory?
- Why is my container restarting?
- What remediation steps should I take?
- Has my deployment recovered?

## Current Limitations

- Designed as a local Kubernetes proof of concept.
- Monitoring is limited to the configured namespace.
- AI diagnosis requires human factual verification.
- Response validation checks structure, not factual accuracy.
- Remediation execution is limited to an approved demo action.
- Application logs may be unavailable for terminated containers.
- Authentication and sensitive log redaction are not implemented.
- Local audit records are not tamper-proof or durable in pods.
- Prometheus may miss short-lived resource usage spikes.

## Future Enhancements

- Automated CI/CD pipeline
- Historical incident analysis
- Alertmanager integration
- Multi-namespace monitoring
- Persistent incident storage
- Authentication and authorization
- Sensitive data redaction
- Additional controlled remediation workflows

## Author

Chinmay Mittal

Cloud & DevOps Engineer

GitHub: https://github.com/Chinmaymittal2310
