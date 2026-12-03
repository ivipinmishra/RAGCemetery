# RAG Cemetery — Design

## Architecture (modular monolith)

```mermaid
flowchart LR
  UI[React + Vite + Tailwind frontend]
  UI -->|REST/JSON| API[FastAPI]
  API --> Core[Analysis engine]
  subgraph Core
    S[scanner] --> D[duplicates]
    D --> C[contradictions]
    E[embedder] --> I[indexer]
    I --> R[retrieval]
    R --> EV[evaluation]
    SC[scoring] 
    RM[remediation]
    AU[audit]
  end
  Core --> DB[(SQLite via SQLAlchemy)]
```

## Components
- **`app/main.py`** — FastAPI app, router registration, CORS, error handlers.
- **`app/embedding.py`** — deterministic hashed n-gram TF-IDF embedding (dim 384, L2-normalized). No external model downloads; provider abstraction for future sentence-transformers/Bedrock.
- **`app/indexer.py`** — chunking (target ~500 chars, sentence-aware), vector store (numpy matrix + SQLite chunk rows).
- **`app/scanner.py`** — health rules: freshness, broken links, metadata completeness, missing content → document status classification.
- **`app/duplicates.py`** — SHA-256 exact + cosine similarity clusters (threshold default 0.87).
- **`app/contradictions.py`** — semantic candidate pairing (cosine > 0.55 on statement embeddings) + numeric/date value conflict extraction; output *potential* contradictions with confidence.
- **`app/scoring.py`** — weighted dimensions (freshness 20, retrieval 25, consistency 20, index 15, uniqueness 10, metadata 10), weight renormalization when a dimension lacks coverage; band classification (Alive/Haunted/Zombie/Dying/Dead).
- **`app/evaluation.py`** — Recall@K, Precision@K, MRR, nDCG@K, latency; benchmark from seeded questions.
- **`app/remediation.py`** — actions: reindex, remove_orphan_chunks, repair_metadata, archive_duplicate, quarantine, refresh_stale (flag only). Preview (dry-run) → approve → execute → rescan → compare.
- **`app/audit.py`** — append-only event log.
- **`app/seed.py`** — synthetic KB (Fictional "Moonlit Commerce Inc."), deterministic, resettable.

## Data model
- `documents(id, title, source, doc_type, content, meta_json, last_modified, status, archived, quarantined, created_at)`
- `chunks(id, doc_id, seq, content, meta_json, embedding, orphaned, created_at)`
- `issues(id, scan_id, doc_id, chunk_id, category, severity, title, evidence, recommendation, status)`
- `scans(id, created_at, summary_json)`
- `evaluations(id, label, created_at, metrics_json, results_json)`
- `audit_events(id, ts, event_type, actor, payload_json)`

## Key sequences

Resurrection flow:
```mermaid
sequenceDiagram
  participant U as User
  participant API as FastAPI
  participant RM as Remediation
  participant DB as SQLite
  U->>API: POST /api/demo/run (reset + broken baseline)
  API->>DB: seed synthetic KB, scan, evaluate
  U->>API: POST /api/remediation/preview
  U->>API: POST /api/remediation/execute (approved)
  RM->>DB: apply local fixes (reindex, de-orphan, archive dup)
  RM->>API: rescan + rerun benchmark
  API-->>U: before/after metrics (measured)
```

## Security boundaries
- Upload validation: extension allowlist, 10 MB cap, magic-byte sniff for PDFs.
- URL import: block private/reserved IPs, 5s timeout, max 2 MB, scheme https/http only.
- Document content is untrusted data: never interpolated into prompts or shell; LLM provider receives it as data payload only.
- Remediation only mutates the local SQLite store; external sources are read-only.
- Dry-run default; every execution writes an audit event.

## Decisions
- Python 3.11 (sandbox runtime) instead of 3.12 — functionally equivalent, documented.
- Local deterministic embeddings instead of sentence-transformers to guarantee offline, reproducible runs; `EmbeddingProvider` interface keeps a swap path open.
- Vector search: in-process numpy cosine (FAISS unnecessary at this scale; adapter interface for future).
