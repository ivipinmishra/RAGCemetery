"""Transparent, configurable knowledge health score (application-defined indicator)."""
from __future__ import annotations

WEIGHTS = {
    "freshness": 0.20,
    "retrieval": 0.25,
    "consistency": 0.20,
    "index": 0.15,
    "uniqueness": 0.10,
    "metadata": 0.10,
}
LABELS = {
    "freshness": "Content freshness",
    "retrieval": "Retrieval quality",
    "consistency": "Knowledge consistency",
    "index": "Index integrity",
    "uniqueness": "Content uniqueness",
    "metadata": "Metadata completeness",
}
DISCLAIMER = ("Application-defined diagnostic indicator, not an industry-standard metric. "
              "Dimensions without data are excluded and weights are renormalised; see coverage.")


def band(score: float) -> str:
    if score >= 90:
        return "Alive"
    if score >= 75:
        return "Haunted"
    if score >= 50:
        return "Zombie"
    if score >= 25:
        return "Dying"
    return "Dead"


def compute(dim_scores: dict, weights: dict | None = None) -> dict:
    w = weights or WEIGHTS
    avail = {k: v for k, v in dim_scores.items() if v is not None and k in w}
    wsum = sum(w[k] for k in avail)
    overall = sum(w[k] * v for k, v in avail.items()) / wsum if wsum else None
    dims = []
    for k in w:
        v = dim_scores.get(k)
        eff = w[k] / wsum if (wsum and k in avail) else 0.0
        dims.append({"key": k, "label": LABELS[k], "weight": w[k], "effective_weight": round(eff, 4),
                     "score": None if v is None else round(v, 2),
                     "contribution": None if v is None else round(eff * v, 2),
                     "available": v is not None})
    return {
        "overall": None if overall is None else round(overall, 1),
        "band": None if overall is None else band(overall),
        "coverage": round(wsum / sum(w.values()), 4),
        "dimensions": dims,
        "method": "overall = sum(weight_i * score_i) / sum(weight_i over available dimensions)",
        "disclaimer": DISCLAIMER,
    }


def retrieval_dimension(evaluation: dict | None) -> float | None:
    """Heuristic composite of deterministic metrics: mean(Recall@K, MRR, nDCG@K) * 100."""
    if not evaluation:
        return None
    m = evaluation["metrics"]
    return 100 * (m["recall@k"] + m["mrr"] + m["ndcg@k"]) / 3
