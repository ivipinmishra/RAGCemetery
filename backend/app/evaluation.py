"""Retrieval benchmark metrics (all deterministic except latency, which is measured)."""
from __future__ import annotations

import math

from .kb import KB
from .retrieval import ranked_docs, search

METRIC_TYPES = {
    "recall@k": "deterministic",
    "precision@k": "deterministic",
    "mrr": "deterministic",
    "ndcg@k": "deterministic",
    "avg_latency_ms": "measured (varies per run)",
}


def question_metrics(ranked: list[str], relevant: list[str], k: int) -> dict:
    top = ranked[:k]
    rel = set(relevant)
    hits = [1 if d in rel else 0 for d in top]
    recall = sum(hits) / len(rel) if rel else 0.0
    precision = sum(hits) / k
    rr = 0.0
    for i, h in enumerate(hits, 1):
        if h:
            rr = 1.0 / i
            break
    dcg = sum(h / math.log2(i + 1) for i, h in enumerate(hits, 1))
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(len(rel), k) + 1))
    ndcg = dcg / ideal if ideal else 0.0
    return {"recall": recall, "precision": precision, "rr": rr, "ndcg": ndcg}


def evaluate(kb: KB, k: int | None = None) -> dict | None:
    """Run the benchmark. Returns None when there are no benchmark questions."""
    k = k or kb.settings["k"]
    if not kb.questions:
        return None
    per, lat = [], []
    for q in kb.questions:
        res = search(kb, q["question"])
        lat.append(res["latency_ms"])
        ranked = ranked_docs(res["results"])
        m = question_metrics(ranked, q["relevant"], k)
        per.append({"id": q["id"], "question": q["question"], "relevant": q["relevant"],
                    "retrieved": ranked[:k], **{key: round(v, 4) for key, v in m.items()}})
    n = len(per)
    metrics = {
        "recall@k": round(sum(p["recall"] for p in per) / n, 4),
        "precision@k": round(sum(p["precision"] for p in per) / n, 4),
        "mrr": round(sum(p["rr"] for p in per) / n, 4),
        "ndcg@k": round(sum(p["ndcg"] for p in per) / n, 4),
        "avg_latency_ms": round(sum(lat) / n, 3),
    }
    ev = {"k": k, "questions": n, "metrics": metrics, "metric_types": METRIC_TYPES,
          "per_question": per, "kb_version": kb.version}
    kb.last_evaluation = ev
    kb.log("evaluation.run", {"k": k, "questions": n, **{m: v for m, v in metrics.items()}})
    return ev
