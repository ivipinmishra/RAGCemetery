# Structure Steering

```
/
  backend/app/          # FastAPI modular monolith
    main.py config.py database.py models.py schemas.py
    embedding.py indexer.py scanner.py duplicates.py contradictions.py
    scoring.py retrieval.py evaluation.py remediation.py audit.py seed.py
    routers/           # API route modules
  backend/tests/
  frontend/src/        # React app
    components/ pages/ lib/
  data/                # synthetic dataset JSON
  .kiro/specs/rag-cemetery/
  .kiro/steering/
```
- Keep analysis engines framework-free (pure functions over DB/session) for testability.
- Routers stay thin: validate, delegate, respond.
- Shared enums (DocStatus, Severity, IssueCategory) live in `app/models.py`.
