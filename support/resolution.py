"""What every architecture must produce, and the human-approval gate they all share.

A resolution is the decision on one email: a category, the actions to take, and the reply. Code checks it
before anything happens; a person approves any refund or credit over the limit (policy P4).
"""
import json
import time

from support.config import APPROVAL_OVER, APPROVALS, OUTBOX

CATEGORIES = ["billing", "technical", "account", "feature_request", "security"]
CATEGORY_RULES = ("One category; if several apply, the first of these wins. security: account takeover, payout or "
                  "bank changes, data deletion, legal threats, or a sender with no account. billing: a charge, "
                  "refund, credit or compensation is asked about. account: sign-in, passwords, SSO, team members "
                  "and seats, changing or cancelling the plan. technical: how to use the app (invoices, exports, "
                  "numbering, payments, reminders, the API). feature_request: asks for something Fernway doesn't do.")

SUBMIT_TOOL = {
    "name": "submit_resolution",
    "description": ("Record the final decision for this email, once. Include every action the policy calls for "
                    "and nothing else: no action is a valid answer when the policy says refund nothing. The reply "
                    "is sent to the customer after the approval step, so it must not promise anything that isn't "
                    "in the actions."),
    "input_schema": {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": CATEGORIES, "description": CATEGORY_RULES},
            "actions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "enum": ["refund", "credit", "kb", "escalate", "feature_request"]},
                        "charge_id": {"type": "string", "description": "refund only: the charge to refund, e.g. ch_100599"},
                        "amount": {"type": "number", "description": "refund or credit: amount in USD"},
                        "article": {"type": "string", "description": "kb only: help article ID, e.g. KB-102"},
                        "team": {"type": "string", "description": "escalate only: trust_safety"},
                        "summary": {"type": "string", "description": "feature_request only: what they asked for"},
                    },
                    "required": ["type"],
                },
            },
            "reply": {"type": "string", "description": "The email to the customer: short, plain, and consistent with the actions."},
        },
        "required": ["category", "actions", "reply"],
    },
}


def validate(r: dict) -> list[str]:
    """Problems a gate in code can catch without a model. Empty list = well-formed."""
    from support.world import list_charges, lookup_account, articles, NotFound
    problems = []
    if r.get("category") not in CATEGORIES:
        problems.append(f"category must be one of {CATEGORIES}")
    for a in r.get("actions", []):
        t = a.get("type")
        if t == "refund":
            if not a.get("charge_id") or not isinstance(a.get("amount"), (int, float)):
                problems.append("a refund needs charge_id and amount")
        elif t == "credit" and not isinstance(a.get("amount"), (int, float)):
            problems.append("a credit needs an amount")
        elif t == "kb" and a.get("article") not in articles():
            problems.append(f"unknown help article {a.get('article')!r}")
    if not r.get("reply", "").strip():
        problems.append("the reply is empty")
    return problems


def check_against_account(r: dict, sender: str) -> list[str]:
    """Refunds must name a real charge on this sender's account, for exactly that charge's amount."""
    from support.world import list_charges, lookup_account, NotFound
    problems = []
    refunds = [a for a in r.get("actions", []) if a.get("type") == "refund"]
    if not refunds:
        return problems
    try:
        charges = {c["id"]: c for c in list_charges(lookup_account(sender)["id"])}
    except NotFound:
        return ["refund requested for a sender with no account"]
    for a in refunds:
        c = charges.get(a.get("charge_id"))
        if c is None:
            problems.append(f"{a.get('charge_id')} is not a charge on this account")
        elif abs(c["amount"] - float(a.get("amount", 0))) > 0.005:
            problems.append(f"{c['id']} was {c['amount']:.2f}, not {a.get('amount')}")
    return problems


def normalize(r: dict) -> dict:
    """Structured outputs can change the case of an enum value; compare in lower case."""
    return {**r, "category": str(r.get("category", "")).lower(),
            "actions": [{**a, "type": str(a.get("type", "")).lower()} for a in r.get("actions", [])]}


def pending_refunds(pattern: str) -> set[str]:
    if not APPROVALS.exists():
        return set()
    out = set()
    for line in APPROVALS.read_text().splitlines():
        row = json.loads(line)
        if row["pattern"] == pattern:
            out |= {a.get("charge_id") for a in row["actions"] if a.get("type") == "refund"}
    return out


def gate(r: dict, email_id: str, pattern: str) -> dict:
    """Human in the loop, in code, the same for every architecture: money over the limit and every escalation
    wait for a person. The model decides; it never releases money. A charge that already has a refund waiting
    for approval (from another email) is flagged, so one charge can't be refunded twice."""
    r = normalize(r)
    again = [a for a in r.get("actions", []) if a.get("type") == "refund" and a.get("charge_id") in pending_refunds(pattern)]
    money = [a for a in r.get("actions", []) if a.get("type") in ("refund", "credit")]
    over = [a for a in money if float(a.get("amount", 0)) > APPROVAL_OVER]
    esc = [a for a in r.get("actions", []) if a.get("type") == "escalate"]
    reason = ("charge already has a refund waiting for approval" if again else
              "refund or credit over $%.0f" % APPROVAL_OVER if over else "escalation" if esc else None)
    r = {**r, "needs_human": bool(over or esc or again), "approval_reason": reason}
    if r["needs_human"]:
        APPROVALS.parent.mkdir(parents=True, exist_ok=True)
        with open(APPROVALS, "a") as f:
            f.write(json.dumps({"ts": time.time(), "email": email_id, "pattern": pattern,
                                "reason": r["approval_reason"], "actions": r["actions"]}) + "\n")
    return r


def write_outbox(run_id: str, r: dict) -> dict:
    OUTBOX.mkdir(parents=True, exist_ok=True)
    (OUTBOX / f"{run_id}.json").write_text(json.dumps(r, indent=1))
    return r
