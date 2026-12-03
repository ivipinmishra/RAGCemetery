"""Input validation: upload limits and SSRF guard for URL import."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".md", ".txt", ".html", ".htm", ".json"}  # PDF needs a parser: not in prototype


class ValidationError(Exception):
    def __init__(self, detail: str, code: str, status: int = 400):
        super().__init__(detail)
        self.detail, self.code, self.status = detail, code, status


def validate_upload(filename: str, size: int) -> str:
    if not filename or "/" in filename or "\\" in filename or filename.startswith("."):
        raise ValidationError("Invalid filename", "invalid_filename")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == ".pdf":
        raise ValidationError("PDF parsing is not available in the prototype", "unsupported_type", 415)
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(f"File type '{ext}' not allowed", "unsupported_type", 415)
    if size > MAX_UPLOAD_BYTES:
        raise ValidationError("File exceeds 10 MB limit", "file_too_large", 413)
    return ext


def is_blocked_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    return (a.is_private or a.is_loopback or a.is_link_local or a.is_reserved
            or a.is_multicast or a.is_unspecified)


def validate_url(url: str, resolver=socket.getaddrinfo) -> str:
    """Return the URL if safe to fetch; raise ValidationError otherwise.

    Resolves DNS and rejects any address in private/loopback/link-local/reserved ranges.
    (A real fetcher must also pin the resolved IP to avoid DNS rebinding.)
    """
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValidationError("Only http(s) URLs are allowed", "invalid_url")
    if p.username or p.password:
        raise ValidationError("Credentials in URLs are not allowed", "invalid_url")
    try:
        infos = resolver(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except OSError:
        raise ValidationError("Host cannot be resolved", "unresolvable_host")
    for info in infos:
        if is_blocked_ip(info[4][0]):
            raise ValidationError("URL resolves to a blocked address", "ssrf_blocked", 403)
    return url
