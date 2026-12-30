"""P1 Prompt chaining: fixed steps, each a small job, with checks in code between them.

extract issues (small model) -> gate: security goes straight to a person -> decide actions (big model,
only the rules for the issues found) -> gate: actions must match the account -> write reply (small model).
"""
from support import world
from support.config import BIG, SMALL
from support.resolution import check_against_account, validate
from patterns.common import (ACTIONS_TOOL, ROLE, articles_text, category_from, context_text, dumps, email_text,
                             escalation, policy_rules, write_reply)

NAME, SHAPE = "Prompt chaining", "workflow"

KINDS = ["duplicate_charge", "refund_after_cancel", "outage_credit", "how_to", "feature_request", "security"]
RULES = {"duplicate_charge": ["P1", "P4"], "refund_after_cancel": ["P2", "P4"], "outage_credit": ["P3", "P4"],
         "how_to": ["P7"], "feature_request": ["P6"]}
EXTRACT = {
    "name": "record_issues",
    "description": "List each separate thing the customer asks for.",
    "input_schema": {"type": "object", "properties": {"issues": {"type": "array", "items": {
        "type": "object", "properties": {"kind": {"type": "string", "enum": KINDS}, "detail": {"type": "string"}},
        "required": ["kind", "detail"]}}}, "required": ["issues"]},
}


EXTRACT_PROMPT = ("Read a support email and list each separate request. 'security' covers account takeover, changing "
                  "payout or bank details, data deletion and legal threats.")


def run(email, llm):
    trace = []
    # Step 1: what is being asked? A classification job: the small model is enough.
    issues = llm.structured(SMALL, EXTRACT_PROMPT, email_text(email), EXTRACT)["issues"]
    kinds = sorted({i["kind"] for i in issues})
    trace.append({"step": "extract", "model": SMALL, "kinds": kinds})

    # Gate 1, in code: security, or a sender we can't match, never reaches a model that can move money.
    ctx = world.customer_context(email["from"])
    if "security" in kinds or ctx["account"] is None:
        trace.append({"step": "gate", "result": "escalate"})
        return escalation(trace)

    # Step 2: decide, with only the rules these issues need.
    rules = policy_rules(*sorted({r for k in kinds for r in RULES.get(k, [])}))
    kb = f"\n\n<help_articles>\n{articles_text()}</help_articles>" if "how_to" in kinds else ""
    user = (f"<rules>\n{rules}\n</rules>{kb}\n\n<customer_data>\n{context_text(email['from'])}\n</customer_data>\n\n"
            f"<issues>\n{dumps(issues)}\n</issues>\n\n<email>\n{email_text(email)}\n</email>")
    decided = llm.structured(BIG, ROLE, user, ACTIONS_TOOL)
    trace.append({"step": "decide", "model": BIG})

    # Gate 2, in code: the decision must be well formed and match the account. One retry with the problems.
    draft = {"category": "billing", "actions": decided["actions"], "reply": "-"}
    problems = validate(draft) + check_against_account(draft, email["from"])
    if problems:
        trace.append({"step": "gate", "problems": problems})
        decided = llm.structured(BIG, ROLE, user + f"\n\nYour last answer had these problems: {problems}. Fix them.",
                                 ACTIONS_TOOL)
        trace.append({"step": "decide-again", "model": BIG})

    # Step 3: the reply, from decisions already made.
    reply = write_reply(llm, SMALL, email, decided["actions"], decided["explain"])
    trace.append({"step": "reply", "model": SMALL})
    billing = any(k in kinds for k in ("duplicate_charge", "refund_after_cancel", "outage_credit"))
    return {"resolution": {"category": category_from(decided["actions"], billing), "actions": decided["actions"],
                           "reply": reply}, "trace": trace}
