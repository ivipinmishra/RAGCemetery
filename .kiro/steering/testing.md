# Testing Steering

- pytest for backend; deterministic (seeded RNG, fixed clock where needed).
- Required coverage: ingestion, health scoring, duplicate detection, freshness, metadata validation, index integrity, retrieval metrics, remediation preview/execute, audit events, demo reset, security validation (SSRF guard, upload limits).
- One end-to-end test: ingest → scan → issue detection → remediation → re-evaluation, asserting measured before/after metric change.
- Frontend: `tsc` type-check and production build must pass.
- Metric assertions use computed values, never fixed expectations that could mask regressions.
