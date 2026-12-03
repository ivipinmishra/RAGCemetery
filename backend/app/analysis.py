"""Deterministic knowledge health analysis: freshness, metadata, links, duplicates,
potential contradictions, index integrity, and per-document status."""
from __future__ import annotations

import re
from datetime import date

from . import seed
from .kb import KB, content_hash
from .text import build_idf, cosine, tokenize, vectorize

SEVERITY_PENALTY = {"critical": 60, "high": 35, "medium": 20, "low": 8}
REQUIRED_META = ("owner", "department")
FACT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:business\s+)?(hours?|days?|characters?|dollars?|requests?|gb|percent)\b", re.I)


def parse_date(s: str) -> date | None:
    try:
        return date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def age_days(last_modified: str) -> int | None:
    d = parse_date(last_modified)
    return (date.fromisoformat(seed.REF_DATE) - d).days if d else None


def validate_metadata(doc) -> list[str]:
    """Return a list of problems with a document's metadata."""
    problems = [f"missing {f}" for f in REQUIRED_META if not getattr(doc, f)]
    if parse_date(doc.last_modified) is None:
        problems.append("invalid last_modified date")
    return problems


def is_dead(doc) -> bool:
    return doc.source_status in (404, 410) or not doc.content.strip()


# ------------------------------------------------------------------ duplicates
def find_duplicates(kb: KB, docs) -> list[dict]:
    docs = [d for d in docs if not is_dead(d)]
    parent = {d.id: d.id for d in docs}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pair_info: dict[tuple, tuple] = {}
    hashes: dict[str, list[str]] = {}
    for d in docs:
        hashes.setdefault(content_hash(d.content), []).append(d.id)
    for ids in hashes.values():
        for other in ids[1:]:
            parent[find(other)] = find(ids[0])
            pair_info[tuple(sorted((ids[0], other)))] = (1.0, "exact")

    toks = [tokenize(d.content) for d in docs]
    idf, default = build_idf(toks)
    vecs = [vectorize(t, idf, default) for t in toks]
    thr = kb.settings["dup_threshold"]
    for i in range(len(docs)):
        for j in range(i + 1, len(docs)):
            key = tuple(sorted((docs[i].id, docs[j].id)))
            if key in pair_info:
                continue
            s = cosine(vecs[i], vecs[j])
            # Same-looking text with different numbers is a version conflict, not a duplicate.
            if s >= thr and _doc_facts(docs[i]) == _doc_facts(docs[j]):
                parent[find(docs[i].id)] = find(docs[j].id)
                pair_info[key] = (round(s, 4), "semantic")

    groups: dict[str, list[str]] = {}
    for d in docs:
        groups.setdefault(find(d.id), []).append(d.id)
    clusters = []
    for members in groups.values():
        if len(members) < 2:
            continue
        pairs = [{"a": a, "b": b, "similarity": s, "kind": k}
                 for (a, b), (s, k) in pair_info.items() if a in members and b in members]
        canonical = pick_canonical(kb, members)
        clusters.append({
            "members": sorted(members), "canonical": canonical, "pairs": pairs,
            "kind": "exact" if all(p["kind"] == "exact" for p in pairs) else "semantic",
            "max_similarity": max(p["similarity"] for p in pairs),
        })
    return sorted(clusters, key=lambda c: c["members"])


def _doc_facts(doc) -> frozenset:
    return frozenset((u.lower().rstrip("s"), float(n)) for n, u in FACT_RE.findall(doc.content))


def pick_canonical(kb: KB, members: list[str]) -> str:
    """Suggest a canonical source: newest, then most complete metadata, then id.
    This is only a suggestion; nothing is deleted automatically."""
    def key(i):
        d = kb.docs[i]
        return (-(parse_date(d.last_modified) or date.min).toordinal(),
                len(validate_metadata(d)), i)
    return sorted(members, key=key)[0]


# ------------------------------------------------------------ contradictions
def _sentences(text: str) -> list[str]:
    out = []
    for line in text.split("\n"):
        out += [s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip()]
    return out


def _facts(sentence: str) -> dict[str, set]:
    facts: dict[str, set] = {}
    for num, unit in FACT_RE.findall(sentence):
        u = unit.lower().rstrip("s")
        facts.setdefault(u, set()).add(float(num))
    return facts


IMPACT = [
    (("refund", "money"), "Customers may be given wrong refund terms; financial and trust risk."),
    (("password", "authentication", "incident"), "Security compliance risk if staff follow the wrong rule."),
    (("hotel", "flight", "travel", "expense"), "Employees may book or claim against the wrong limits."),
    (("response", "support", "ticket"), "Support commitments may be misquoted to customers."),
    (("api", "gateway", "request"), "Developers may build against the wrong limits."),
]


