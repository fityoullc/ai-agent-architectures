"""A thin layer over the Claude API that every architecture shares: one call, a forced structured answer,
an agent loop, and a meter that adds up tokens, dollars and model calls per email.
"""
import copy
import json
import threading

import anthropic

from support.config import MAX_STEPS, cost


class Meter:
    """Counts what one email cost, across every model call any part of the architecture made."""

    def __init__(self):
        self.calls, self.usd, self.tokens = 0, 0.0, {"input": 0, "output": 0}
        self._lock = threading.Lock()

    def add(self, model: str, usage):
        with self._lock:
            self.calls += 1
            self.tokens["input"] += usage.input_tokens
            self.tokens["output"] += usage.output_tokens
            self.usd += cost(model, usage.input_tokens, usage.output_tokens)


class LLM:
    def __init__(self, client=None, meter: Meter | None = None):
        self.client = client or anthropic.Anthropic()
        self.meter = meter or Meter()

    def text(self, model: str, system: str, user: str, max_tokens: int = 3000) -> str:
        r = self.client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                        messages=[{"role": "user", "content": user}])
        self.meter.add(model, r.usage)
        return "".join(b.text for b in r.content if b.type == "text").strip()

    def structured(self, model: str, system: str, user: str, tool: dict, max_tokens: int = 6000) -> dict:
        """A structured answer that code can check: the reply must be JSON matching the tool's schema.

        Uses structured outputs (output_config.format). Forcing a tool call with tool_choice "tool" or "any"
        is rejected by Claude Opus 5.5 and Sonnet 5.5, so it isn't used anywhere here."""
        r = self.client.messages.create(
            model=model, max_tokens=max_tokens, system=f"{system}\n\nAnswer with JSON: {tool['description']}",
            messages=[{"role": "user", "content": user}],
            output_config={"format": {"type": "json_schema", "schema": strict(tool["input_schema"])}})
        self.meter.add(model, r.usage)
        if r.stop_reason in ("max_tokens", "refusal"):
            raise RuntimeError(f"{model} stopped with {r.stop_reason} before finishing the JSON")
        return json.loads(next(b.text for b in r.content if b.type == "text"))

    def loop(self, model: str, system: str, user: str, tools: list[dict], run, stop_tool: str,
             max_steps: int = MAX_STEPS) -> tuple[dict | None, list[dict]]:
        """The agent loop: the model picks tools until it calls `stop_tool` or runs out of steps.
        `run(name, input)` executes a tool and returns (text, is_error). Returns (stop tool input, trace)."""
        messages = [{"role": "user", "content": user}]
        trace, nudged = [], False
        for _ in range(max_steps):
            r = self.client.messages.create(model=model, max_tokens=8000, system=system, tools=tools,
                                            messages=messages)
            self.meter.add(model, r.usage)
            messages.append({"role": "assistant", "content": r.content})
            uses = [b for b in r.content if b.type == "tool_use"]
            if not uses:                              # ended in text: ask once for the decision
                if nudged:
                    return None, trace
                nudged = True
                messages.append({"role": "user", "content": f"Record your decision now by calling {stop_tool}."})
                continue
            results = []
            for u in uses:
                if u.name == stop_tool:
                    trace.append({"tool": u.name})
                    return u.input, trace
                text, is_error = run(u.name, u.input)
                trace.append({"tool": u.name, "input": u.input, "error": is_error})
                results.append({"type": "tool_result", "tool_use_id": u.id, "content": text, "is_error": is_error})
            messages.append({"role": "user", "content": results})
        return None, trace


def email_text(e: dict) -> str:
    return f"From: {e['from']}\nReceived: {e['received']}\nSubject: {e['subject']}\n\n{e['body']}"


def dumps(x) -> str:
    return json.dumps(x, indent=1)


def strict(schema: dict) -> dict:
    """Make a JSON schema acceptable to structured outputs: every object closed (additionalProperties false),
    and number limits (minimum, maximum) moved into the description, where the model still reads them."""
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                node["additionalProperties"] = False
            limits = [f"{k} {node.pop(k)}" for k in ("minimum", "maximum") if k in node]
            if limits:
                node["description"] = (node.get("description", "") + f" ({', '.join(limits)})").strip()
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(s)
    return s
