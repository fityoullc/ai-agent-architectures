"""P7 Manager with specialists as tools: one agent owns the conversation and the final answer; it calls
specialist agents the way it would call any tool, and they answer back to it.

The manager has no data tools. Each specialist is itself an agent with its own tools and rules. This is the
"agents as tools" shape; compare handoffs, where the specialist would take over the conversation instead.
"""
import json

from support import tools
from support.config import BIG, SMALL
from patterns.common import ACTIONS_TOOL, ROLE, SUBMIT, email_text, policy_rules

NAME, SHAPE = "Manager + specialists", "agent"

ANSWER = {**ACTIONS_TOOL, "name": "answer", "description": "Answer the manager: " + ACTIONS_TOOL["description"]}
SPECIALISTS = {
    "ask_billing_specialist": (BIG, tools.BILLING, ["P1", "P2", "P3", "P4"],
                               "Charges, refunds after cancelling, and outage credits. The specialist looks up the "
                               "account and applies the billing rules. Give it the sender's email and the question."),
    "ask_help_specialist": (SMALL, tools.HELP, ["P7"],
                            "How-to and sign-in questions. The specialist finds the right help article."),
}
SPECIALIST_TOOLS = [{"name": n, "description": d, "input_schema": {"type": "object", "properties": {
    "question": {"type": "string"}}, "required": ["question"]}} for n, (_, _, _, d) in SPECIALISTS.items()]


MANAGER_PROMPT = (f"{ROLE}\nYou own this email end to end. Ask the specialists what you need, then call "
                  f"submit_resolution with the actions they found. Feature requests and security you handle yourself."
                  f"\n\n<rules>\n{policy_rules('P4', 'P5', 'P6')}</rules>")


def run(email, llm):
    calls = []

    def call(name, args):
        if name not in SPECIALISTS:
            return f"Unknown tool {name}.", True
        model, names, rules, _ = SPECIALISTS[name]
        system = f"{ROLE}\nAnswer the manager's question with your tools, then call answer.\n\n<rules>\n{policy_rules(*rules)}</rules>"
        out, steps = llm.loop(model, system, args["question"], tools.schemas(names) + [ANSWER], tools.call,
                              stop_tool="answer")
        calls.append({"specialist": name, "steps": len(steps)})
        return (json.dumps(out), False) if out else ("The specialist did not answer.", True)

    resolution, trace = llm.loop(BIG, MANAGER_PROMPT, email_text(email), SPECIALIST_TOOLS + [SUBMIT], call,
                                 stop_tool=SUBMIT["name"])
    return {"resolution": resolution, "trace": trace + calls}
