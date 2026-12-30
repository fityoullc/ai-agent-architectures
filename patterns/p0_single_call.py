"""P0 Single call: the augmented LLM. Code gathers everything the model needs, one call decides.

The baseline every other architecture has to beat. No loop, no tools for the model to choose: the account,
charges, status and the whole policy and help center fit in one prompt.
"""
from support import world
from support.config import BIG
from patterns.common import ROLE, SUBMIT, articles_text, context_text, email_text

NAME, SHAPE = "Single call", "workflow"


def run(email, llm):
    system = (f"{ROLE}\n\n<policy>\n{world.policy()}</policy>\n\n"
              f"<help_articles>\n{articles_text()}</help_articles>")
    user = (f"<customer_data>\n{context_text(email['from'])}\n</customer_data>\n\n<email>\n{email_text(email)}\n</email>\n\n"
            "Decide under the policy and call submit_resolution.")
    return {"resolution": llm.structured(BIG, system, user, SUBMIT), "trace": [{"step": "decide", "model": BIG}]}
