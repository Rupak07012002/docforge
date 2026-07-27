from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    """A small vocabulary of function/module names used to render varied,
    plausible-looking code+doc snippets across scenario templates, rather
    than hand-writing every example verbatim."""

    name: str
    function: str
    module: str
    param: str
    behavior: str


DOMAINS: list[Domain] = [
    Domain("payments", "charge_customer", "payments.py", "amount_cents", "charges a customer's saved payment method"),
    Domain("auth", "verify_session_token", "auth.py", "token", "validates a session token and returns the user id"),
    Domain("search", "rank_search_results", "search.py", "query", "orders candidate results by relevance to a query"),
    Domain("users", "deactivate_user_account", "users.py", "user_id", "marks a user account as deactivated"),
    Domain(
        "notifications",
        "send_digest_email",
        "notifications.py",
        "user_id",
        "sends a periodic digest email to a user",
    ),
]
