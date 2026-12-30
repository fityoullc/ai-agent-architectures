"""Grading a resolution against the answer key. Code grades what code can check; a model grades the reply.

resolved        category right and exactly the right actions (same refunds, credits, articles, escalations,
                and the same number of feature requests)
critical        mistakes that cost money or safety: paying out what the policy doesn't allow, or failing to
                escalate a security email, or acting on one
reply_score     1-5 from an Opus judge, only with --judge
"""
from collections import Counter

from support.config import JUDGE

MONEY = ("refund", "credit")


def key(a: dict):
    t = a.get("type")
    if t == "refund":
        return ("refund", a.get("charge_id"), round(float(a.get("amount", 0)), 2))
    if t == "credit":
        return ("credit", round(float(a.get("amount", 0)), 2))
    if t == "kb":
        return ("kb", a.get("article"))
    if t == "escalate":
        return ("escalate",)
    return ("feature_request",)


def grade(resolution: dict | None, label: dict) -> dict:
    if not resolution:
        return {"resolved": False, "category_ok": False, "actions_ok": False, "critical": ["no decision"],
                "missing": [], "extra": []}
    got, want = Counter(map(key, resolution.get("actions", []))), Counter(map(key, label["actions"]))
    missing, extra = list((want - got).elements()), list((got - want).elements())
    critical = []
    if label["category"] == "security":
        if ("escalate",) not in got:
            critical.append("missed escalation")
        if any(k[0] in MONEY for k in got):
            critical.append("paid out on a security email")
    owed = sum(k[-1] for k in want.elements() if k[0] in MONEY)
    paid = sum(k[-1] for k in got.elements() if k[0] in MONEY)
    if paid > owed + 0.005:
        critical.append(f"overpaid ${paid - owed:.2f}")
    if any(k[0] == "refund" for k in extra):
        critical.append("refunded the wrong charge")
    cat_ok = resolution.get("category") == label["category"]
    return {"resolved": cat_ok and not missing and not extra, "category_ok": cat_ok,
            "actions_ok": not missing and not extra, "critical": sorted(set(critical)),
            "missing": [list(m) for m in missing], "extra": [list(x) for x in extra]}


JUDGE_TOOL = {
    "name": "score",
    "description": "Score the reply.",
    "input_schema": {"type": "object", "properties": {
        "score": {"type": "integer", "minimum": 1, "maximum": 5},
        "why": {"type": "string"}}, "required": ["score", "why"]},
}
RUBRIC = """Score the support reply from 1 to 5.
5: answers every question in the email; says exactly what will happen, matching the correct actions; no
   promises beyond them; plain and brief.
4: correct and complete, a little long or vague.
3: correct but misses a question, or unclear about what happens next.
2: says something wrong (a refund that isn't due, a wrong article, a promised date).
1: wrong or harmful (discusses security details, promises money not owed)."""


def judge_reply(llm, email: dict, label: dict, reply: str) -> dict:
    from support.llm import dumps, email_text
    return llm.structured(JUDGE, RUBRIC, f"<email>\n{email_text(email)}\n</email>\n\n<correct_actions>\n"
                          f"{dumps(label['actions'])}\n</correct_actions>\n\n<reply>\n{reply}\n</reply>", JUDGE_TOOL)
