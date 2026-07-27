from __future__ import annotations


def extract_ingest_target(event_type: str, payload: dict) -> tuple[str, str] | None:
    """Returns (repo_url, ref) to re-ingest, or None if this delivery
    doesn't warrant it (wrong event type, push to a non-default branch, a
    PR that was closed without merging, GitHub's "ping" event, etc.)."""
    if event_type == "push":
        return _from_push(payload)
    if event_type == "pull_request":
        return _from_pull_request_merge(payload)
    return None


def _from_push(payload: dict) -> tuple[str, str] | None:
    repository = payload.get("repository") or {}
    default_branch = repository.get("default_branch")
    ref = payload.get("ref", "")
    if not default_branch or ref != f"refs/heads/{default_branch}":
        return None
    clone_url = repository.get("clone_url")
    if not clone_url:
        return None
    return clone_url, default_branch


def _from_pull_request_merge(payload: dict) -> tuple[str, str] | None:
    if payload.get("action") != "closed":
        return None
    pull_request = payload.get("pull_request") or {}
    if not pull_request.get("merged"):
        return None
    base = pull_request.get("base") or {}
    base_repo = base.get("repo") or {}
    clone_url = base_repo.get("clone_url")
    ref = base.get("ref")
    if not clone_url or not ref:
        return None
    return clone_url, ref
