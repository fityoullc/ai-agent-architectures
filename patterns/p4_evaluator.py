"""P4 Evaluator-optimizer: one model drafts, another checks the draft against the policy, repeat.

Useful when there are clear criteria and feedback improves the answer. Code checks run first (cheap, exact),
then the evaluator; the loop stops on a pass or after MAX_ROUNDS.
"""
from support import world
from support.config import BIG, MAX_ROUNDS
from support.resolution import check_against_account, validate
from patterns.common import ROLE, SUBMIT, articles_text, context_text, dumps, email_text

NAME, SHAPE = "Evaluator-optimizer", "workflow"

VERDICT = {
    "name": "verdict",
    "description": "Your judgement of the draft.",
    "input_schema": {"type": "object", "properties": {
        "passed": {"type": "boolean"},
        "problems": {"type": "array", "items": {"type": "string"},
                     "description": "Each specific error: a rule applied wrongly, a missing or extra action, a reply that promises something not in the actions."}},
        "required": ["passed", "problems"]},
}


EVALUATOR_PROMPT = ("You check support decisions against Fernway's policy, line by line, using the account data. Pass "
                    "only if every action is required by the policy and none is missing, and the reply matches the "
                    "actions.")


def run(email, llm):
    material = (f"<policy>\n{world.policy()}</policy>\n\n<help_articles>\n{articles_text()}</help_articles>\n\n"
                f"<customer_data>\n{context_text(email['from'])}\n</customer_data>\n\n<email>\n{email_text(email)}\n</email>")
    feedback, trace, draft = "", [], None
    for round_ in range(1, MAX_ROUNDS + 1):
        draft = llm.structured(BIG, ROLE, material + feedback + "\n\nCall submit_resolution.", SUBMIT)
        trace.append({"step": f"draft {round_}", "model": BIG})
        problems = validate(draft) + check_against_account(draft, email["from"])
        if not problems:
            v = llm.structured(BIG, EVALUATOR_PROMPT, f"{material}\n\n<draft>\n{dumps(draft)}\n</draft>", VERDICT)
            trace.append({"step": f"evaluate {round_}", "model": BIG, "passed": v["passed"]})
            if v["passed"]:
                break
            problems = v["problems"]
        feedback = f"\n\n<previous_draft>\n{dumps(draft)}\n</previous_draft>\n<problems>\n{dumps(problems)}\n</problems>"
    return {"resolution": draft, "trace": trace}
