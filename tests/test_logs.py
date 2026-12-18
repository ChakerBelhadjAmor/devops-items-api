import json
import logging
import sys

import pytest
from fastapi.testclient import TestClient

from app import logs, main

client = TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture
def request_logs(caplog):
    caplog.set_level(logging.INFO, logger="app.logs")
    return lambda: [r for r in caplog.records if r.name == "app.logs"]


def render(**attrs):
    record = logging.makeLogRecord({"name": "test", "levelname": "INFO", "msg": "hi", **attrs})
    return json.loads(logs.JsonFormatter().format(record))


def test_formatter_outputs_core_fields():
    entry = render(msg="hello %s", args=("world",))
    assert entry.pop("timestamp").endswith("+00:00")
    assert entry == {"level": "INFO", "logger": "test", "message": "hello world"}


def test_formatter_keeps_extra_fields():
    assert render(item_id=7)["item_id"] == 7


def test_extras_cannot_overwrite_core_fields():
    entry = render(msg="real", level="spoofed", logger="spoofed", timestamp="spoofed")
    assert entry["message"] == "real"
    assert (entry["level"], entry["logger"]) == ("INFO", "test")
    assert entry["timestamp"] != "spoofed"


def test_formatter_keeps_exception_on_one_line():
    try:
        raise ValueError("boom")
    except ValueError:
        line = logs.JsonFormatter().format(logging.makeLogRecord({"exc_info": sys.exc_info()}))
    assert "\n" not in line
    assert "ValueError: boom" in json.loads(line)["exception"]


def test_request_is_logged(request_logs):
    client.get("/items/9999")
    [record] = request_logs()
    assert (record.method, record.path, record.status) == ("GET", "/items/9999", 404)
    assert record.duration_ms >= 0


@pytest.mark.parametrize("path", sorted(logs.PROBE_PATHS))
def test_probes_are_not_logged(request_logs, path):
    assert client.get(path).status_code == 200
    assert request_logs() == []


def test_unhandled_error_is_logged_with_traceback(request_logs, monkeypatch):
    monkeypatch.setattr(main, "_items", None)
    assert client.get("/items").status_code == 500
    [record] = request_logs()
    assert (record.levelname, record.status) == ("ERROR", 500)
    assert record.exc_info
