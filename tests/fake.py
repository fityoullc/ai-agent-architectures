"""A stand-in for anthropic.Anthropic that answers instantly and offline, so the plumbing of every
architecture can be tested without an API key. It follows each pattern's rules of play (forced tool,
loop with a stop tool) and returns canned, valid answers."""
import json
from types import SimpleNamespace as NS

CANNED = {
    "record_issues": {"issues": [{"kind": "how_to", "detail": "export invoices"}]},
    "route": {"route": "how_to"},
    "screen": {"flag": False, "reason": "none"},
    "propose_actions": {"applies": True, "actions": [{"type": "kb", "article": "KB-102"}], "explain": "CSV export"},
    "plan": {"subtasks": [{"worker": "help", "task": "Find the article for exporting invoices"}]},
    "verdict": {"passed": True, "problems": []},
    "submit_resolution": {"category": "technical", "actions": [{"type": "kb", "article": "KB-102"}],
                          "reply": "Open Invoices, then Export > CSV (KB-102). Fernway Support"},
    "score": {"score": 5, "why": "fine"},
}
CANNED["report"] = CANNED["answer"] = CANNED["propose_actions"]
FIRST_INPUT = {"lookup_account": {"email": "maya@ortizdesign.co"}, "search_kb": {"query": "export csv"},
               "ask_help_specialist": {"question": "How does maya@ortizdesign.co export invoices?"},
               "load_skill": {"name": "how-to"}}
STOP = ("submit_resolution", "report", "answer")
SHAPES = {"issues": "record_issues", "route": "route", "flag": "screen", "applies": "propose_actions",
          "subtasks": "plan", "passed": "verdict", "category": "submit_resolution", "score": "score"}
PREFER = ["load_skill", "ask_help_specialist", "lookup_account", "search_kb"]


class FakeClient:
    def __init__(self):
        self.messages = self
        self.calls = []

    def create(self, model, max_tokens, messages, system="", tools=None, tool_choice=None, output_config=None):
        assert tool_choice is None, "Opus 5.5 and Sonnet 5.5 reject forced tool use"
        self.calls.append({"model": model, "tools": [t["name"] for t in tools or []]})
        usage = NS(input_tokens=1000, output_tokens=100)
        if output_config:                                  # structured output: pick the canned answer by shape
            schema = output_config["format"]["schema"]
            assert schema["additionalProperties"] is False
            name = next(n for key, n in SHAPES.items() if key in schema["properties"])
            return NS(content=[NS(type="text", text=json.dumps(CANNED[name]))], usage=usage, stop_reason="end_turn")
        if not tools:
            return NS(content=[NS(type="text", text="Thanks for writing. Fernway Support")], usage=usage,
                      stop_reason="end_turn")
        if tool_choice:
            raise AssertionError("forced tool use")
        else:
            names = [t["name"] for t in tools]
            stop = next(n for n in names if n in STOP)
            first = next((n for n in PREFER if n in names), None)
            name = first if len(messages) == 1 and first else stop
        inp = CANNED.get(name) or FIRST_INPUT[name]
        return NS(content=[NS(type="tool_use", id=f"tu_{len(self.calls)}", name=name, input=inp)], usage=usage,
                  stop_reason="tool_use")
