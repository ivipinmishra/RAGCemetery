# RAG Cemetery — Tasks

Status key: [x] done and tested in the prototype, [~] partial, [ ] not started.
The prototype uses the Python standard library and a no-build UI because the build sandbox could not install packages (see README).

## Phase 1 — MVP
- [x] Spec, steering, hooks (backend tests, frontend typecheck, secret scan)
- [x] Backend (stdlib HTTP server, in-memory store)
- [x] Local deterministic embeddings (TF-IDF) + chunker + index
- [x] Synthetic KB (35 docs, 21 benchmark questions, seeded problems)
- [x] Health scanner + 7 document statuses
- [x] Duplicate detection (SHA-256 + cosine with same-facts rule)
- [x] Scoring engine (weights, coverage, renormalisation)
- [x] REST API (dashboard, documents, scans, issues, duplicates, contradictions, retrieval, evaluation, index, remediation, audit, demo, settings)
- [x] UI: overview, cemetery with tombstones/detail panel/filters, Ghost Hunter upload
- [x] Tests: ingestion, scoring, duplicates, freshness, metadata, index, metrics, remediation, audit, reset, security

## Phase 2 — Signature functionality
- [x] Contradiction engine (heuristic numeric conflicts)
- [x] Retrieval Autopsy UI + benchmark metrics
- [x] Remediation workflow (preview, approve, execute, before/after)
- [x] Resurrection demo flow + tombstone rise animation
- [x] Flight Recorder (audit timeline + score history)
- [x] End-to-end test (ingest → scan → remediate → re-evaluate)

## Next: move prototype to the full stack
- [ ] FastAPI + Pydantic + SQLAlchemy/SQLite (port `app/` modules; routers thin)
- [ ] React + TypeScript + Vite + Tailwind + Recharts + React Flow (network graphs)
- [ ] Sentence-transformers embeddings behind the existing vectorize/cosine seam
- [ ] LLM-based contradiction judging and groundedness (Bedrock provider, optional)
- [ ] PDF parsing, URL import endpoint using `security.validate_url`, S3 read-only
- [ ] Snapshots and snapshot comparison in the Flight Recorder
- [ ] Restore for archived/quarantined docs
- [ ] Docker Compose, GitHub Actions, `.env.example`, LICENSE
- [ ] Hooks: API-doc check, metric/scoring validation
- [ ] DEVPOST_SUBMISSION.md, KIRO_USAGE.md (only after real usage can be described)
