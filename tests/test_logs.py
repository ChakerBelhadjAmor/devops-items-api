import json
import logging
import sys

from app import logs


def render(**attrs):
    record = logging.makeLogRecord({"name": "test", "levelname": "INFO", "msg": "hi", **attrs})
    return json.loads(logs.JsonFormatter().format(record))


def test_formatter_outputs_core_fields():
    entry = render(msg="hello %s", args=("world",))
    assert entry.pop("timestamp").endswith("+00:00")
    assert entry == {"level": "INFO", "logger": "test", "message": "hello world"}


def test_formatter_keeps_extra_fields():
    assert render(item_id=7)["item_id"] == 7


def test_formatter_keeps_exception_on_one_line():
    try:
        raise ValueError("boom")
    except ValueError:
        line = logs.JsonFormatter().format(logging.makeLogRecord({"exc_info": sys.exc_info()}))
    assert "\n" not in line
    assert "ValueError: boom" in json.loads(line)["exception"]
