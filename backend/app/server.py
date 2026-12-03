"""Dependency-free HTTP server exposing the REST API and serving the prototype UI.

Run:  python -m app.server   (from backend/)   ->  http://localhost:8000
"""
from __future__ import annotations

import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import analysis, health, remediation, retrieval, scoring
from .evaluation import evaluate
from .kb import KB_INSTANCE as kb
from .security import MAX_UPLOAD_BYTES, ValidationError

LOCK = threading.RLock()
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
DOC_RE = re.compile(r"^/api/documents/([^/]+)$")


def doc_view(doc_id: str, full: bool = False) -> dict:
    d = kb.docs.get(doc_id)
    if not d:
        raise ValidationError(f"Document '{doc_id}' not found", "not_found", 404)
    sc = analysis.scan(kb)
    out = {
        "id": d.id, "title": d.title, "category": d.category, "state": d.state,
        "status": sc["status"].get(d.id, d.state), "health": sc["doc_scores"].get(d.id),
        "last_modified": d.last_modified, "owner": d.owner, "department": d.department,
        "source_status": d.source_status, "origin": d.origin, "links": d.links,
        "issues": [i for i in sc["issues"] if i["doc_id"] == d.id],
        "chunks": [{"id": c.id, "embedded": c.embedded, "chars": len(c.text)} for c in kb.doc_chunks(d.id)],
        "available_actions": [i for i in remediation.build_plan(kb) if i["target"] == d.id],
    }
    if full:
        out["content"] = d.content  # untrusted data: clients must render as text only
    return out


def list_documents(q: dict) -> dict:
    sc = analysis.scan(kb)
    text = (q.get("q", [""])[0]).lower()
    status = q.get("status", [""])[0]
    sev = q.get("severity", [""])[0]
    rows = []
    for d in kb.docs.values():
        st = sc["status"].get(d.id, d.state)
        issues = [i for i in sc["issues"] if i["doc_id"] == d.id]
        if status and st != status:
            continue
        if sev and not any(i["severity"] == sev for i in issues):
            continue
        if text and text not in d.id.lower() and text not in d.title.lower() and text not in d.category:
            continue
        rows.append({"id": d.id, "title": d.title, "category": d.category, "state": d.state,
                     "status": st, "health": sc["doc_scores"].get(d.id),
                     "last_modified": d.last_modified, "issue_count": len(issues)})
    orphans = [{"id": o["chunk_id"], "title": f"Orphan of {o['missing_doc_id']}", "category": "chunk",
                "state": "active", "status": "lost_soul", "health": 0, "last_modified": "",
                "issue_count": 1, "is_chunk": True}
               for o in sc["index"]["orphan_chunks"]
               if not status or status == "lost_soul"] if not text and not sev else []
    return {"documents": rows + orphans, "total": len(rows) + len(orphans)}


def get(path: str, q: dict):
    if path == "/api/health":
        return {"status": "ok", "documents": len(kb.docs), "mode": "prototype (stdlib, in-memory)"}
    if path == "/api/dashboard":
        return health.dashboard(kb)
    if path == "/api/documents":
        return list_documents(q)
    m = DOC_RE.match(path)
    if m:
        return doc_view(m.group(1), full=True)
    if path == "/api/issues":
        sev = q.get("severity", [""])[0]
        items = analysis.scan(kb)["issues"]
        return {"issues": [i for i in items if not sev or i["severity"] == sev]}
    if path == "/api/duplicates":
        return {"clusters": analysis.scan(kb)["duplicates"], "threshold": kb.settings["dup_threshold"],
                "note": "Nothing is deleted automatically. Canonical is a suggestion."}
    if path == "/api/contradictions":
        return {"contradictions": analysis.scan(kb)["contradictions"],
                "note": "Heuristic findings; unverified until a human confirms them."}
    if path == "/api/evaluation/results":
        return {"evaluation": kb.last_evaluation, "stale": bool(
            kb.last_evaluation and kb.last_evaluation["kb_version"] != kb.version)}
    if path == "/api/index/health":
        return analysis.scan(kb)["index"]
    if path == "/api/score":
        return health.current_score(kb)
    if path == "/api/audit/events":
        return {"events": list(reversed(kb.audit_log))}
    if path == "/api/settings":
        return {"settings": kb.settings, "weights": scoring.WEIGHTS, "max_upload_bytes": MAX_UPLOAD_BYTES}
    if path == "/api/remediation/plan":
        return {"items": remediation.build_plan(kb)}
    if path == "/api/remediation/last":
        return {"result": kb.last_remediation}
    raise ValidationError("Not found", "not_found", 404)


