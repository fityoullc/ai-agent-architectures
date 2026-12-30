"""P8 Single agent with skills: one loop, all the tools, and the policy split into skills that the agent
loads only when an email needs them (progressive disclosure).

The system prompt lists each skill's name and one-line description. The full instructions arrive through
load_skill. This is the 2026 alternative to splitting work across agents: one context, loaded on demand.
"""
from support import tools
from support.config import BIG, SKILLS
from patterns.common import ROLE, SUBMIT, email_text

NAME, SHAPE = "Agent + skills", "agent"


def skills() -> dict[str, tuple[str, str]]:
    out = {}
    for p in sorted(SKILLS.glob("*.md")):
        text = p.read_text()
        head, body = text.split("---", 2)[1], text.split("---", 2)[2]
        meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
        out[meta["name"]] = (meta["description"], body.strip())
    return out


def run(email, llm):
    sk = skills()
    listing = "\n".join(f"- {n}: {d}" for n, (d, _) in sk.items())
    load = {"name": "load_skill", "description": "Load a skill's full instructions. Load every skill the email "
            "needs before deciding.", "input_schema": {"type": "object", "properties": {
                "name": {"type": "string", "enum": list(sk)}}, "required": ["name"]}}
    loaded = []

    def call(name, args):
        if name == "load_skill":
            if args.get("name") not in sk:
                return f"No skill {args.get('name')!r}. Skills: {', '.join(sk)}", True
            loaded.append(args["name"])
            return sk[args["name"]][1], False
        return tools.call(name, args)

    system = (f"{ROLE}\n\nFernway's policy is in skills. Load the skill for each kind of request in the email, "
              f"follow it, then call submit_resolution once.\n\n<skills>\n{listing}\n</skills>")
    resolution, trace = llm.loop(BIG, system, email_text(email), tools.schemas(tools.ALL) + [load, SUBMIT], call,
                                 stop_tool=SUBMIT["name"])
    return {"resolution": resolution, "trace": trace, "skills_loaded": loaded}
