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
docker run --rm -p 8000:8000 YOUR_DOCKERHUB_USER/devops-api:dev
```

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

## Roadmap

CI pipeline, Kubernetes manifests, SAST/DAST and the CD
workflow follow in later phases (see the issue board).