def _impact(sa: str, sb: str) -> str:
    t = (sa + " " + sb).lower()
    for keys, msg in IMPACT:
        if any(k in t for k in keys):
            return msg
    return "Staff or customers may receive inconsistent guidance."


def find_contradictions(kb: KB, docs) -> list[dict]:
    """Potential contradictions: semantically near-identical statements whose numeric
    values differ. Statements that differ in scope words are skipped (applicability
    differences), and gaps in document dates are surfaced as 'likely superseded'."""
    docs = [d for d in docs if not is_dead(d)]
    items = []
    for d in docs:
        for s in _sentences(d.content):
            f = _facts(s)
            if f:
                items.append((d, s, f, set(tokenize(s, keep_numbers=False))))
    if not items:
        return []
    toks = [tokenize(s, keep_numbers=False) for _, s, _, _ in items]
    idf, default = build_idf(toks)
    vecs = [vectorize(t, idf, default) for t in toks]
    out, seen = [], set()
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            da, sa, fa, ta = items[i]
            db, sb, fb, tb = items[j]
            if da.id == db.id:
                continue
            units = set(fa) & set(fb)
            if not units or all(fa[u] == fb[u] for u in units):
                continue
            sim = cosine(vecs[i], vecs[j])
            jac = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
            if sim < 0.6 or jac < 0.8:  # candidate by similarity; scope check by shared words
                continue
            key = (min(da.id, db.id), max(da.id, db.id), sa if da.id < db.id else sb)
            if key in seen:
                continue
            seen.add(key)
            ga, gb = parse_date(da.last_modified), parse_date(db.last_modified)
            gap = abs((ga - gb).days) if ga and gb else None
            older, newer = (da, db) if (ga and gb and ga < gb) else (db, da)
            kind = "likely_superseded" if gap and gap > 180 else "needs_review"
            out.append({
                "label": "Potential contradiction (unverified)",
                "doc_a": da.id, "doc_b": db.id,
                "statement_a": sa, "statement_b": sb,
                "values_a": sorted(set().union(*[fa[u] for u in units])),
                "values_b": sorted(set().union(*[fb[u] for u in units])),
                "unit": sorted(units)[0],
                "modified_a": da.last_modified, "modified_b": db.last_modified,
                "similarity": round(sim, 3),
                "confidence": round(min(0.95, 0.5 * sim + 0.5 * jac), 2),
                "kind": kind,
                "older_doc": older.id if gap else None, "newer_doc": newer.id if gap else None,
                "impact": _impact(sa, sb),
                "recommendation": (f"Likely an outdated version: confirm '{newer.id}' is current and archive '{older.id}'."
                                   if kind == "likely_superseded"
                                   else "Route to a policy owner for human review."),
            })
    return sorted(out, key=lambda c: (-c["confidence"], c["doc_a"], c["doc_b"]))


# --------------------------------------------------------------- index health
def index_health(kb: KB) -> dict:
    live = [c for c in kb.chunks if (kb.docs.get(c.doc_id) is None or kb.docs[c.doc_id].state == "active")]
    missing = [c.id for c in live if not c.embedded and c.doc_id in kb.docs]
    orphans = [c for c in kb.chunks if c.doc_id not in kb.docs]
    seen: dict[str, list[str]] = {}
    for c in live:
        if c.embedded:
            seen.setdefault(content_hash(c.text), []).append(c.id)
    dup_vectors = [ids for ids in seen.values() if len(ids) > 1]
    sizes = {c.id: len(c.text) for c in live}
    outliers = [{"chunk_id": i, "chars": n} for i, n in sizes.items() if n < 40 or n > 1200]
    total = len(live)
    bad = len(missing) + len(orphans)
    return {
        "total_chunks": total,
        "missing_embeddings": missing,
        "orphan_chunks": [{"chunk_id": c.id, "missing_doc_id": c.doc_id, "text": c.text} for c in orphans],
        "deleted_source_docs": sorted({c.doc_id for c in orphans}),
        "duplicate_vectors": dup_vectors,
        "size_outliers": outliers,
        "chunk_length": {"min": min(sizes.values(), default=0), "max": max(sizes.values(), default=0),
                         "mean": round(sum(sizes.values()) / total, 1) if total else 0},
        "integrity_score": round(100 * (1 - bad / total), 2) if total else None,
    }


