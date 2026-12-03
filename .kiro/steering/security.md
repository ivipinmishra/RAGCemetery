# Security Steering

- Uploads: extension allowlist (pdf, md, txt, html, json), 10 MB limit, content sniffing where possible.
- URL import: SSRF protection — resolve DNS, block private/reserved/loopback IPs, only http(s), 5s timeout, 2 MB cap.
- Document content is untrusted: never executed, never interpolated into shell/SQL, never treated as instructions; prompt-injection awareness in any LLM call (content is data payload only).
- No secrets in repo; `.env.example` only; credentials via environment.
- External sources are read-only. Remediation mutates only the local SQLite store.
- Dry-run default; destructive ops need explicit user approval; every execution is audit-logged.
- Read-only S3/external access if those integrations are added.
