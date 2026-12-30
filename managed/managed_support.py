"""A support team on Managed Agents: a coordinator and two specialists, each a saved agent, sharing one
sandbox. The coordinator works through a batch of emails and delegates to the specialists in their own
session threads. Everything they decide is written to /mnt/session/outputs and downloaded at the end.

    python managed/managed_support.py --limit 12

The data (accounts, status page, policy, help center, emails) is uploaded with the Files API and mounted
read-only into the session. Results are graded locally against the answer key.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evals.graders import grade  # noqa: E402
from support import world  # noqa: E402
from support.config import BIG, DATA, RUNS, SMALL  # noqa: E402
from patterns.common import ROLE, policy_rules  # noqa: E402

BETA = ["managed-agents-2026-04-01"]
UP = "/mnt/session/uploads/fernway"
FILES = {"accounts.json": DATA / "accounts.json", "status.json": DATA / "status.json",
         "policy.md": DATA / "policy.md", "emails.jsonl": None,
         **{f"kb/{p.name}": p for p in sorted((DATA / "kb").glob("*.md"))}}
SCHEMA = ('one JSON object per line: {"email_id": "...", "category": "billing|technical|account|feature_request|'
          'security", "actions": [{"type": "refund", "charge_id": "...", "amount": 0.0} | {"type": "credit", '
          '"amount": 0.0} | {"type": "kb", "article": "KB-1xx"} | {"type": "escalate", "team": "trust_safety"} | '
          '{"type": "feature_request", "summary": "..."}], "reply": "..."}')


COORDINATOR_PROMPT = (f"{ROLE}\nYou coordinate. The emails are in {UP}/emails.jsonl. For each email, delegate billing "
                      f"questions to the billing specialist and how-to questions to the help specialist; handle feature "
                      f"requests and security yourself (security: escalate only). Run independent emails in parallel. "
                      f"Write the decisions to /mnt/session/outputs/resolutions.jsonl as {SCHEMA}"
                      f"\n\n{policy_rules('P4', 'P5', 'P6')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=12)
    a = ap.parse_args()
    emails = world.emails()[: a.limit]
    client = anthropic.Anthropic()
    tmp = RUNS / "managed-upload"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "emails.jsonl").write_text("".join(json.dumps({k: e[k] for k in ("id", "from", "subject", "body",
                                                         "received")}) + "\n" for e in emails))   # no labels
    FILES["emails.jsonl"] = tmp / "emails.jsonl"

    tools = [{"type": "agent_toolset_20260401"}]
    billing = client.beta.agents.create(
        name="Fernway billing specialist", model=BIG, tools=tools,
        description="Decides duplicate charges, refunds after cancelling and outage credits for one email.",
        system=f"{ROLE}\nYou are the billing specialist. Read {UP}/accounts.json and {UP}/status.json. Apply these "
               f"rules exactly and answer with the actions (charge IDs and amounts) and one line of reasoning."
               f"\n\n{policy_rules('P1', 'P2', 'P3', 'P4')}")
    helper = client.beta.agents.create(
        name="Fernway help specialist", model=SMALL, tools=tools,
        description="Finds the help article for how-to and sign-in questions in one email.",
        system=f"{ROLE}\nYou are the help specialist. The help center is in {UP}/kb/. Answer with the article ID "
               f"for each question and the steps in one sentence.\n\n{policy_rules('P7')}")
    coordinator = client.beta.agents.create(
        name="Fernway support coordinator", model=BIG, tools=tools,
        description="Works through a batch of support emails and delegates to specialists.",
        system=COORDINATOR_PROMPT,
        multiagent={"type": "multiagent_20261001",
                    "subagents": {"type": "enabled", "inline_agents": {"type": "disabled"},
                                  "predefined_agents": [{"type": "agent", "id": billing.id},
                                                        {"type": "agent", "id": helper.id}]}})
    env = client.beta.environments.create(name="fernway-support", config={
        "type": "cloud", "networking": {"type": "limited", "allow_package_managers": False}})

    resources = []
    for name, path in FILES.items():
        f = client.files.upload(file=Path(path))
        resources.append({"type": "file", "file_id": f.id, "mount_path": f"{UP}/{name}"})
    session = client.beta.sessions.create(agent=coordinator.id, environment_id=env.id, resources=resources,
                                          title=f"Fernway inbox, {len(emails)} emails")
    print(f"coordinator {coordinator.id}, session {session.id}", flush=True)

    t0 = time.time()
    with client.beta.sessions.events.stream(session.id) as stream:
        client.beta.sessions.events.send(session.id, events=[{"type": "user.message", "content": [
            {"type": "text", "text": f"Resolve all {len(emails)} emails in {UP}/emails.jsonl."}]}])
        for event in stream:
            if event.type == "session.status_idle":
                break
            if event.type == "session.status_terminated":
                print("session terminated", flush=True)
                break
    print(f"finished in {time.time() - t0:.0f}s", flush=True)

    threads = list(client.beta.sessions.threads.list(session.id))
    print(f"{len(threads)} session threads (coordinator + specialists)")
    out = None
    for f in client.beta.files.list(scope_id=session.id, betas=BETA):
        if f.filename.endswith("resolutions.jsonl"):
            out = client.files.download(f.id).text()
    if out is None:
        print("no resolutions.jsonl written; read the session log with client.beta.sessions.events.list")
        return
    got = {}
    for line in out.splitlines():
        if line.strip():
            r = json.loads(line)
            got[r["email_id"]] = r
    ok = crit = 0
    for e in emails:
        g = grade(got.get(e["id"]), e["label"])
        ok += g["resolved"]
        crit += bool(g["critical"])
        if not g["resolved"]:
            print(f"  {e['id']}: missing {g['missing']} extra {g['extra']} {g['critical'] or ''}")
    print(f"resolved {ok}/{len(emails)}, critical {crit}")
    (RUNS / f"managed-{session.id}.jsonl").write_text(out)


if __name__ == "__main__":
    main()
