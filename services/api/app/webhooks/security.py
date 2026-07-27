from __future__ import annotations

import hashlib
import hmac


def verify_github_signature(secret: str | None, payload: bytes, signature_header: str | None) -> bool:
    """GitHub signs the raw body with HMAC-SHA256, sent as
    `X-Hub-Signature-256: sha256=<hex digest>`. Fails closed: no secret
    configured or no header present means "not verified", not "allowed"."""
    if not secret or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    provided = signature_header.removeprefix("sha256=")
    return hmac.compare_digest(expected, provided)


def verify_linear_signature(secret: str | None, payload: bytes, signature_header: str | None) -> bool:
    """Linear signs the raw body with HMAC-SHA256, sent as a bare hex
    digest in `Linear-Signature` (no scheme prefix)."""
    if not secret or not signature_header:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)
