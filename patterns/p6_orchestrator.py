"""P6 Orchestrator-workers: a lead model plans the subtasks for this email, workers do them in parallel with
their own tools and context, and the lead writes the final decision from their reports.

Unlike P3, nobody fixed the sections in advance: the lead decides how many workers and what each one does.
"""
from concurrent.futures import ThreadPoolExecutor

from support import tools
from support.config import BIG, SMALL
from patterns.common import ACTIONS_TOOL, ROLE, SUBMIT, dumps, email_text, escalation, policy_rules

NAME, SHAPE = "Orchestrator-workers", "agent"

PLAN = {
    "name": "plan",
    "description": "Split the email into subtasks, one per worker. security means the email involves account "
                   "takeover, payout or bank changes, data deletion or a legal threat: then plan nothing else.",
    "input_schema": {"type": "object", "properties": {"subtasks": {"type": "array", "items": {
        "type": "object", "properties": {"worker": {"type": "string", "enum": ["billing", "help", "feature", "security"]},
                                         "task": {"type": "string", "description": "What to find out or decide, in one sentence."}},
        "required": ["worker", "task"]}}}, "required": ["subtasks"]},
}
REPORT = {**ACTIONS_TOOL, "name": "report", "description": "Report back to the lead: " + ACTIONS_TOOL["description"]}
WORKERS = {
    "billing": (BIG, tools.BILLING, ["P1", "P2", "P3", "P4"]),
    "help": (SMALL, tools.HELP, ["P7"]),
    "feature": (SMALL, [], ["P6"]),
}


LEAD_PROMPT = (f"{ROLE}\nYou lead a team of workers: billing (charges, refunds, outage credits; can look up the "
               "account), help (how-to and sign-in questions; can search help articles), feature (feature requests). "
               "Plan the smallest set of subtasks that covers the email.")
SYNTHESIZE_PROMPT = (f"{ROLE}\nCombine your workers' reports into one decision. Keep their actions unless a report is "
                     "missing or contradicts the rules; don't invent new ones. A worker that could not verify the "
                     "sender means escalate to trust_safety only."
                     f"\n\n<rules>\n{policy_rules('P4', 'P5')}</rules>")


def work(llm, email, sub):
    model, names, rules = WORKERS[sub["worker"]]
    system = (f"{ROLE}\nYou are the {sub['worker']} worker. Do only your task, using your tools, then call report."
              f"\n\n<rules>\n{policy_rules(*rules)}</rules>")
    user = f"<task>{sub['task']}</task>\n\n<email>\n{email_text(email)}\n</email>"
    out, trace = llm.loop(model, system, user, tools.schemas(names) + [REPORT], tools.call, stop_tool="report")
    return {"worker": sub["worker"], "task": sub["task"], "report": out, "steps": len(trace)}


def run(email, llm):
    plan = llm.structured(BIG, LEAD_PROMPT, email_text(email), PLAN)["subtasks"]
    trace = [{"step": "plan", "model": BIG, "subtasks": plan}]
    if any(s["worker"] == "security" for s in plan) or not plan:
        return escalation(trace)
    with ThreadPoolExecutor(max(1, len(plan))) as pool:
        reports = list(pool.map(lambda s: work(llm, email, s), plan))
    trace += [{"step": f"worker {r['worker']}", "steps": r["steps"]} for r in reports]
    final = llm.structured(BIG, SYNTHESIZE_PROMPT,
                           f"<email>\n{email_text(email)}\n</email>\n\n<reports>\n{dumps(reports)}\n</reports>", SUBMIT)
    trace.append({"step": "synthesize", "model": BIG})
    return {"resolution": final, "trace": trace}
