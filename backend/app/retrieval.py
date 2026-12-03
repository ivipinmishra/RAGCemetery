"""Local vector search over embedded, searchable chunks."""
from __future__ import annotations

import time

from .kb import KB
from .text import build_idf, cosine, tokenize, vectorize


def _index(kb: KB):
    cached = kb._cache.get("index")
    if cached:
        return cached
    chunks = kb.searchable_chunks()
    toks = [tokenize(c.text) for c in chunks]
    idf, default = build_idf(toks)
    vecs = [vectorize(t, idf, default) for t in toks]
    kb._cache["index"] = (chunks, idf, default, vecs)
    return kb._cache["index"]


def search(kb: KB, query: str, top_k: int = 20) -> dict:
    t0 = time.perf_counter()
    chunks, idf, default, vecs = _index(kb)
    q = vectorize(tokenize(query), idf, default)
    scored = sorted(((cosine(q, v), c) for v, c in zip(vecs, chunks)),
                    key=lambda x: (-x[0], x[1].id))[:top_k]
    results = []
    for rank, (score, c) in enumerate(scored, 1):
        d = kb.docs.get(c.doc_id)
        results.append({
            "rank": rank, "chunk_id": c.id, "doc_id": c.doc_id,
            "doc_title": d.title if d else None,
            "source_exists": d is not None,
            "score": round(score, 4), "text": c.text,
        })
    latency = (time.perf_counter() - t0) * 1000
    return {"query": query, "latency_ms": round(latency, 3), "results": results,
            "answer": None,
            "answer_note": "No LLM provider configured; retrieval only. Groundedness is not evaluated."}


def ranked_docs(results: list[dict]) -> list[str]:
    seen, out = set(), []
    for r in results:
        if r["doc_id"] not in seen:
            seen.add(r["doc_id"])
            out.append(r["doc_id"])
    return out
