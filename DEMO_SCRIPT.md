# Demo script (about 3 minutes)

Start: `cd backend && python -m app.server`, open http://127.0.0.1:8000.

**0:00 – Problem (20s).** "This RAG assistant answers refund questions wrongly, and its infrastructure is healthy. The knowledge is the problem." Open **Overview**: the score is partial because retrieval has not been evaluated; point at the coverage note.

**0:20 – Diagnose (60s).**
- **The Cemetery**: click a tombstone (`refund-policy-v1`, a Zombie) and show its issues.
- **Curse Detector**: refund 24 vs 48 hours, labelled *potential*, with dates and "likely superseded".
- **Doppelganger Detector**: three refund documents; compare copy vs canonical.
- **Haunted Index**: missing embeddings and orphan chunks pointing at deleted drafts.

**1:20 – Resurrect (60s).** Open **Resurrection Engine** and click **Resurrect My Knowledge Base**. Show the measured baseline. Untick one item to show control, click **Preview (dry run)**, then **Approve & execute**.

**2:20 – Proof (30s).** Show the before/after table (same 21 questions) and the tombstones rising. Note what still needs a human (stale handbook pages, missing owner).

**2:50 – Close (10s).** Open **Flight Recorder** for the audit trail. Say the prototype uses TF-IDF retrieval and heuristic contradictions, and the roadmap is the FastAPI/React/neural-embedding build.
