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
| Tracing | Jaeger (wired into the API in a later phase) |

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
make lines    # checks app/main.py stays under 150 lines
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
| Jaeger | <http://localhost:16686> | OTLP on 4317/4318 |

## API examples

```bash
curl -s -X POST localhost:8000/items -H 'content-type: application/json' \
  -d '{"name":"pen","description":"blue"}'
curl -s localhost:8000/items
curl -s -X DELETE localhost:8000/items/1 -o /dev/null -w '%{http_code}\n'
```

Data is held in memory, so it resets whenever the container restarts.

## Roadmap

CI pipeline, Kubernetes manifests, logs and tracing, SAST/DAST and the CD
workflow follow in later phases (see the issue board).
