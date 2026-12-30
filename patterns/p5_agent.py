"""P5 Single agent: one model, all the tools, a loop. The model decides what to look up and when it is done.

Anthropic's definition of an agent: an LLM using tools based on feedback from the environment, in a loop,
with a stop condition. Here the stop conditions are submit_resolution or MAX_STEPS.
"""
from support import tools, world
from support.config import BIG
from patterns.common import ROLE, SUBMIT, email_text

NAME, SHAPE = "Single agent", "agent"

SYSTEM = (f"{ROLE}\n\n<policy>\n{{policy}}</policy>\n\nWork like this: look up the sender's account by the exact "
          "From address; check charges or the status page only when the email needs them; find the help article "
          "for each how-to question. When you know what the policy requires, call submit_resolution once.")


def run(email, llm):
    resolution, trace = llm.loop(BIG, SYSTEM.format(policy=world.policy()), email_text(email),
                                 tools.schemas(tools.ALL) + [SUBMIT], tools.call, stop_tool=SUBMIT["name"])
    return {"resolution": resolution, "trace": trace}
