"""Items API: small FastAPI service (kept under 150 lines)."""
import itertools
import logging

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import Counter, Gauge
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field

from app.logs import PROBE_PATHS, configure_logging, log_requests

configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Items API",
    version="0.1.0",
    # Traces only: Prometheus covers metrics and stdout covers logs. Spans are
    # exported when the OTEL_* variables are set (see docker-compose.yml).
    telemetry={
        "metrics": False,
        "logs": False,
        "exclude": lambda scope: scope["path"] in PROBE_PATHS,
    },
)
app.middleware("http")(log_requests)

ITEMS_CREATED = Counter("items_created_total", "Items created since start")
ITEMS_STORED = Gauge("items_stored", "Items currently stored")

# Exposes request count, latency histogram and in-flight gauge on /metrics.
Instrumentator(
    excluded_handlers=["/metrics"], should_instrument_requests_inprogress=True
).instrument(
    app,
    # The default starts at 100 ms, far above normal latency, which skews p95.
    latency_lowr_buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1),
).expose(app, include_in_schema=False)


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)


class Item(ItemIn):
    id: int


_items: dict[int, Item] = {}
_ids = itertools.count(1)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/items", response_model=list[Item])
def list_items() -> list[Item]:
    return list(_items.values())


@app.post("/items", response_model=Item, status_code=201)
def create_item(payload: ItemIn) -> Item:
    item = Item(id=next(_ids), **payload.model_dump())
    _items[item.id] = item
    ITEMS_CREATED.inc()
    ITEMS_STORED.set(len(_items))
    logger.info("item created", extra={"item_id": item.id})
    return item


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int) -> Item:
    if item_id not in _items:
        raise HTTPException(status_code=404, detail="Item not found")
    return _items[item_id]


@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int) -> Response:
    if _items.pop(item_id, None) is None:
        raise HTTPException(status_code=404, detail="Item not found")
    ITEMS_STORED.set(len(_items))
    logger.info("item deleted", extra={"item_id": item_id})
    return Response(status_code=204)
