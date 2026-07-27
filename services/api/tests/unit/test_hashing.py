from app.ingestion.hashing import content_hash


def test_content_hash_is_stable_and_sensitive_to_change():
    a = content_hash("hello world")
    b = content_hash("hello world")
    c = content_hash("hello world!")

    assert a == b
    assert a != c
    assert len(a) == 64


def test_content_hash_accepts_bytes_and_str_equivalently():
    assert content_hash("hello") == content_hash(b"hello")
