import math

import pytest

from app import analysis, health, remediation, scoring, seed
from app.evaluation import evaluate, question_metrics
from app.kb import KB, chunk_text
from app.security import ValidationError, validate_upload, validate_url


@pytest.fixture()
def kb():
    return KB()


# ---------------------------------------------------------------- demo dataset
def test_dataset_size_and_benchmark(kb):
    assert 30 <= len(seed.DOCUMENTS) <= 50
    assert len(kb.questions) >= 20
    ids = {d["id"] for d in seed.DOCUMENTS}
    for q in kb.questions:  # expected IDs are defined independently and must exist
        assert q["relevant"] and set(q["relevant"]) <= ids


def test_demo_reset_is_deterministic_and_restores(kb):
    a = analysis.scan(kb)["status_counts"]
    remediation.execute(kb, None, True)
    kb.reset()
    assert analysis.scan(kb)["status_counts"] == a
    assert all(d.state == "active" for d in kb.docs.values())


# ------------------------------------------------------------------ ingestion
def test_ingest_markdown_creates_chunks_and_audit(kb):
    n = len(kb.docs)
    doc = kb.ingest_upload("new-policy.md", "# Title\n\nSomething useful here for testing the ingest path.", "me", "IT")
    assert len(kb.docs) == n + 1 and kb.doc_chunks(doc.id)
    assert kb.audit_log[-1]["type"] == "document.ingested"


def test_ingest_html_strips_scripts(kb):
    doc = kb.ingest_upload("page.html", "<h1>Hi</h1><script>alert(1)</script><p>Body text for the page.</p>")
    assert "alert" not in doc.content and "Body text" in doc.content


def test_ingest_rejects_empty_and_bad_json(kb):
    with pytest.raises(ValidationError):
        kb.ingest_upload("a.txt", "   ")
    with pytest.raises(ValidationError):
        kb.ingest_upload("a.json", "{not json")


def test_chunking_merges_short_title():
    chunks = chunk_text("Title\n\nA body paragraph that is clearly longer than sixty characters in total length.")
    assert len(chunks) == 1 and chunks[0].startswith("Title")


# ------------------------------------------------------------------- security
def test_upload_validation():
    assert validate_upload("a.md", 10) == ".md"
    with pytest.raises(ValidationError) as e:
        validate_upload("a.exe", 10)
    assert e.value.status == 415
    with pytest.raises(ValidationError) as e:
        validate_upload("a.txt", 11 * 1024 * 1024)
    assert e.value.status == 413
    with pytest.raises(ValidationError):
        validate_upload("../etc/passwd.txt", 1)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "169.254.169.254", "192.168.1.1", "0.0.0.0", "::1"])
def test_ssrf_blocks_internal_addresses(ip):
    resolver = lambda host, port: [(0, 0, 0, "", (ip, port))]
    with pytest.raises(ValidationError) as e:
        validate_url("http://example.test/x", resolver)
    assert e.value.code == "ssrf_blocked"


def test_ssrf_allows_public_and_rejects_bad_scheme():
    ok = lambda host, port: [(0, 0, 0, "", ("93.184.216.34", port))]
    assert validate_url("https://example.test/", ok)
    with pytest.raises(ValidationError):
        validate_url("file:///etc/passwd", ok)
    with pytest.raises(ValidationError):
        validate_url("http://user:pw@example.test/", ok)


# ------------------------------------------------------- freshness / metadata
def test_freshness_threshold_is_configurable(kb):
    default = len(analysis.scan(kb)["stale_ids"])
    kb.settings["stale_days"] = 3000
    kb.touch()
    assert len(analysis.scan(kb)["stale_ids"]) < default


def test_metadata_validation(kb):
    assert analysis.validate_metadata(kb.docs["handbook-onboarding"]) == ["missing owner", "missing department"]
    assert analysis.validate_metadata(kb.docs["refund-policy-v2"]) == []
    d = kb.docs["refund-policy-v2"]
    d.last_modified = "not-a-date"
    assert "invalid last_modified date" in analysis.validate_metadata(d)


