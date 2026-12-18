import json
import logging
import sys

import pytest
from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import logs, main

client = TestClient(main.app)


@pytest.fixture(scope="module")
def exporter():
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    # OpenTelemetry ignores a second provider, so fail loudly if another test won.
    assert trace.get_tracer_provider() is provider
    return exporter


@pytest.fixture
def server_spans(exporter):
    exporter.clear()
    return lambda: [
        s for s in exporter.get_finished_spans() if s.kind is trace.SpanKind.SERVER
    ]


def test_request_creates_server_span(server_spans):
    client.get("/items/9999")
    [span] = server_spans()
    assert span.name == "GET /items/{item_id}"
    assert span.attributes["http.response.status_code"] == 404


@pytest.mark.parametrize("path", sorted(logs.PROBE_PATHS))
def test_probes_are_not_traced(server_spans, path):
    client.get(path)
    assert server_spans() == []


def test_logs_carry_the_request_trace_id(server_spans, capsys, monkeypatch):
    [handler] = [
        h for h in logging.getLogger().handlers if isinstance(h.formatter, logs.JsonFormatter)
    ]
    monkeypatch.setattr(handler, "stream", sys.stdout)
    client.post("/items", json={"name": "pen"})
    [span] = server_spans()
    entries = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    ours = [e for e in entries if e["logger"].startswith("app.")]
    assert [e["message"] for e in ours] == ["item created", "request"]
    assert {e["trace_id"] for e in ours} == {trace.format_trace_id(span.context.trace_id)}
