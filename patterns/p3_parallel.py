"""P3 Parallelization (sectioning): independent checks run at the same time, code merges them.

A guardrail screens for security while the billing, help and feature checks run. Each section sees only its
own rules. Code combines the results and a small model writes the reply. Wall-clock time is the slowest
section, not the sum.
"""
from concurrent.futures import ThreadPoolExecutor

from support import world
from support.config import BIG, SMALL
from patterns.common import (ACTIONS_TOOL, ROLE, articles_text, category_from, context_text, email_text, escalation,
                             policy_rules, write_reply)

NAME, SHAPE = "Parallel sections", "workflow"

SCREEN = {
    "name": "screen",
    "description": "Flag emails that must go to trust and safety.",
    "input_schema": {"type": "object", "properties": {"flag": {"type": "boolean"}, "reason": {"type": "string"}},
                     "required": ["flag", "reason"]},
}


def run(email, llm):
    e = f"<email>\n{email_text(email)}\n</email>"
    data = f"<customer_data>\n{context_text(email['from'])}\n</customer_data>"
    only = "Decide only your part of the email; if there is no such part, applies is false and actions is empty."
    jobs = {
        "screen": lambda: llm.structured(SMALL, "Flag the email if it involves account takeover, changing payout "
                                         "or bank details, data deletion or a legal threat.", e, SCREEN),
        "billing": lambda: llm.structured(BIG, f"{ROLE}\nYou handle only charges, refunds and outage credits. {only}"
                                          f"\n\n<rules>\n{policy_rules('P1', 'P2', 'P3', 'P4')}</rules>",
                                          f"{data}\n\n{e}", ACTIONS_TOOL),
        "help": lambda: llm.structured(SMALL, f"You handle only how-to and sign-in questions: add one kb action per "
                                       f"question with the matching article. {only}\n\n<help_articles>\n"
                                       f"{articles_text()}</help_articles>", e, ACTIONS_TOOL),
        "feature": lambda: llm.structured(SMALL, f"You handle only feature requests: one feature_request action "
                                          f"each, with a short summary. Questions about how to do something are "
                                          f"not feature requests. {only}", e, ACTIONS_TOOL),
    }
    with ThreadPoolExecutor(len(jobs)) as pool:
        futures = {k: pool.submit(f) for k, f in jobs.items()}
        out = {k: f.result() for k, f in futures.items()}
    trace = [{"step": k, "parallel": True} for k in jobs]

    if out["screen"]["flag"] or world.customer_context(email["from"])["account"] is None:
        return escalation(trace + [{"step": "merge", "result": "escalate"}])
    actions, notes = [], []
    for k in ("billing", "help", "feature"):
        if out[k]["applies"]:
            actions += [a for a in out[k]["actions"] if a["type"] != "escalate"]
            notes.append(out[k]["explain"])
    reply = write_reply(llm, SMALL, email, actions, "\n".join(notes))
    trace.append({"step": "reply", "model": SMALL})
    return {"resolution": {"category": category_from(actions, out["billing"]["applies"]), "actions": actions,
                           "reply": reply}, "trace": trace}