# ----------------------------------------------------------------- duplicates
def test_duplicates_exact_and_semantic_never_deleted(kb):
    clusters = analysis.scan(kb)["duplicates"]
    assert len(clusters) == 1
    c = clusters[0]
    assert set(c["members"]) == {"refund-policy-v2", "refund-policy-copy", "refund-policy-summary"}
    assert c["canonical"] == "refund-policy-v2"
    assert {p["kind"] for p in c["pairs"]} == {"exact", "semantic"}
    assert {"refund-policy-copy", "refund-policy-summary"} <= set(kb.docs)  # still present


def test_version_pairs_are_not_duplicates(kb):
    members = {m for c in analysis.scan(kb)["duplicates"] for m in c["members"]}
    assert "refund-policy-v1" not in members and "sec-password-2022" not in members


# -------------------------------------------------------------- contradictions
def test_contradictions_are_labelled_potential(kb):
    cs = analysis.scan(kb)["contradictions"]
    assert cs and all(c["label"].startswith("Potential") for c in cs)
    pair = [c for c in cs if {c["doc_a"], c["doc_b"]} == {"refund-policy-v2", "refund-policy-v1"} and c["unit"] == "hour"]
    assert pair and set(pair[0]["values_a"] + pair[0]["values_b"]) == {24.0, 48.0}
    assert pair[0]["kind"] == "likely_superseded" and pair[0]["older_doc"] == "refund-policy-v1"


def test_scope_differences_not_flagged(kb):
    cs = analysis.scan(kb)["contradictions"]
    # Premium (4h) vs legacy Standard (48h) differ in scope words and must not pair up.
    for c in cs:
        assert not ({c["doc_a"], c["doc_b"]} == {"support-sla", "support-sla-legacy"}
                    and sorted(c["values_a"] + c["values_b"]) in ([4.0, 48.0], [24.0, 12.0]))


# ------------------------------------------------------------- index integrity
def test_index_integrity(kb):
    ih = analysis.scan(kb)["index"]
    assert len(ih["missing_embeddings"]) == len(seed.MISSING_EMBEDDINGS)
    assert len(ih["orphan_chunks"]) == len(seed.ORPHAN_CHUNKS)
    assert set(ih["deleted_source_docs"]) == {c[1] for c in seed.ORPHAN_CHUNKS}
    bad = len(ih["missing_embeddings"]) + len(ih["orphan_chunks"])
    assert ih["integrity_score"] == pytest.approx(100 * (1 - bad / ih["total_chunks"]), abs=0.01)


# ---------------------------------------------------------------------- score
def test_score_weights_sum_to_one():
    assert sum(scoring.WEIGHTS.values()) == pytest.approx(1.0)


def test_score_weighted_average_full_coverage():
    dims = {"freshness": 100, "retrieval": 50, "consistency": 0, "index": 100, "uniqueness": 100, "metadata": 100}
    r = scoring.compute(dims)
    expected = 0.2 * 100 + 0.25 * 50 + 0 + 0.15 * 100 + 0.1 * 100 + 0.1 * 100
    assert r["overall"] == pytest.approx(expected, abs=0.05) and r["coverage"] == 1.0


def test_score_missing_dimension_is_renormalised_not_healthy():
    dims = {"freshness": 80, "retrieval": None, "consistency": 80, "index": 80, "uniqueness": 80, "metadata": 80}
    r = scoring.compute(dims)
    assert r["overall"] == pytest.approx(80, abs=0.05)
    assert r["coverage"] == pytest.approx(0.75)
    miss = [d for d in r["dimensions"] if d["key"] == "retrieval"][0]
    assert not miss["available"] and miss["effective_weight"] == 0


@pytest.mark.parametrize("s,b", [(95, "Alive"), (90, "Alive"), (89.9, "Haunted"), (75, "Haunted"), (74, "Zombie"),
                                 (50, "Zombie"), (49, "Dying"), (25, "Dying"), (24, "Dead"), (0, "Dead")])
