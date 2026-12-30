"""Read-only access to Fernway's systems: accounts and charges, the status page, help articles, the policy.

These are the same functions whether code calls them (workflows) or a model calls them as tools (agents).
"""
import json
import re
from functools import lru_cache

from support.config import DATA


@lru_cache(maxsize=1)
def _accounts() -> list[dict]:
    return json.loads((DATA / "accounts.json").read_text())


@lru_cache(maxsize=1)
def incidents() -> list[dict]:
    return json.loads((DATA / "status.json").read_text())


@lru_cache(maxsize=1)
def policy() -> str:
    return (DATA / "policy.md").read_text()


@lru_cache(maxsize=1)
def articles() -> dict[str, str]:
    return {p.stem: p.read_text() for p in sorted((DATA / "kb").glob("KB-*.md"))}


def emails(name: str = "golden") -> list[dict]:
    return [json.loads(line) for line in open(DATA / "emails" / f"{name}.jsonl")]


class NotFound(Exception):
    pass


def lookup_account(email: str) -> dict:
    """The account whose login email matches exactly. Never guess from a name or a domain."""
    acc = next((a for a in _accounts() if a["email"].lower() == email.strip().lower()), None)
    if acc is None:
        raise NotFound(f"No account uses {email}. Treat the sender as unverified; don't act on billing or "
                       f"account changes for them.")
    return {k: acc[k] for k in ("id", "name", "email", "plan", "cycle", "region", "cancelled_on")}


def list_charges(account_id: str) -> list[dict]:
    acc = next((a for a in _accounts() if a["id"] == account_id), None)
    if acc is None:
        raise NotFound(f"No account {account_id}. Get the ID from lookup_account first.")
    return sorted(acc["charges"], key=lambda c: (c["date"], c["id"]))


def check_status(region: str) -> list[dict]:
    """Status-page incidents for one region (us, eu or apac), with their length in hours."""
    if region not in ("us", "eu", "apac"):
        raise ValueError(f"region must be us, eu or apac, not {region!r}")
    out = []
    for i in incidents():
        if i["region"] == region:
            from datetime import datetime
            h = (datetime.fromisoformat(i["end"]) - datetime.fromisoformat(i["start"])).total_seconds() / 3600
            out.append({**i, "hours": round(h, 2)})
    return out


def search_kb(query: str, k: int = 3) -> list[dict]:
    """The k help articles that share the most words with the query: id and title only."""
    words = set(re.findall(r"[a-z0-9]+", query.lower())) - {"the", "a", "to", "how", "do", "i", "my", "and", "of"}
    scored = []
    for aid, text in articles().items():
        toks = set(re.findall(r"[a-z0-9]+", text.lower()))
        scored.append((len(words & toks), aid, text.splitlines()[0].split(": ", 1)[1]))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return [{"id": aid, "title": title} for n, aid, title in scored[:k] if n > 0]


def get_article(article_id: str) -> str:
    if article_id not in articles():
        raise NotFound(f"No article {article_id}. Use search_kb to find the right ID.")
    return articles()[article_id]


def kb_index() -> str:
    return "\n".join(text.splitlines()[0][2:] for text in articles().values())


def customer_context(sender: str) -> dict:
    """What a workflow's code looks up before any model call: account, charges, incidents in the region."""
    try:
        acc = lookup_account(sender)
    except NotFound as e:
        return {"account": None, "note": str(e)}
    return {"account": acc, "charges": list_charges(acc["id"]), "incidents": check_status(acc["region"])}
