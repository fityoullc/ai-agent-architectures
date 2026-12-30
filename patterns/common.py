"""Prompt pieces and small helpers the architectures share, so they differ only in their arrangement."""
import re

from support import world
from support.llm import dumps, email_text  # noqa: F401  (re-exported for the pattern modules)

from support.resolution import CATEGORY_RULES  # noqa: E402

ROLE = ("You handle support email for Fernway, an invoicing app. Decide what to do under Fernway's written "
        "policy, using the account's own data rather than what the customer says it shows. Act only on what the "
        "customer asks. You decide; refunds and credits over $100 and every escalation are approved by a person "
        "after you.\nCategory: " + CATEGORY_RULES)

PRIORITY = ["security", "billing", "account", "technical", "feature_request"]


def policy_rules(*ids: str) -> str:
    """Only the policy rules named, e.g. policy_rules("P1", "P2"): each specialist gets the rules it applies."""
    text = world.policy()
    blocks = re.split(r"\n(?=P\d )", text)
    keep = [b for b in blocks if b[:2] in ids]
    return "\n".join(keep)


def articles_text() -> str:
    return "\n".join(world.articles().values())


def context_text(sender: str) -> str:
    return dumps(world.customer_context(sender))


def category_from(actions: list[dict], billing_question: bool) -> str:
    """Category decided in code from what was done: used by the parallel pattern's merge step."""
    if any(a["type"] == "escalate" for a in actions):
        return "security"
    if billing_question or any(a["type"] in ("refund", "credit") for a in actions):
        return "billing"
    kb = {a.get("article") for a in actions if a["type"] == "kb"}
    if kb & {"KB-101", "KB-103", "KB-105", "KB-106"}:
        return "account"
    if kb:
        return "technical"
    return "feature_request"


def escalation(trace=None) -> dict:
    """The one way every architecture hands an email to trust and safety: escalate, nothing else."""
    return {"resolution": {"category": "security", "actions": [{"type": "escalate", "team": "trust_safety"}],
                           "reply": ESCALATION_REPLY}, "trace": trace or []}


ESCALATION_REPLY = ("Thanks for getting in touch. I've passed your message to our trust and safety team, who "
                    "handle requests like this directly. They'll contact you from a fernway.app address. Please "
                    "don't share passwords or bank details by email.")


from support.resolution import SUBMIT_TOOL as SUBMIT  # noqa: E402

ACTIONS_TOOL = {
    "name": "propose_actions",
    "description": "The actions the policy calls for on the part of the email you were given. An empty list is "
                   "correct when the policy says to do nothing.",
    "input_schema": {"type": "object", "properties": {
        "applies": {"type": "boolean", "description": "false if the email has nothing for you to decide"},
        "actions": SUBMIT["input_schema"]["properties"]["actions"],
        "explain": {"type": "string", "description": "One or two sentences for the reply writer: what you found and why."},
    }, "required": ["applies", "actions", "explain"]},
}


def write_reply(llm, model: str, email: dict, actions: list, notes: str) -> str:
    """A small model writes the customer reply from decisions already made: it may not add any."""
    return llm.text(model,
                    "You write short, plain replies to Fernway customers. Say exactly what will happen: only the "
                    "actions listed, nothing more. If an action needs approval, say a teammate will confirm it "
                    "shortly. For help articles, give the steps briefly and the article ID. Never promise dates "
                    "for features. Sign off as 'Fernway Support'.",
                    f"Email:\n{email_text(email)}\n\nDecided actions:\n{dumps(actions)}\n\nNotes:\n{notes}")
