"""PreToolUse hook on submit_resolution: rules no model can talk its way past.

- A decision that escalates to trust and safety can't also pay out (policy P5).
- No single refund or credit over $2,000: no Fernway charge is that large, so it's a mistake.
Exit code 2 blocks the call and shows the message to Claude, which can fix and resubmit.
"""
import json
import sys

event = json.load(sys.stdin)
actions = event.get("tool_input", {}).get("actions", []) or []
money = [a for a in actions if a.get("type") in ("refund", "credit")]
if money and any(a.get("type") == "escalate" for a in actions):
    print("Blocked: an escalated email gets no refund or credit. Submit the escalation alone.", file=sys.stderr)
    sys.exit(2)
if any(float(a.get("amount", 0) or 0) > 2000 for a in money):
    print("Blocked: no refund or credit can exceed $2,000. Check the charge amount.", file=sys.stderr)
    sys.exit(2)
