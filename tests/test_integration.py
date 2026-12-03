import os
from time import monotonic, sleep
from uuid import uuid4

import pytest
import requests

BASE = os.environ.get("INTEGRATION_API")
pytestmark = pytest.mark.skipif(not BASE, reason="Set INTEGRATION_API and start test Compose stack")


def call(method, path, expected=200, **kwargs):
    response = requests.request(method, BASE + path, timeout=5, **kwargs)
    assert response.status_code == expected, response.text
    return response.json() if response.content else None


def register(path, interval=86400):
    suffix = "?" if "?" not in path else "&"
    payload = {"url": f"http://mock:8080{path}{suffix}case={uuid4()}", "interval_seconds": interval}
    site = call("POST", "/websites", 201, json=payload)
    return site["id"], payload


def wait_for(get_value, predicate):
    end = monotonic() + 25
    while monotonic() < end:
        value = get_value()
        if predicate(value):
            return value
        sleep(.2)
    pytest.fail(f"Timed out: {value!r}")


def test_registration_and_history():
    assert call("GET", "/health") == {"status": "ok"}
    call("POST", "/websites", 422, json={"url": "file:///etc/passwd"})
    call("POST", "/websites", 422, json={"url": "http://127.0.0.1"})
    site, payload = register("/ok")
    call("POST", "/websites", 409, json=payload)
    assert call("GET", f"/websites/{site}")["url"] == payload["url"]
    assert any(item["id"] == site for item in call("GET", "/websites?limit=500"))
    call("GET", f"/websites/{site}/latest", 404)
    for _ in range(2):
        job = call("POST", f"/websites/{site}/check", 202)["job_id"]
        state = wait_for(lambda: call("GET", f"/jobs/{job}"), lambda row: row["status"] == "completed")
        assert state["published_at"]
    history = call("GET", f"/websites/{site}/results")
    assert len(history) == 2
    assert all(row["status"] == "UP" and row["status_code"] == 200
               and row["response_time_ms"] > 0 for row in history)
    assert call("GET", f"/websites/{site}/latest") == history[0]
    call("DELETE", f"/websites/{site}", 204)
    call("POST", f"/websites/{site}/check", 409)


@pytest.mark.parametrize("path,status,code", [
    ("/missing", "HTTP_ERROR", 404), ("/error", "HTTP_ERROR", 500),
    ("/slow?delay=5", "DOWN", None),
])
def test_failure_results(path, status, code):
    site, _ = register(path)
    call("POST", f"/websites/{site}/check", 202)
    result = wait_for(lambda: call("GET", f"/websites/{site}/results"), bool)[0]
    assert (result["status"], result["status_code"]) == (status, code)
    assert result["error_message"]


def test_periodic():
    site, _ = register("/ok", 5)
    try:
        rows = wait_for(lambda: call("GET", f"/websites/{site}/results"), lambda rows: len(rows) >= 2)
        assert all(row["status"] == "UP" for row in rows)
    finally:
        call("DELETE", f"/websites/{site}", 204)
