"""Fernway's support tools as one MCP server, so the Agent SDK version and Claude Code use exactly the same
tools as the Claude API versions. submit_resolution runs the same checks and approval gate.

    python -m support_mcp.server          # stdio; normally started by the client, not by hand
"""
import json
import os
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from support import tools  # noqa: E402
from support.resolution import SUBMIT_TOOL, check_against_account, gate, validate, write_outbox  # noqa: E402

D = {n: t["description"] for n, t in tools.TOOLS.items()}
server = MCPServer("fernway", log_level="CRITICAL",
                   instructions="Fernway support systems: accounts, charges, status page, help center, decisions.")


def _run(name: str, args: dict) -> str:
    text, is_error = tools.call(name, args)
    if is_error:
        raise ToolError(text)          # an error result the agent can read and recover from
    return text


@server.tool(name="lookup_account", description=D["lookup_account"])
def lookup_account(email: str) -> str:
    return _run("lookup_account", {"email": email})


@server.tool(name="list_charges", description=D["list_charges"])
def list_charges(account_id: str) -> str:
    return _run("list_charges", {"account_id": account_id})


@server.tool(name="check_status", description=D["check_status"])
def check_status(region: str) -> str:
    return _run("check_status", {"region": region})


@server.tool(name="search_kb", description=D["search_kb"])
def search_kb(query: str) -> str:
    return _run("search_kb", {"query": query})


@server.tool(name="get_article", description=D["get_article"])
def get_article(article_id: str) -> str:
    return _run("get_article", {"article_id": article_id})


@server.tool(name="submit_resolution", description=SUBMIT_TOOL["description"] +
             " Actions: list of objects with type refund (charge_id, amount), credit (amount), kb (article), "
             "escalate (team), feature_request (summary).")
def submit_resolution(email_id: str, sender: str, category: str, actions: list[dict], reply: str) -> str:
    r = {"category": category, "actions": actions, "reply": reply}
    problems = validate(r) + check_against_account(r, sender)
    if problems:
        raise ToolError("Not recorded. Fix and submit again: " + "; ".join(problems))
    run = os.environ.get("ARCH_RUN", "mcp")
    r = write_outbox(f"{run}-{email_id}", gate(r, email_id, run))
    return json.dumps({"recorded": True, "needs_human": r["needs_human"], "reason": r["approval_reason"]})


if __name__ == "__main__":
    server.run("stdio")
