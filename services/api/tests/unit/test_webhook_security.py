import hashlib
import hmac

from app.webhooks.security import verify_github_signature, verify_linear_signature

SECRET = "test-secret"
BODY = b'{"hello": "world"}'


def _github_header(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _linear_header(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_github_signature_accepts_valid_signature():
    header = _github_header(SECRET, BODY)
    assert verify_github_signature(SECRET, BODY, header) is True


def test_github_signature_rejects_wrong_secret():
    header = _github_header("some-other-secret", BODY)
    assert verify_github_signature(SECRET, BODY, header) is False


def test_github_signature_rejects_tampered_body():
    header = _github_header(SECRET, BODY)
    assert verify_github_signature(SECRET, b'{"hello": "tampered"}', header) is False


def test_github_signature_rejects_missing_header():
    assert verify_github_signature(SECRET, BODY, None) is False


def test_github_signature_rejects_missing_scheme_prefix():
    bare_digest = hmac.new(SECRET.encode(), BODY, hashlib.sha256).hexdigest()
    assert verify_github_signature(SECRET, BODY, bare_digest) is False


def test_github_signature_fails_closed_when_no_secret_configured():
    header = _github_header(SECRET, BODY)
    assert verify_github_signature(None, BODY, header) is False


def test_linear_signature_accepts_valid_signature():
    header = _linear_header(SECRET, BODY)
    assert verify_linear_signature(SECRET, BODY, header) is True


def test_linear_signature_rejects_wrong_secret():
    header = _linear_header("some-other-secret", BODY)
    assert verify_linear_signature(SECRET, BODY, header) is False


def test_linear_signature_fails_closed_when_no_secret_configured():
    header = _linear_header(SECRET, BODY)
    assert verify_linear_signature(None, BODY, header) is False
