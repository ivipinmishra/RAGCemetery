# RAG Cemetery (prototype)

*Bring your dying knowledge base back to life.*

RAG Cemetery diagnoses the health of the **knowledge** behind a RAG system (stale, dead, duplicate, contradictory and orphaned content), then repairs what is safe to repair locally, with human approval, and re-measures retrieval quality on the same benchmark.

This is a **demo prototype**. It has no third-party dependencies: a Python standard-library backend and a no-build web UI. The full product (FastAPI, React, real embeddings) is planned in `.kiro/specs/rag-cemetery/`.

## Run

```bash
cd backend
python -m app.server            # http://127.0.0.1:8000  (PORT env var to change)
python -m pytest tests -q       # 51 tests
```

Open the UI and click **Resurrect My Knowledge Base** (Resurrection Engine). Python 3.10+ is enough. Node is only needed for `tests/ui_smoke.js`.

## The demo flow (all numbers measured at run time)

1. Loads a fictional 35-document knowledge base (Moonlit Commerce Inc.) with seeded problems and a 21-question benchmark whose expected documents are defined by hand in `seed.py`.
2. Scans it and runs the benchmark to get a **baseline**.
3. Proposes local fixes. You can untick any, preview them as a dry run, then approve.
4. Applies them (archive / quarantine / rebuild embeddings / remove orphans / infer department), re-scans, **re-runs the same benchmark**, and shows before and after.

In one reference run: score 74.8 → 98.1, Recall@5 0.738 → 1.000, MRR 0.675 → 1.000. These come from the code path above, not from constants. Latency varies per run.

## What is implemented

| Area | Status |
| --- | --- |
| Document statuses (Alive, Ghost, Zombie, Dead, Twins, Cursed, Lost Soul) | Yes |
| Staleness, broken links (simulated registry, no network), metadata, empty/404 sources | Yes |
| Exact (SHA-256) and semantic duplicates; side-by-side compare; never auto-deleted | Yes |
| Potential contradictions with confidence, dates, impact; scope differences skipped | Yes (heuristic) |
| Retrieval: search, Recall@K, Precision@K, MRR, nDCG@K, latency | Yes |
| Index health: missing embeddings, orphans, duplicate vectors, size outliers | Yes |
| Score with weights, coverage, renormalisation, bands | Yes |
| Remediation preview, approval, execute, before/after, audit | Yes |
| Flight Recorder timeline and score history | Yes |
| Upload (md/txt/html/json), 10 MB limit, SSRF guard (`security.py`, tested) | Yes (URL fetch endpoint not wired) |
| Cemetery / Enterprise view toggle, tombstone panel, filters, reduced motion | Yes |

## Known limitations (prototype)

- **Embeddings are local TF-IDF (unigrams + bigrams), not a neural model.** Retrieval quality numbers describe this retriever on this dataset only.
- **Contradiction detection is heuristic**: it compares numeric values in near-identical sentences. It will miss differently worded conflicts. Findings are labelled *potential*.
- Broken links use a seeded registry, not live HTTP checks.
- State is in memory; restart or "Reset demo dataset" restores the seed. Archived documents can only be restored by reset.
- No PDF parsing, S3, Bedrock, groundedness or LLM-judge metrics, scheduled scans, or Docker yet.
- Network graph visualisations are not built; clusters and index health are shown as lists.
- The UI was verified by executing it in Node against a DOM stub (`backend/tests/ui_smoke.js`), not in a real browser. Visual polish is untested.
- Python tests need no network. The spec targets Python 3.12 + FastAPI; this prototype runs on 3.11 stdlib because the build sandbox could not install packages.

## Layout

```
backend/app/    text.py kb.py seed.py analysis.py scoring.py retrieval.py evaluation.py remediation.py health.py security.py server.py
backend/tests/  test_core.py test_api.py ui_smoke.js
frontend/       index.html app.js styles.css
.kiro/          specs/rag-cemetery (requirements, design, tasks), steering/, hooks/
```

## Security notes

Uploaded and retrieved text is treated as untrusted: it is rendered with `textContent` only, never executed, and never used as instructions. Remediation changes only the in-memory store, requires `approved: true`, and is audit-logged. There is no authentication; run on localhost only.