def post(path: str, body: dict):
    if path == "/api/documents/upload":
        doc = kb.ingest_upload(str(body.get("filename", "")), str(body.get("content", "")),
                               str(body.get("owner", "")), str(body.get("department", "")))
        return doc_view(doc.id), 201
    if path == "/api/scans":
        sc = analysis.scan(kb)
        kb.log("scan.completed", {"documents": sc["documents"], "issues": len(sc["issues"]),
                                  "status_counts": sc["status_counts"]})
        return {"issues": len(sc["issues"]), "status_counts": sc["status_counts"],
                "score": health.current_score(kb)}, 201
    if path == "/api/retrieval/search":
        query = str(body.get("query", "")).strip()
        if not query or len(query) > 1000:
            raise ValidationError("query must be 1-1000 characters", "invalid_query", 422)
        res = retrieval.search(kb, query, int(body.get("top_k", 10)))
        kb.log("retrieval.search", {"query": query, "latency_ms": res["latency_ms"]})
        return res
    if path == "/api/evaluation/run":
        ev = evaluate(kb, body.get("k"))
        if ev is None:
            raise ValidationError("No benchmark questions available", "no_benchmark", 422)
        health.record_history(kb, "evaluation")
        return ev
    if path == "/api/remediation/preview":
        return remediation.preview(kb, body.get("items"))
    if path == "/api/remediation/execute":
        return remediation.execute(kb, body.get("items"), body.get("approved") is True)
    if path == "/api/settings":
        for key in ("stale_days", "dup_threshold", "k"):
            if key in body:
                v = body[key]
                if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
                    raise ValidationError(f"{key} must be a positive number", "invalid_setting", 422)
                kb.settings[key] = v
        kb.touch()
        kb.log("settings.changed", dict(kb.settings))
        return {"settings": kb.settings}
    if path == "/api/demo/reset":
        kb.reset()
        return {"status": "reset", "documents": len(kb.docs)}
    if path == "/api/demo/run":
        kb.reset()
        snap = health.snapshot(kb)
        health.record_history(kb, "baseline")
        kb.log("demo.baseline", {"score": snap["score"], "metrics": snap["metrics"]})
        return {"baseline": snap, "plan": remediation.build_plan(kb),
                "note": "Baseline measured. Review the plan, then approve execution."}
    raise ValidationError("Not found", "not_found", 404)


class Handler(BaseHTTPRequestHandler):
    server_version = "RAGCemetery/0.1"

    def _send(self, status: int, payload, ctype="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(data)

    def _run(self, fn):
        try:
            with LOCK:
                out = fn()
            status = 200
            if isinstance(out, tuple):
                out, status = out
            self._send(status, out)
        except ValidationError as e:
            self._send(e.status, {"detail": e.detail, "code": e.code})
        except json.JSONDecodeError:
            self._send(400, {"detail": "Body must be valid JSON", "code": "invalid_json"})
        except Exception:  # never leak internals
            self._send(500, {"detail": "Internal error", "code": "internal_error"})

    def do_GET(self):
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            return self._run(lambda: get(u.path, parse_qs(u.query)))
        static = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/index.html": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "application/javascript; charset=utf-8"),
                  "/styles.css": ("styles.css", "text/css; charset=utf-8")}
        if u.path in static:
            name, ctype = static[u.path]
            return self._send(200, (FRONTEND / name).read_bytes(), ctype)
        self._send(404, {"detail": "Not found", "code": "not_found"})

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD_BYTES + 4096:
            return self._send(413, {"detail": "Request too large", "code": "file_too_large"})
        raw = self.rfile.read(n) if n else b"{}"

        def go():
            body = json.loads(raw or b"{}")
            if not isinstance(body, dict):
                raise ValidationError("Body must be a JSON object", "invalid_body")
            return post(u.path, body)
        self._run(go)

    def log_message(self, *a):  # quiet
        pass


def main():
    port = int(os.environ.get("PORT", "8000"))
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"RAG Cemetery prototype on http://127.0.0.1:{port}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
