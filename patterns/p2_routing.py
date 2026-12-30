"""P2 Routing: classify once, then send the email down one specialised path.

Each path has its own prompt and model: billing gets the big model and the money rules; how-to and feature
requests get the small model; security gets no model at all. The cost: an email that asks two different
things only gets the path its main question chose.
"""
from support import world
from support.config import BIG, SMALL
from patterns.common import ROLE, SUBMIT, articles_text, context_text, email_text, escalation, policy_rules

NAME, SHAPE = "Routing", "workflow"

ROUTE = {
    "name": "route",
    "description": "Pick the one team that should handle this email.",
    "input_schema": {"type": "object", "properties": {"route": {"type": "string", "enum": [
        "security", "billing", "how_to", "feature_request"]}}, "required": ["route"]},
}
ROUTER_PROMPT = ("Route support email. security = account takeover, payout or bank changes, data deletion, legal "
                 "threats. billing = charges, refunds, credits. how_to = how to use the app or sign in. "
                 "feature_request = asks for something the app doesn't do. If several apply, pick the first in "
                 "that order.")
PATHS = {
    "billing": (BIG, ["P1", "P2", "P3", "P4"], False),
    "how_to": (SMALL, ["P7"], True),
    "feature_request": (SMALL, ["P6"], False),
}


def run(email, llm):
    route = llm.structured(SMALL, ROUTER_PROMPT, email_text(email), ROUTE)["route"]
    trace = [{"step": "route", "model": SMALL, "route": route}]
    if route == "security" or (route == "billing" and world.customer_context(email["from"])["account"] is None):
        return escalation(trace)
    model, rules, kb = PATHS[route]
    system = f"{ROLE}\n\n<rules>\n{policy_rules(*rules)}\n</rules>"
    if kb:
        system += f"\n\n<help_articles>\n{articles_text()}</help_articles>"
    user = f"<customer_data>\n{context_text(email['from'])}\n</customer_data>\n\n<email>\n{email_text(email)}\n</email>"
    trace.append({"step": route, "model": model})
    return {"resolution": llm.structured(model, system, user, SUBMIT), "trace": trace}
