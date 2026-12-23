# DevOps Project – Items API

[![CI](https://github.com/ChakerBelhadjAmor/devops-items-api/actions/workflows/ci.yml/badge.svg)](https://github.com/ChakerBelhadjAmor/devops-items-api/actions/workflows/ci.yml)

Small REST API taken end-to-end through a GitHub workflow, CI/CD, Docker,
Kubernetes, observability and security scanning.

## Stack

| Area | Tool |
|---|---|
| API | Python 3.12, FastAPI, Pydantic |
| Quality | ruff, pytest, pytest-cov |
| Container | Docker (multi-stage, non-root), Docker Compose |
| Orchestration | Kubernetes manifests, tested on kind |
| Metrics | prometheus-fastapi-instrumentator, Prometheus, Grafana |
| Logs | JSON lines on stdout, linked to traces by `trace_id` |
| Tracing | OpenTelemetry (built into FastAPI), Jaeger |

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/metrics` | Prometheus metrics |
| GET | `/items` | List items |
| POST | `/items` | Create an item (`name` 1-100 chars, optional `description`) |
| GET | `/items/{id}` | Fetch one item (404 if missing) |
| DELETE | `/items/{id}` | Delete an item (204, or 404 if missing) |

Interactive docs: <http://localhost:8000/docs>.

## Run locally

```bash
make venv     # create .venv and install dev dependencies
make run      # API on http://localhost:8000
make lint     # ruff
make test     # pytest with coverage (fails below 80%)
make lines    # checks all backend code in app/ stays under 150 lines
```

## Run with Docker

```bash
make build TAG=dev
docker run --rm -p 8000:8000 local/devops-api:dev
```

Set `DOCKERHUB_USER` to tag the image for your Docker Hub account (default
`local`); it applies to `make build` and Compose.

The image is multi-stage, based on `python:3.12-slim`, runs as a non-root user
(UID 10001) and defines a `HEALTHCHECK` against `/health`.

## Run the full stack with Docker Compose

```bash
make up       # docker compose up -d --build
make down
```

| Service | URL | Notes |
|---|---|---|
| API | <http://localhost:8000> | `/docs`, `/metrics` |
| Prometheus | <http://localhost:9090> | scrapes `api:8000/metrics` every 15 s |
| Grafana | <http://localhost:3000> | `admin` / `admin` (local demo only), dashboard "Items API" |
| Jaeger | <http://localhost:16686> | service `items-api`, OTLP on 4317/4318 |

## Deploy to Kubernetes (kind)

Manifests are in `k8s/`: a namespace, a deployment with two replicas, and a
ClusterIP service. Requires Docker, [kind](https://kind.sigs.k8s.io/) and kubectl.

```bash
kind create cluster --name devops
docker build -t local/devops-api:dev .
kind load docker-image local/devops-api:dev --name devops
kubectl apply -k k8s/
kubectl -n items-api rollout status deployment/items-api
kubectl -n items-api port-forward svc/items-api 8000:8000   # then use localhost:8000
```

To clean up, run `kubectl delete -k k8s/`, or `kind delete cluster --name devops`
to remove the whole cluster.

| Manifest | What it sets |
|---|---|
| `namespace.yaml` | Namespace `items-api`, with Pod Security `restricted` enforced |
| `deployment.yaml` | 2 replicas, rolling updates with no unavailable replica, startup, readiness and liveness probes on `/health`, CPU and memory requests and limits |
| `service.yaml` | ClusterIP service on port 8000 |
| `kustomization.yaml` | Applies the files in order with `kubectl apply -k` |

Each pod runs as UID 10001 with a read-only root filesystem (only `/tmp` is
writable), no Linux capabilities, no privilege escalation, the `RuntimeDefault`
seccomp profile and no service account token.

Notes:

- Items are stored in memory, so each pod has its own list. `port-forward` keeps
  you on one pod, but traffic through the service inside the cluster can reach
  either pod. A shared database would be needed for a consistent view.
- `imagePullPolicy: IfNotPresent` uses the image loaded with `kind load`. To run
  an image from a registry instead:
  `kubectl -n items-api set image deployment/items-api api=USER/devops-api:TAG`.
- Prometheus, Grafana and Jaeger are not deployed to the cluster; they run with
  Compose.

## Observability

**Logs** are JSON, one object per line, with one line per request plus item
creation and deletion. Set `LOG_LEVEL` to change verbosity (default `INFO`).

```json
{"timestamp": "2026-12-17T18:00:00+00:00", "level": "INFO", "logger": "app.logs", "message": "request", "trace_id": "...", "span_id": "...", "method": "GET", "path": "/items", "status": 200, "duration_ms": 1.84}
```

**Traces** are exported over OTLP/HTTP when these variables are set. Compose sets
them; without them the API runs normally and log lines have no `trace_id`.

| Variable | Value in Compose |
|---|---|
| `FASTAPI_OTEL_AUTO_CONFIGURE` | `true` |
| `OTEL_SERVICE_NAME` | `items-api` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://jaeger:4318` |

To go from a log line to its trace, paste the `trace_id` into the Jaeger search
box, or query the Jaeger datasource in Grafana (Explore):

```bash
docker compose logs --no-log-prefix api | grep '"message": "request"' | tail -1
```

`/health` and `/metrics` are left out of request logs and traces.

Notes:

- Tracing uses FastAPI's built-in `telemetry=` option (see `app/main.py`), so it
  depends on the pinned `fastapi` version. Check it after bumping FastAPI.
- If the API starts before Jaeger is ready, it logs a few OTLP export warnings.
  They are harmless and stop once Jaeger is up.
- Prometheus latency buckets start at 5 ms (the library default starts at
  100 ms), which keeps the p95 panel meaningful for fast requests.

## API examples

```bash
curl -s -X POST localhost:8000/items -H 'content-type: application/json' \
  -d '{"name":"pen","description":"blue"}'
curl -s localhost:8000/items
curl -s -X DELETE localhost:8000/items/1 -o /dev/null -w '%{http_code}\n'
```

Data is held in memory, so it resets whenever the container restarts.

## Security scanning

| Scan | Tool | Runs on | Output |
|---|---|---|---|
| SAST | CodeQL (`security-extended`) | PRs, push to `main`, weekly | `codeql-sarif` artifact |
| SAST | Bandit | PRs | job log |
| DAST | OWASP ZAP API scan of `/openapi.json` | PRs | `zap-report` artifact (HTML and JSON) |
| Secrets | gitleaks | PRs | job log |
| Image | Trivy (report only) | PRs | job log |

CodeQL results are kept as an artifact because GitHub code scanning is not
available on this private repository. ZAP runs report-only (`-I`): warnings do
not fail the job.

### Findings

CodeQL and Bandit reported no findings. ZAP, before and after:

| Finding | Risk | Before | After |
|---|---|---|---|
| `X-Content-Type-Options` header missing (10021) | Low | reported | fixed |
| `Cross-Origin-Resource-Policy` header missing (90004) | Low | reported | fixed |
| Storable and cacheable content (10049) | Info | reported | fixed with `Cache-Control: no-store` |
| Non-storable content (10049) | Info | reported | expected, follows from `no-store` |
| Client error response codes (100000) | Info | reported | expected: ZAP probes paths that do not exist |

The headers are set by uvicorn `--header` flags in the `Dockerfile`, so they
apply to the container image but not to `make run`. The DAST workflow checks
that they are present.

## Continuous deployment

`.github/workflows/cd.yml` runs on every push to `main`, or manually from the
Actions tab:

1. Builds the image and pushes it to Docker Hub as `devops-api:sha-<commit>` and
   `devops-api:latest`.
2. Creates a temporary kind cluster in the runner, deploys the pushed image with
   the manifests in `k8s/` and waits for the rollout.
3. Runs `scripts/smoke.sh` against the deployed API.
4. Runs a ZAP API scan (report only) and keeps the `zap-report-cd` artifact.

The cluster is removed with the runner, so nothing stays deployed afterwards.

It needs two repository settings (Settings > Secrets and variables > Actions):

| Setting | Type | Value |
|---|---|---|
| `DOCKERHUB_USER` | Variable | Docker Hub username |
| `DOCKERHUB_TOKEN` | Secret | Docker Hub access token with read and write access |

To run the same smoke test against a local API:

```bash
make smoke                              # http://localhost:8000
make smoke URL=http://localhost:8080
```
