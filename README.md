# Wisecow on Kubernetes

[![Wisecow CI/CD](https://github.com/Swappykhot/AccuKnox-DevOps-Assessment/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Swappykhot/AccuKnox-DevOps-Assessment/actions/workflows/ci-cd.yml)

**AccuKnox DevOps Trainee Practical Assessment · Swapnil Rajendra Khot**

Wisecow serves a random quote as ASCII cow artwork. This project packages the Bash application in Docker, runs two replicas on Kubernetes and provides HTTPS access through Traefik. Two Python utilities analyze web access logs and check HTTP endpoints.

## Problem 1 · Containerization and deployment

### Local architecture

```mermaid
flowchart TD
    A[Browser or curl] -->|HTTPS 8443| B[Local port forward]
    B -->|Service port 443| C[Traefik]
    D[wisecow-tls Secret] --> C
    E[Ingress for wisecow.local] --> C
    C -->|HTTP| F[wisecow-service port 80]
    F -->|4499| G[Wisecow Pod 1]
    F -->|4499| H[Wisecow Pod 2]
```

The diagram shows logical routing. Traefik terminates TLS and uses the Service's backend endpoints. Traffic to the application Pods uses HTTP.

### Run locally

The local lab used Ubuntu 22.04 on WSL2. Install Git, Bash, Docker Engine, curl, Python 3, Minikube, Helm and OpenSSL. Run commands from the repository root.

```bash
git clone https://github.com/Swappykhot/AccuKnox-DevOps-Assessment.git
cd AccuKnox-DevOps-Assessment
docker build -t wisecow:local .
docker run -d --name wisecow-local -p 127.0.0.1:4500:4499 wisecow:local
curl -fsS http://127.0.0.1:4500/
curl -fsS http://127.0.0.1:4500/health
```

The root path returns artwork. The health endpoint returns `Healthy`. To download the published image separately, run `docker pull ghcr.io/swappykhot/wisecow-app:latest`.

### Deploy to Minikube

```bash
minikube start --driver=docker --cpus=2 --memory=2200
minikube kubectl -- apply -f k8s/deployment.yaml -f k8s/service.yaml
minikube kubectl -- rollout status deployment/wisecow --timeout=180s
minikube kubectl -- get pods,svc -l app=wisecow -o wide
```

The [Deployment](k8s/deployment.yaml) uses a commit-tagged GHCR image. The [ClusterIP Service](k8s/service.yaml) selects Pods with `app=wisecow`. Expect two ready replicas.

| Setting | Configuration |
|---|---|
| Rollout | One extra Pod allowed, zero unavailable, five seconds minimum readiness |
| Probes | HTTP GET /health every 5 seconds for readiness and 10 seconds for liveness |
| CPU per Pod | 50m requested, 200m limit |
| Memory per Pod | 32 MiB requested, 128 MiB limit |
| Container privileges | UID/GID 10001, read-only root filesystem, no privilege escalation |
| Runtime controls | All Linux capabilities dropped, RuntimeDefault seccomp |

### Configure HTTPS

Install Traefik in the Minikube context. The lab used Traefik v3.8.3.

```bash
helm repo add traefik https://traefik.github.io/charts
helm repo update
helm upgrade --install traefik traefik/traefik \
  --kube-context minikube --namespace traefik --create-namespace \
  --set service.spec.type=NodePort --wait --timeout 5m
minikube kubectl -- get pods,svc -n traefik
```

Generate a self-signed lab certificate once. Skip generation if you already have the matching certificate and key. Keep the private key outside Git.

```bash
mkdir -p ~/wisecow-tls
chmod 700 ~/wisecow-tls
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ~/wisecow-tls/tls.key -out ~/wisecow-tls/tls.crt \
  -subj "/CN=wisecow.local" -addext "subjectAltName=DNS:wisecow.local"
chmod 600 ~/wisecow-tls/tls.key
```

Create the Secret in the same namespace as the [Ingress](k8s/ingress.yaml). Leave the port forward running in this terminal.

```bash
minikube kubectl -- create secret tls wisecow-tls -n default \
  --cert="$HOME/wisecow-tls/tls.crt" --key="$HOME/wisecow-tls/tls.key" \
  --dry-run=client -o yaml | minikube kubectl -- apply -f -
minikube kubectl -- apply -f k8s/ingress.yaml
minikube kubectl -- port-forward -n traefik service/traefik 8443:443
```

In a second terminal, verify the certificate and hostname without changing system trust.

```bash
curl -fsS --max-time 10 --cacert ~/wisecow-tls/tls.crt \
  --resolve wisecow.local:8443:127.0.0.1 https://wisecow.local:8443/
```

### Continuous integration and deployment

The [GitHub Actions workflow](.github/workflows/ci-cd.yml) runs on pushes to main and manual dispatch.

```mermaid
flowchart TD
    A[Push to main or manual run] --> B[Run Python tests]
    B --> C[Build and test Docker image]
    C --> D[Publish SHA and latest tags to GHCR]
    D --> E[Create temporary Kind cluster]
    E --> F[Load image and deploy current SHA]
    F --> G[Verify rollout and HTTP responses]
```

The workflow uses the repository token with content read and package write permissions. It loads the locally built image into Kind and sets the Deployment image to the current commit tag at runtime. The runner checks both the health response and cow artwork.

[Run 3](https://github.com/Swappykhot/AccuKnox-DevOps-Assessment/actions/runs/51912203284) passed all eight Python tests and deployed two ready replicas. The temporary cluster is removed after the run. The workflow does not update the persistent Minikube environment or exercise its TLS configuration.

### Troubleshooting intermittent 502 responses

The original server returned occasional empty responses. Direct Pod requests reproduced the failure 4 times in 20 attempts. Standalone Docker reproduced it once in 20 attempts. This narrowed the investigation beyond the Ingress layer.

The updated [Bash server](wisecow.sh) replaces the shared FIFO and sequential Netcat loop with a Socat process per connection. It sends explicit HTTP headers and handles health requests separately. Multiple changes were tested together, so the exact cause was not isolated.

| Local test | Original | Updated |
|---|---:|---:|
| Docker sequential | 19/20 | 100/100 reported |
| Docker concurrent | Untested | 100/100 |
| Kubernetes HTTPS sequential | 7/10 | 100/100 |
| Kubernetes HTTPS concurrent | Untested | 100/100 |

Concurrent tests used up to ten connections. These counts describe individual lab runs. They do not establish a production availability guarantee.

To investigate a rollout, inspect Pod events, application logs and revision history.

```bash
minikube kubectl -- describe pods -l app=wisecow
minikube kubectl -- logs -l app=wisecow --prefix=true --tail=50
minikube kubectl -- rollout history deployment/wisecow
```

If a previous working revision exists, use `minikube kubectl -- rollout undo deployment/wisecow` and check rollout status again.

## Problem 2 · Python automation

Both tools use the Python standard library. Run them from the repository root.

### Objective 3 · Web server log analyzer

[log_analyzer.py](scripts/log_analyzer.py) reads common or combined access log entries, groups paths without query strings and reports response codes, 404s, server errors, malformed lines and the five busiest clients and pages.

```bash
python3 scripts/log_analyzer.py tests/sample_access.txt
```

The [sample](tests/sample_access.txt) contains 12 valid requests, two 404s, two 5xx responses and one invalid line. The most requested path is `/products` with four requests. Client `192.168.1.10` made five requests. A file access error returns exit code 1.

### Objective 4 · Application health checker

[health_checker.py](scripts/health_checker.py) checks the final HTTP status after redirects. Each invocation performs a single availability check. The HTTP example uses the standalone Docker container.

```bash
python3 scripts/health_checker.py http://127.0.0.1:4500/health --timeout 5
```

For HTTPS, keep the Traefik port forward running and ensure the machine running Python resolves `wisecow.local` to `127.0.0.1`.

```bash
python3 scripts/health_checker.py https://wisecow.local:8443/health \
  --ca-cert ~/wisecow-tls/tls.crt
```

| Exit code | Meaning |
|---|---|
| 0 | UP, final HTTP status in the 2xx range |
| 1 | DOWN, unsuccessful response or request failure |
| 2 | Invalid command-line arguments |

### Run automated tests

```bash
python3 -m unittest discover -s tests -v
```

The [test suite](tests/test_scripts.py) covers HTTP 200, 404 and 500, URL validation, log totals, missing files, page counts and client counts. It starts a temporary local HTTP server for endpoint tests.

## License and attribution

Adapted from [nyrahul/wisecow](https://github.com/nyrahul/wisecow) under the [Apache License 2.0](LICENSE). Changes include connection handling, HTTP responses, container packaging, Kubernetes resources and automation.
