from app.webhooks.github_events import extract_ingest_target


def test_push_to_default_branch_returns_ingest_target():
    payload = {
        "ref": "refs/heads/main",
        "repository": {"default_branch": "main", "clone_url": "https://github.com/acme/widgets.git"},
    }
    assert extract_ingest_target("push", payload) == ("https://github.com/acme/widgets.git", "main")


def test_push_to_feature_branch_is_ignored():
    payload = {
        "ref": "refs/heads/feature/foo",
        "repository": {"default_branch": "main", "clone_url": "https://github.com/acme/widgets.git"},
    }
    assert extract_ingest_target("push", payload) is None


def test_merged_pull_request_returns_ingest_target():
    payload = {
        "action": "closed",
        "pull_request": {
            "merged": True,
            "base": {
                "ref": "main",
                "repo": {"clone_url": "https://github.com/acme/widgets.git"},
            },
        },
    }
    assert extract_ingest_target("pull_request", payload) == (
        "https://github.com/acme/widgets.git",
        "main",
    )


def test_closed_but_not_merged_pull_request_is_ignored():
    payload = {
        "action": "closed",
        "pull_request": {
            "merged": False,
            "base": {"ref": "main", "repo": {"clone_url": "https://github.com/acme/widgets.git"}},
        },
    }
    assert extract_ingest_target("pull_request", payload) is None


def test_opened_pull_request_is_ignored():
    payload = {"action": "opened", "pull_request": {"merged": False}}
    assert extract_ingest_target("pull_request", payload) is None


def test_unrecognized_event_type_is_ignored():
    assert extract_ingest_target("ping", {}) is None
    assert extract_ingest_target("issues", {"action": "opened"}) is None
