"""Glue: snapshots (scan + evaluation + score) and dashboard payload."""
from __future__ import annotations

from . import analysis, scoring
from .evaluation import evaluate
from .kb import KB


def current_score(kb: KB) -> dict:
    sc = analysis.scan(kb)
    dims = dict(sc["dimensions"])
    dims["retrieval"] = scoring.retrieval_dimension(kb.last_evaluation)
    out = scoring.compute(dims)
    out["evaluation_stale"] = bool(kb.last_evaluation and kb.last_evaluation["kb_version"] != kb.version)
    return out


def record_history(kb: KB, label: str) -> None:
    s = current_score(kb)
    kb.history.append({"label": label, "score": s["overall"], "band": s["band"],
                       "coverage": s["coverage"], "version": kb.version})


def snapshot(kb: KB, run_eval: bool = True) -> dict:
    if run_eval:
        evaluate(kb)
    sc = analysis.scan(kb)
    s = current_score(kb)
    ev = kb.last_evaluation
    return {
        "score": s["overall"], "band": s["band"], "coverage": s["coverage"],
        "dimensions": {d["key"]: d["score"] for d in s["dimensions"]},
        "metrics": ev["metrics"] if ev else None,
        "status_counts": sc["status_counts"],
        "issues": len(sc["issues"]),
        "critical_or_high": sum(1 for i in sc["issues"] if i["severity"] in ("critical", "high")),
        "contradictions": len(sc["contradictions"]),
        "orphan_chunks": sc["orphan_chunks"],
        "missing_embeddings": len(sc["index"]["missing_embeddings"]),
        "documents": sc["documents"],
    }


def dashboard(kb: KB) -> dict:
    sc = analysis.scan(kb)
    s = current_score(kb)
    ev = kb.last_evaluation
    return {
        "score": s,
        "totals": {
            "documents": sc["documents"], "archived": sc["archived"], "quarantined": sc["quarantined"],
            "chunks": sc["index"]["total_chunks"],
            "healthy": sc["status_counts"]["alive"],
            "stale": len(sc["stale_ids"]), "dead": len(sc["dead_ids"]),
            "duplicates": len(sc["redundant_ids"]), "contradictions": len(sc["contradictions"]),
            "orphan_chunks": sc["orphan_chunks"],
            "open_critical_issues": sum(1 for i in sc["issues"] if i["severity"] in ("critical", "high")),
            "open_issues": len(sc["issues"]),
        },
        "status_counts": sc["status_counts"],
        "retrieval": ev["metrics"] if ev else None,
        "retrieval_k": ev["k"] if ev else None,
        "history": kb.history,
    }
