import pytest
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def clean_state():
    main._items.clear()
    yield
    main._items.clear()


def make(name="pen", description="blue"):
    return client.post("/items", json={"name": name, "description": description})


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_create_and_get_item():
    created = make().json()
    assert created["name"] == "pen"
    r = client.get(f"/items/{created['id']}")
    assert r.status_code == 200
    assert r.json() == created


def test_list_items():
    make("a")
    make("b")
    r = client.get("/items")
    assert r.status_code == 200
    assert [i["name"] for i in r.json()] == ["a", "b"]


def test_delete_item():
    item_id = make().json()["id"]
    assert client.delete(f"/items/{item_id}").status_code == 204
    assert client.get(f"/items/{item_id}").status_code == 404


def test_get_missing_item_404():
    assert client.get("/items/9999").status_code == 404


def test_delete_missing_item_404():
    assert client.delete("/items/9999").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [{}, {"name": ""}, {"name": "x" * 101}, {"name": "ok", "description": "d" * 501}],
)
def test_validation_422(payload):
    assert client.post("/items", json=payload).status_code == 422


def test_metrics_exposed():
    make()
    body = client.get("/metrics").text
    assert "items_created_total" in body
    assert "http_requests_total" in body
    assert "http_requests_inprogress" in body


def test_latency_buckets_resolve_fast_requests():
    client.get("/items")
    assert 'handler="/items",le="0.005"' in client.get("/metrics").text
