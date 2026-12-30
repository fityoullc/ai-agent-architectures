"""Manager + specialists (P7) on the Claude Agent SDK: the harness runs the loop, the tools come from the
MCP server, and the specialists are SDK subagents that the main agent calls with the Agent tool.

    python sdk/agent_sdk_support.py E-035 E-037 E-030

Caps that stop a multi-agent run from running away: subagents can't spawn subagents (depth 1), a turn
limit, and a dollar budget per email.
"""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from claude_agent_sdk import (AgentDefinition, AssistantMessage, ClaudeAgentOptions, ResultMessage, ToolUseBlock,
                              query)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evals.graders import grade  # noqa: E402
from support import world  # noqa: E402
from support.config import BIG, OUTBOX  # noqa: E402
from patterns.common import ROLE, policy_rules  # noqa: E402

M = "mcp__fernway__"
AGENTS = {
    "billing-specialist": AgentDefinition(
        description="Charges, duplicate charges, refunds after cancelling, and outage credits. Give it the sender's "
                    "email and the billing question; it returns the actions the policy requires.",
        prompt=f"{ROLE}\nYou are the billing specialist. Look up the account, check charges and the status page, "
               f"apply these rules exactly, and answer with the actions (charge IDs and amounts) and one line of "
               f"reasoning each.\n\n{policy_rules('P1', 'P2', 'P3', 'P4')}",
        tools=[M + "lookup_account", M + "list_charges", M + "check_status"],
        model="sonnet", maxTurns=8, background=False),
    "help-specialist": AgentDefinition(
        description="How-to and sign-in questions. It finds the matching help article ID.",
        prompt=f"{ROLE}\nYou are the help specialist. Find the help article for each question and answer with "
               f"the article IDs and the steps in one sentence each.\n\n{policy_rules('P7')}",
        tools=[M + "search_kb", M + "get_article"],
        model="haiku", maxTurns=6, background=False),
}

MAIN = (f"{ROLE}\nYou own each email end to end. Use the billing-specialist and help-specialist subagents for "
        f"their questions; handle feature requests and security yourself. Then call {M}submit_resolution once "
        f"with the email_id, the sender, the category and every action.\n\n{policy_rules('P4', 'P5', 'P6')}")


async def handle(email: dict) -> dict:
    options = ClaudeAgentOptions(
        system_prompt=MAIN, model=BIG, agents=AGENTS, cwd=str(ROOT),
        mcp_servers={"fernway": {"type": "stdio", "command": sys.executable, "args": [str(ROOT / "support_mcp" / "server.py")],
                                 "env": {"ARCH_RUN": "sdk"}}},
        tools=["Agent"],                                   # no file or shell tools: this agent only does support
        allowed_tools=["Agent", M + "*"], permission_mode="dontAsk",
        max_turns=12, max_budget_usd=0.50,
        env={"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"}, setting_sources=[])
    prompt = (f"email_id: {email['id']}\nFrom: {email['from']}\nSubject: {email['subject']}\n\n{email['body']}")
    delegated, t0, result = [], time.perf_counter(), None
    async for msg in query(prompt=prompt, options=options):
        if isinstance(msg, AssistantMessage):
            for b in msg.content:
                if isinstance(b, ToolUseBlock) and b.name in ("Agent", "Task"):
                    delegated.append(b.input.get("subagent_type"))
        elif isinstance(msg, ResultMessage):
            result = msg
    f = OUTBOX / f"sdk-{email['id']}.json"
    res = json.loads(f.read_text()) if f.exists() else None
    return {"email": email["id"], "delegated": delegated, "usd": getattr(result, "total_cost_usd", None),
            "seconds": round(time.perf_counter() - t0, 1), "grade": grade(res, email["label"]), "resolution": res}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("email_ids", nargs="+")
    ids = ap.parse_args().email_ids
    emails = {e["id"]: e for e in world.emails()}
    for eid in ids:
        (OUTBOX / f"sdk-{eid}.json").unlink(missing_ok=True)   # our own output from an earlier run
        r = await handle(emails[eid])
        g = r["grade"]
        verdict = "resolved" if g["resolved"] else f"missing {g['missing']} extra {g['extra']}"
        crit = f"  CRITICAL {g['critical']}" if g["critical"] else ""
        usd = f"${r['usd']:.3f}" if r["usd"] is not None else "$?"
        print(f"{eid}: delegated to {r['delegated'] or 'nobody'}; {verdict}{crit}  {usd}  {r['seconds']}s", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
