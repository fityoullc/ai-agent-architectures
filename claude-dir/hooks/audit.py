"""PostToolUse hook: every call to the Fernway systems from Claude Code goes to an audit log."""
import json
import sys
import time
from pathlib import Path

event = json.load(sys.stdin)
log = Path(__file__).resolve().parents[2] / "data" / "audit" / "claude_code.jsonl"
log.parent.mkdir(parents=True, exist_ok=True)
with open(log, "a") as f:
    f.write(json.dumps({"ts": time.time(), "session": event.get("session_id"), "agent": event.get("agent_type"),
                        "tool": event.get("tool_name"), "input": event.get("tool_input")}) + "\n")
