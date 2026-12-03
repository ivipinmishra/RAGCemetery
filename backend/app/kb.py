"""In-memory knowledge base state: documents, chunks, audit log."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser

from . import seed
from .security import ValidationError, validate_upload


@dataclass
class Document:
    id: str
    title: str
    category: str
    content: str
    last_modified: str
    owner: str = ""
    department: str = ""
    links: list = field(default_factory=list)
    source_status: int = 200
    state: str = "active"  # active | archived | quarantined
    origin: str = "seed"


@dataclass
class Chunk:
    id: str
    doc_id: str
    seq: int
    text: str
    embedded: bool = True


def chunk_text(text: str) -> list[str]:
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        buf = f"{buf}\n{p}" if buf else p
        if len(buf) >= 60:
            chunks.append(buf)
            buf = ""
    if buf:
        if chunks:
            chunks[-1] += "\n" + buf
        else:
            chunks.append(buf)
    return chunks


def content_hash(text: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", text).strip().lower().encode()).hexdigest()


class _Strip(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip -= 1
        if tag in ("p", "div", "h1", "h2", "h3", "li"):
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def extract_text(ext: str, raw: str) -> str:
    if ext in (".html", ".htm"):
        s = _Strip()
        s.feed(raw)
        return re.sub(r"\n{3,}", "\n\n", "".join(s.parts)).strip()
    if ext == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise ValidationError("Invalid JSON", "invalid_json")
        if isinstance(data, dict):
            return str(data.get("content") or data.get("text") or json.dumps(data, indent=1))
        return json.dumps(data, indent=1)
    return raw


class KB:
    def __init__(self):
        self.settings = {"stale_days": 365, "dup_threshold": 0.60, "k": 5}
        self.reset()

    # ---- lifecycle
    def reset(self):
        self.docs: dict[str, Document] = {}
        self.chunks: list[Chunk] = []
        self.audit_log: list[dict] = []
        self.history: list[dict] = []
        self.questions = [{"id": i, "question": q, "relevant": r} for i, q, r in seed.QUESTIONS]
        self.dead_links = set(seed.DEAD_LINKS)
        self.last_evaluation = None
        self.last_remediation = None
        self.version = 0
        self._cache: dict = {}
        for rec in seed.DOCUMENTS:
            self._add(Document(**rec), audit=False)
        miss = set(seed.MISSING_EMBEDDINGS)
        for c in self.chunks:
            if (c.doc_id, c.seq) in miss:
                c.embedded = False
        for cid, doc_id, text in seed.ORPHAN_CHUNKS:
            self.chunks.append(Chunk(cid, doc_id, 0, text, True))
        self.log("demo.reset", {"documents": len(self.docs), "chunks": len(self.chunks),
                                "benchmark_questions": len(self.questions)})
        self.version += 1

    def log(self, event_type: str, payload: dict):
        self.audit_log.append({
            "id": len(self.audit_log) + 1,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "type": event_type,
            "payload": payload,
        })

    def touch(self):
        self.version += 1
        self._cache.clear()

    # ---- ingestion
    def _add(self, doc: Document, audit: bool = True):
        self.docs[doc.id] = doc
        for i, t in enumerate(chunk_text(doc.content)):
            self.chunks.append(Chunk(f"{doc.id}#{i}", doc.id, i, t, True))
        if audit:
            self.log("document.ingested", {"id": doc.id, "origin": doc.origin})
        self.touch()

    def ingest_upload(self, filename: str, content: str, owner: str = "", department: str = "") -> Document:
        ext = validate_upload(filename, len(content.encode("utf-8")))
        text = extract_text(ext, content)
        if not text.strip():
            raise ValidationError("Document has no extractable text", "empty_document", 422)
        base = re.sub(r"[^a-z0-9]+", "-", filename.rsplit(".", 1)[0].lower()).strip("-") or "upload"
        doc_id, n = base, 2
        while doc_id in self.docs:
            doc_id, n = f"{base}-{n}", n + 1
        doc = Document(doc_id, filename.rsplit(".", 1)[0], "upload", text,
                       seed.REF_DATE, owner, department, origin="upload")
        self._add(doc)
        return doc

    # ---- views
    def active_docs(self) -> list[Document]:
        return [d for d in self.docs.values() if d.state == "active"]

    def doc_chunks(self, doc_id: str) -> list[Chunk]:
        return [c for c in self.chunks if c.doc_id == doc_id]

    def searchable_chunks(self) -> list[Chunk]:
        """Embedded chunks whose document is active, or whose document is missing (orphans)."""
        out = []
        for c in self.chunks:
            if not c.embedded:
                continue
            d = self.docs.get(c.doc_id)
            if d is None or d.state == "active":
                out.append(c)
        return out


KB_INSTANCE = KB()
