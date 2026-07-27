from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

# The canonical small corpus retrieval_golden_set.json is hand-labeled
# against. Keep symbol names / doc content and the golden set in sync.
FIXTURE_FILES: dict[str, str] = {
    "payments.py": (
        "def calculate_order_total(items):\n"
        '    """Sum line-item prices for an order."""\n'
        "    return sum(item.price * item.quantity for item in items)\n"
        "\n\n"
        "def apply_discount_code(total, code):\n"
        '    """Apply a percentage discount identified by a promo code."""\n'
        "    discount = DISCOUNT_CODES.get(code, 0)\n"
        "    return total * (1 - discount / 100)\n"
        "\n\n"
        "class PaymentProcessor:\n"
        "    def charge_customer(self, customer, amount):\n"
        '        """Charge a customer\'s saved payment method."""\n'
        "        return self.gateway.charge(customer.payment_token, amount)\n"
        "\n"
        "    def refund_transaction(self, transaction_id):\n"
        '        """Refund a previously completed transaction."""\n'
        "        return self.gateway.refund(transaction_id)\n"
    ),
    "users.py": (
        "def list_active_users(session):\n"
        '    """Return all users who have logged in within the last 30 days."""\n'
        "    return session.query(User).filter(User.last_login_at.isnot(None)).all()\n"
        "\n\n"
        "def deactivate_user_account(session, user_id):\n"
        '    """Mark a user account as deactivated."""\n'
        "    user = session.get(User, user_id)\n"
        "    user.is_active = False\n"
    ),
    "README.md": (
        "# Billing Service\n"
        "\n"
        "## Installation\n"
        "\n"
        "Run `pip install -r requirements.txt` to install dependencies.\n"
        "\n"
        "## Refund Policy\n"
        "\n"
        "Refunds are processed within 5 business days via `refund_transaction`.\n"
    ),
}


def build_fixture_repo(dest: Path | None = None) -> str:
    """Materializes FIXTURE_FILES as a local git repo and returns its
    file:// URL, ready to hand to ingest_github_repo. Rebuilding it fresh
    each run (rather than checking in a nested .git dir) keeps the corpus
    ingestion-path-identical to ingesting a real GitHub repo."""
    repo_dir = dest or Path(tempfile.mkdtemp(prefix="docforge-eval-fixture-"))
    for relative_path, content in FIXTURE_FILES.items():
        (repo_dir / relative_path).write_text(content)

    def run(*args: str) -> None:
        subprocess.run(["git", *args], cwd=repo_dir, check=True, capture_output=True, text=True)

    run("init", "--quiet")
    run("config", "user.email", "eval@docforge.local")
    run("config", "user.name", "docforge eval")
    run("add", "-A")
    run("commit", "--quiet", "-m", "docforge retrieval eval fixture corpus")

    return f"file://{repo_dir}"
