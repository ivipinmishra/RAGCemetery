# Tech Steering — RAG Cemetery

- Modular monolith. No microservices.
- Backend: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, numpy. Local deterministic embeddings (hashed n-gram TF-IDF, dim 384, L2-normalized) via `EmbeddingProvider` abstraction so sentence-transformers/Bedrock can be swapped in.
- Frontend: React 18 + TypeScript + Vite + Tailwind. Recharts for charts. Lucide icons. Framer Motion for tombstone animations (respect prefers-reduced-motion).
- Vector search: numpy cosine top-K; `VectorIndex` adapter interface for future FAISS/Chroma.
- Deterministic analysis first; LLM (Bedrock) optional and behind a provider interface; app must run fully offline with no keys.
- Python: type hints, Pydantic models at API boundary, structured error responses `{detail, code}`.
- Tests: pytest, `--run`-style single execution; reproducible seeds.
