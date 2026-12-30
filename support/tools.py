"""The support tools an agent can call. Each one answers a question the agent actually has, returns only
what it needs, and fails with a message that says what to do next.

Defined once here; served to the Claude API agents, the MCP server (Agent SDK, Claude Code) and the
specialists, each of which gets only the subset it needs.
"""
import json

from support import world

TOOLS = {
    "lookup_account": {
        "name": "lookup_account",
        "description": "Find the customer's account by the exact email address the message came from. Returns plan, "
                       "billing cycle (monthly or annual), region and cancellation date.",
        "input_schema": {"type": "object", "properties": {"email": {"type": "string"}}, "required": ["email"]},
    },
    "list_charges": {
        "name": "list_charges",
        "description": "Every charge on an account, oldest first: id, date, amount in USD, description.",
        "input_schema": {"type": "object", "properties": {"account_id": {"type": "string"}}, "required": ["account_id"]},
    },
    "check_status": {
        "name": "check_status",
        "description": "Status-page incidents in one region (us, eu or apac), with start, end and length in hours.",
        "input_schema": {"type": "object", "properties": {"region": {"type": "string", "enum": ["us", "eu", "apac"]}},
                         "required": ["region"]},
    },
    "search_kb": {
        "name": "search_kb",
        "description": "Find help articles for a how-to question. Returns up to 3 article IDs and titles.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    "get_article": {
        "name": "get_article",
        "description": "The full text of one help article, by ID (for example KB-102).",
        "input_schema": {"type": "object", "properties": {"article_id": {"type": "string"}}, "required": ["article_id"]},
    },
}

BILLING = ["lookup_account", "list_charges", "check_status"]
HELP = ["search_kb", "get_article", "lookup_account"]
ALL = list(TOOLS)


def schemas(names: list[str]) -> list[dict]:
    return [TOOLS[n] for n in names]


def call(name: str, args: dict) -> tuple[str, bool]:
    """Run a tool. Returns (text for the model, is_error)."""
    try:
        if name == "lookup_account":
            out = world.lookup_account(args["email"])
        elif name == "list_charges":
            out = world.list_charges(args["account_id"])
        elif name == "check_status":
            out = world.check_status(args["region"])
        elif name == "search_kb":
            out = world.search_kb(args["query"])
        elif name == "get_article":
            return world.get_article(args["article_id"]), False
        else:
            return f"Unknown tool {name}.", True
        return json.dumps(out), False
    except (world.NotFound, ValueError, KeyError) as e:
        return f"{type(e).__name__}: {e}", True
