# RAG Cemetery — Requirements

## Goal
An observability, diagnostics, and remediation platform for RAG knowledge bases, with a Halloween-themed UI. Detects stale, dead, duplicate, contradictory, and orphaned knowledge; evaluates retrieval quality; and performs human-approved local remediation with measurable before/after results.

## Stakeholders
- Hackathon judges (Devpost, Frankenstein category)
- Enterprise AI engineers (future users)

## Functional Requirements (EARS)

### Ingestion
- **FR-1** When a user uploads PDF/MD/TXT/HTML/JSON documents, the system shall parse, chunk, embed, and index them with metadata.
- **FR-2** When a user loads the synthetic knowledge base, the system shall seed a deterministic 30–50 document dataset with intentional quality problems and 20+ benchmark questions.
- **FR-3** When a document is ingested, the system shall record an audit event.

### Health Scanning
- **FR-4** When a scan runs, the system shall classify each document as Alive, Ghost, Zombie, Dead, Twins, Cursed, or Lost Soul with severity, evidence, and remediation recommendations.
- **FR-5** When a dimension (e.g. retrieval quality) lacks data, the system shall show evaluation coverage and renormalize weights across available dimensions.

### Duplicates
- **FR-6** When the duplicate detector runs, the system shall detect exact duplicates (SHA-256) and near-duplicates (cosine similarity above a configurable threshold) and present clusters.
- **FR-7** The system shall never automatically delete duplicate documents.

### Contradictions
- **FR-8** When the contradiction engine runs, the system shall surface potential contradictions (conflicting numeric/date values on semantically similar statements), labeled as *potential*, with sources, timestamps, and confidence.

### Retrieval Evaluation
- **FR-9** When a user submits a question, the system shall return retrieved chunks, scores, ranking, latency, and (when configured) an LLM answer.
- **FR-10** When a benchmark is present, the system shall compute Recall@K, Precision@K, MRR, nDCG@K, and latency, and distinguish deterministic metrics from heuristics.
- **FR-11** When the resurrection demo runs, the system shall execute the same benchmark before and after remediation and display only actually measured deltas.

### Index Integrity
- **FR-12** When the index health check runs, the system shall report missing embeddings, orphaned chunks, deleted sources, duplicate vectors, and chunk size outliers.

### Remediation
- **FR-13** When a user previews a remediation, the system shall show the exact changes without applying them (dry-run default).
- **FR-14** When a user approves execution, the system shall apply only local remediations, rerun health checks, and record before/after comparison and audit events.
- **FR-15** The system shall never modify external source documents.

### Audit
- **FR-16** When any ingest, scan, evaluation, or remediation occurs, the system shall append an immutable audit event viewable as a timeline.

## Non-Functional Requirements
- **NFR-1** The system shall run locally with no external API keys or network access (deterministic local embeddings).
- **NFR-2** The system shall respond to API requests with structured errors and validation (Pydantic).
- **NFR-3** The UI shall offer professional and Halloween modes, dark theme, reduced-motion support, and accessible contrast.
- **NFR-4** All displayed metrics shall be computed from actual execution; no fabricated improvements.
- **NFR-5** Security: file size limits (10 MB), upload type validation, SSRF-safe URL fetching (private-IP blocking, timeouts), read-only external access, no secrets in repo.

## Out of Scope (MVP)
Bedrock LLM answers (abstraction present, disabled without credentials), S3 import, scheduled scans, multi-user auth.
