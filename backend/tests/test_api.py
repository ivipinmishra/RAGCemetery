import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from app import server


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_health_and_index_page(base):
    assert call(base, "GET", "/api/health")[1]["status"] == "ok"
    with urllib.request.urlopen(base + "/") as r:
        assert b"RAG Cemetery" in r.read()


def test_demo_flow_over_http(base):
    s, run = call(base, "POST", "/api/demo/run")
    assert s == 200 and run["baseline"]["metrics"] and run["plan"]
    s, pv = call(base, "POST", "/api/remediation/preview", {})
    assert s == 200 and pv["dry_run"]
    s, err = call(base, "POST", "/api/remediation/execute", {})
    assert s == 403 and err["code"] == "approval_required"
    s, ex = call(base, "POST", "/api/remediation/execute", {"approved": True})
    assert s == 200 and ex["after"]["metrics"]["recall@k"] > ex["before"]["metrics"]["recall@k"]
    s, ev = call(base, "GET", "/api/audit/events")
    assert any(e["type"] == "remediation.completed" for e in ev["events"])
    call(base, "POST", "/api/demo/reset")


def test_structured_errors(base):
    assert call(base, "GET", "/api/documents/nope")[0] == 404
    s, e = call(base, "POST", "/api/retrieval/search", {"query": ""})
    assert s == 422 and e["code"] == "invalid_query"
    s, e = call(base, "POST", "/api/documents/upload", {"filename": "x.exe", "content": "a"})
    assert s == 415 and "detail" in e and "code" in e
    s, e = call(base, "GET", "/api/unknown")
    assert s == 404


def test_search_and_document_detail(base):
    call(base, "POST", "/api/demo/reset")
    s, r = call(base, "POST", "/api/retrieval/search", {"query": "password length"})
    assert s == 200 and r["results"] and r["latency_ms"] >= 0
    s, d = call(base, "GET", "/api/documents/refund-policy-v1")
    assert d["status"] == "zombie" and d["issues"]
    s, lst = call(base, "GET", "/api/documents?status=dead")
    assert [x["id"] for x in lst["documents"]] == ["prod-legacy-sdk"]


def test_upload_over_http(base):
    call(base, "POST", "/api/demo/reset")
    s, d = call(base, "POST", "/api/documents/upload",
                {"filename": "notes.md", "content": "Moonlit notes about nothing in particular, long enough to chunk."})
    assert s == 201 and d["id"] == "notes"
    call(base, "POST", "/api/demo/reset")