# ----------------------------------------------------------------------- scan
def scan(kb: KB) -> dict:
    cached = kb._cache.get("scan")
    if cached:
        return cached
    docs = kb.active_docs()
    stale_days = kb.settings["stale_days"]
    issues: list[dict] = []

    def add(doc_id, cat, sev, title, evidence, rec):
        issues.append({"id": f"iss-{len(issues) + 1}", "doc_id": doc_id, "category": cat,
                       "severity": sev, "title": title, "evidence": evidence,
                       "recommendation": rec})

    stale, dead, meta_bad = set(), set(), set()
    for d in docs:
        if is_dead(d):
            dead.add(d.id)
            add(d.id, "dead", "critical", "Source missing or empty",
                f"source_status={d.source_status}, content_length={len(d.content.strip())}",
                "Quarantine locally and restore the source from its owner.")
            continue
        age = age_days(d.last_modified)
        if age is not None and age > stale_days:
            stale.add(d.id)
            add(d.id, "stale", "high" if age > 2 * stale_days else "medium", "Stale content",
                f"Last modified {d.last_modified} ({age} days ago, threshold {stale_days}).",
                "Have the owner review and refresh, or archive if superseded.")
        for link in d.links:
            if link in kb.dead_links:
                add(d.id, "broken_link", "low", "Broken link", f"{link} did not resolve (simulated check).",
                    "Update or remove the link at the source.")
        problems = validate_metadata(d)
        if problems:
            meta_bad.add(d.id)
            add(d.id, "metadata", "medium", "Missing or invalid metadata", "; ".join(problems),
                "Repair metadata (department can be inferred from category; owner needs a human).")

    clusters = find_duplicates(kb, docs)
    twins, redundant = set(), set()
    for c in clusters:
        for m in c["members"]:
            twins.add(m)
            if m != c["canonical"]:
                redundant.add(m)
                add(m, "duplicate", "medium", f"{c['kind'].title()} duplicate",
                    f"Near-identical to '{c['canonical']}' (similarity up to {c['max_similarity']}).",
                    f"Archive in favour of canonical '{c['canonical']}' after review.")

    contradictions = find_contradictions(kb, docs)
    cursed, zombie = set(), set()
    for c in contradictions:
        cursed.update((c["doc_a"], c["doc_b"]))
        if c["kind"] == "likely_superseded" and c["older_doc"] in stale:
            zombie.add(c["older_doc"])
        add(c["older_doc"] or c["doc_a"], "contradiction", "high" if c["confidence"] >= 0.8 else "medium",
            "Potential contradiction", f"'{c['statement_a']}' vs '{c['statement_b']}'", c["recommendation"])

    ih = index_health(kb)
    for cid in ih["missing_embeddings"]:
        add(kb.chunks[[c.id for c in kb.chunks].index(cid)].doc_id, "missing_embedding", "high",
            "Chunk has no embedding", f"chunk {cid} is not searchable", "Rebuild the embedding locally.")
    for o in ih["orphan_chunks"]:
        add(None, "orphan_chunk", "medium", "Orphaned chunk", f"{o['chunk_id']} points to deleted '{o['missing_doc_id']}'",
            "Remove the orphan from the local index.")

    status, score = {}, {}
    sev_by_doc: dict[str, list[str]] = {}
    for i in issues:
        if i["doc_id"]:
            sev_by_doc.setdefault(i["doc_id"], []).append(i["severity"])
    for d in docs:
        if d.id in dead:
            s = "dead"
        elif d.id in zombie:
            s = "zombie"
        elif d.id in cursed:
            s = "cursed"
        elif d.id in stale:
            s = "ghost"
        elif d.id in twins:
            s = "twins"
        elif d.id in meta_bad:
            s = "lost_soul"
        else:
            s = "alive"
        status[d.id] = s
        score[d.id] = max(0, 100 - sum(SEVERITY_PENALTY[v] for v in sev_by_doc.get(d.id, [])))

    n = len(docs)
    live = [d for d in docs if d.id not in dead]
    nl = len(live)
    dims = {
        "freshness": 100 * (nl - len(stale)) / nl if nl else None,
        "consistency": 100 * (1 - len(cursed | zombie) / nl) if nl else None,
        "index": ih["integrity_score"],
        "uniqueness": 100 * (1 - len(redundant) / nl) if nl else None,
        "metadata": 100 * (nl - len(meta_bad)) / nl if nl else None,
    }
    counts = {s: 0 for s in ("alive", "ghost", "zombie", "dead", "twins", "cursed", "lost_soul")}
    for s in status.values():
        counts[s] += 1
    result = {
        "documents": n,
        "archived": sum(1 for d in kb.docs.values() if d.state == "archived"),
        "quarantined": sum(1 for d in kb.docs.values() if d.state == "quarantined"),
        "status": status, "doc_scores": score, "status_counts": counts,
        "orphan_chunks": len(ih["orphan_chunks"]),
        "issues": issues, "duplicates": clusters, "contradictions": contradictions,
        "index": ih, "dimensions": {k: (round(v, 2) if v is not None else None) for k, v in dims.items()},
        "stale_ids": sorted(stale), "dead_ids": sorted(dead), "redundant_ids": sorted(redundant),
    }
    kb._cache["scan"] = result
    return result