def test_bands(s, b):
    assert scoring.band(s) == b


def test_no_data_gives_no_score():
    assert scoring.compute({k: None for k in scoring.WEIGHTS})["overall"] is None


def test_dashboard_without_evaluation_reports_partial_coverage(kb):
    s = health.current_score(kb)
    assert s["coverage"] == pytest.approx(0.75)


# ------------------------------------------------------------ retrieval metrics
def test_metrics_hand_computed():
    m = question_metrics(["x", "a", "y", "b", "z"], ["a", "b"], 5)
    assert m["recall"] == 1.0 and m["precision"] == pytest.approx(0.4) and m["rr"] == 0.5
    dcg = 1 / math.log2(3) + 1 / math.log2(5)
    ideal = 1 + 1 / math.log2(3)
    assert m["ndcg"] == pytest.approx(dcg / ideal)


def test_metrics_miss():
    m = question_metrics(["x", "y"], ["a"], 5)
    assert m == {"recall": 0.0, "precision": 0.0, "rr": 0.0, "ndcg": 0.0}


def test_evaluate_requires_benchmark(kb):
    kb.questions = []
    assert evaluate(kb) is None


# ---------------------------------------------------------------- remediation
def test_preview_is_dry_run_and_changes_nothing(kb):
    before = analysis.scan(kb)["status_counts"]
    p = remediation.preview(kb)
    assert p["dry_run"] and p["items"]
    kb.touch()
    assert analysis.scan(kb)["status_counts"] == before
    assert all(d.state == "active" for d in kb.docs.values())


def test_execute_requires_approval(kb):
    with pytest.raises(ValidationError) as e:
        remediation.execute(kb, None, False)
    assert e.value.status == 403


def test_non_executable_items_rejected(kb):
    with pytest.raises(ValidationError) as e:
        remediation.execute(kb, ["refresh:handbook-conduct"], True)
    assert e.value.code == "not_executable"


def test_unknown_item_rejected(kb):
    with pytest.raises(ValidationError) as e:
        remediation.preview(kb, ["nope:nothing"])
    assert e.value.status == 404


def test_remediation_only_touches_local_state_and_never_deletes_docs(kb):
    n = len(kb.docs)
    remediation.execute(kb, None, True)
    assert len(kb.docs) == n  # archived/quarantined, never removed


def test_audit_events_for_remediation(kb):
    remediation.execute(kb, ["reindex:refund-policy-v2"], True)
    types = [e["type"] for e in kb.audit_log]
    assert {"remediation.approved", "remediation.executed", "remediation.completed", "evaluation.run"} <= set(types)


# ------------------------------------------------------------ end to end
def test_end_to_end_ingest_scan_remediate_reevaluate(kb):
    # ingest
    kb.ingest_upload("refund-addendum.txt",
                     "Customers may request a refund within 72 hours of purchase for special promotions.",
                     owner="Finance Ops", department="Finance")
    assert "refund-addendum" in kb.docs
    # scan + detect
    sc = analysis.scan(kb)
    assert any(i["category"] == "orphan_chunk" for i in sc["issues"])
    assert any(i["category"] == "missing_embedding" for i in sc["issues"])
    # baseline evaluation
    base = health.snapshot(kb)
    # approve + execute only safe local fixes
    res = remediation.execute(kb, None, True)
    after = res["after"]
    # measured re-evaluation on the same benchmark
    assert after["metrics"]["recall@k"] > base["metrics"]["recall@k"]
    assert after["metrics"]["mrr"] >= base["metrics"]["mrr"]
    assert after["score"] > base["score"]
    assert after["orphan_chunks"] == 0 and after["missing_embeddings"] == 0
    assert res["deltas"]["recall@k"] == pytest.approx(after["metrics"]["recall@k"] - base["metrics"]["recall@k"], abs=1e-3)
    # remaining human work is reported, not silently fixed
    assert any(i["action"] == "refresh" for i in res["still_needs_human"])
