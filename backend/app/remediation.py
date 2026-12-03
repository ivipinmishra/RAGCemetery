"""Human-in-the-loop remediation. Only the local store is ever modified.

Lifecycle: detect -> recommend (build_plan) -> preview (dry run) -> approve -> execute
-> rescan + re-evaluate -> before/after comparison -> audit.
External source documents are never touched; archived/quarantined docs stay in the local
store and can be restored by resetting the demo.
"""
from __future__ import annotations

from . import analysis, health, seed
from .kb import KB
from .security import ValidationError


def build_plan(kb: KB) -> list[dict]:
    sc = analysis.scan(kb)
    items: dict[str, dict] = {}
    claimed: set[str] = set()

    def add(action, target, summary, executable=True, destructive=False, detail=None):
        iid = f"{action}:{target}"
        items[iid] = {"id": iid, "action": action, "target": target, "summary": summary,
                      "executable": executable, "destructive": destructive, "detail": detail or {}}

    for doc_id in sc["dead_ids"]:
        add("quarantine", doc_id, f"Quarantine '{doc_id}' locally (source missing or empty).", destructive=True)
        claimed.add(doc_id)
    for c in sc["duplicates"]:
        for m in c["members"]:
            if m != c["canonical"] and m not in claimed:
                add("archive_duplicate", m,
                    f"Archive '{m}' locally; '{c['canonical']}' is the suggested canonical source.",
                    destructive=True, detail={"canonical": c["canonical"], "similarity": c["max_similarity"]})
                claimed.add(m)
    for c in sc["contradictions"]:
        old = c["older_doc"]
        if c["kind"] == "likely_superseded" and old in sc["stale_ids"] and old not in claimed:
            add("archive_superseded", old,
                f"Archive outdated '{old}'; newer '{c['newer_doc']}' states different values.",
                destructive=True, detail={"superseded_by": c["newer_doc"]})
            claimed.add(old)
    missing = sc["index"]["missing_embeddings"]
    for doc_id in sorted({m.rsplit("#", 1)[0] for m in missing}):
        ids = [m for m in missing if m.rsplit("#", 1)[0] == doc_id]
        add("reindex", doc_id, f"Rebuild {len(ids)} missing embedding(s) for '{doc_id}'.",
            detail={"chunks": ids})
    for doc_id in sc["index"]["deleted_source_docs"]:
        ids = [o["chunk_id"] for o in sc["index"]["orphan_chunks"] if o["missing_doc_id"] == doc_id]
        add("remove_orphans", doc_id, f"Remove {len(ids)} orphaned chunk(s) of deleted '{doc_id}' from the local index.",
            destructive=True, detail={"chunks": ids})
    for i in sc["issues"]:
        d = kb.docs.get(i["doc_id"] or "")
        if i["category"] == "metadata" and d and d.id not in claimed:
            fixable = not d.department and d.category in seed.CATEGORY_DEPARTMENT
            if fixable:
                add("repair_metadata", d.id,
                    f"Infer department '{seed.CATEGORY_DEPARTMENT[d.category]}' for '{d.id}' from its category.",
                    detail={"field": "department", "value": seed.CATEGORY_DEPARTMENT[d.category]})
            if not d.owner:
                add("assign_owner", d.id, f"'{d.id}' has no owner: a human must assign one.", executable=False)
    for doc_id in sc["stale_ids"]:
        if doc_id not in claimed:
            add("refresh", doc_id, f"'{doc_id}' is stale with no newer replacement: owner review needed.",
                executable=False)
    reviewed = set()
    for c in sc["contradictions"]:
        if c["doc_a"] in claimed or c["doc_b"] in claimed:
            continue  # conflict disappears once the claimed doc is archived/quarantined
        for x in (c["doc_a"], c["doc_b"]):
            if x not in claimed and x not in reviewed:
                reviewed.add(x)
                add("review_contradiction", x, f"Flag '{x}' for human review (potential contradiction).",
                    executable=False)
    return sorted(items.values(), key=lambda i: (not i["executable"], i["action"], i["target"]))


def _select(kb: KB, ids: list[str] | None) -> list[dict]:
    plan = {i["id"]: i for i in build_plan(kb)}
    if ids is None:
        return [i for i in plan.values() if i["executable"]]
    out = []
    for iid in ids:
        if iid not in plan:
            raise ValidationError(f"Unknown remediation item '{iid}'", "unknown_item", 404)
        if not plan[iid]["executable"]:
            raise ValidationError(f"'{iid}' needs a human and cannot be executed automatically",
                                  "not_executable", 422)
        out.append(plan[iid])
    return out


def preview(kb: KB, ids: list[str] | None = None) -> dict:
    items = _select(kb, ids)
    kb.log("remediation.previewed", {"items": [i["id"] for i in items], "dry_run": True})
    return {"dry_run": True, "items": items,
            "note": "Nothing was changed. Call execute with approved=true to apply."}


def _apply(kb: KB, item: dict) -> str:
    a, t = item["action"], item["target"]
    if a in ("quarantine", "archive_duplicate", "archive_superseded"):
        kb.docs[t].state = "quarantined" if a == "quarantine" else "archived"
        return f"{t}: state -> {kb.docs[t].state}"
    if a == "reindex":
        for c in kb.chunks:
            if c.id in item["detail"]["chunks"]:
                c.embedded = True
        return f"{t}: rebuilt {len(item['detail']['chunks'])} embedding(s)"
    if a == "remove_orphans":
        ids = set(item["detail"]["chunks"])
        kb.chunks = [c for c in kb.chunks if c.id not in ids]
        return f"removed {len(ids)} orphan chunk(s)"
    if a == "repair_metadata":
        setattr(kb.docs[t], item["detail"]["field"], item["detail"]["value"])
        return f"{t}: {item['detail']['field']} = {item['detail']['value']}"
    raise ValidationError(f"Unsupported action {a}", "unsupported_action", 422)


def execute(kb: KB, ids: list[str] | None, approved: bool) -> dict:
    if not approved:
        raise ValidationError("Execution requires explicit approval (approved=true)", "approval_required", 403)
    items = _select(kb, ids)
    if not items:
        raise ValidationError("Nothing to execute", "empty_plan", 422)
    before = health.snapshot(kb)
    kb.log("remediation.approved", {"items": [i["id"] for i in items]})
    changes = []
    for it in items:
        msg = _apply(kb, it)
        changes.append({"id": it["id"], "result": msg})
        kb.log("remediation.executed", {"id": it["id"], "result": msg})
    kb.touch()
    after = health.snapshot(kb)
    health.record_history(kb, "after remediation")
    deltas = {}
    if before["metrics"] and after["metrics"]:
        for k, v in after["metrics"].items():
            if k != "avg_latency_ms":
                deltas[k] = round(v - before["metrics"][k], 4)
    deltas["score"] = None if None in (before["score"], after["score"]) else round(after["score"] - before["score"], 1)
    result = {"executed": changes, "before": before, "after": after, "deltas": deltas,
              "still_needs_human": [i for i in build_plan(kb) if not i["executable"]]}
    kb.last_remediation = result
    kb.log("remediation.completed", {"items": len(changes), "score_before": before["score"],
                                     "score_after": after["score"], "deltas": deltas})
    return result
