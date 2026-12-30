# AI Agent Architectures and Design Patterns: companion code

Nine ways to arrange Claude for one job, each run on the same 40 support emails and scored on the same
answer key. The job: resolve support email for **Fernway**, a made-up invoicing app, under a written refund
and escalation policy.

Everything uses Claude: the Claude API (Python), the Claude Agent SDK, Claude Managed Agents and Claude Code.

## Quick start

```bash
pip install -r requirements.txt
python scripts/make_data.py               # the practice world: accounts, status page, policy, help center, 40 emails
python -m pytest -q                       # offline: every architecture runs against a fake client
export ANTHROPIC_API_KEY=...              # your own key, from your environment
python evals/run_patterns.py --patterns P0,P5 --limit 5
python evals/run_patterns.py --judge      # all nine, all 40 emails, replies scored by an Opus judge
```

`python evals/run_patterns.py --fake` rehearses the whole run offline with canned answers.

## The nine architectures

| | Architecture | Who decides the steps | File |
|---|---|---|---|
| P0 | Single call (augmented LLM) | code | `patterns/p0_single_call.py` |
| P1 | Prompt chaining with gates | code | `patterns/p1_chaining.py` |
| P2 | Routing | code, after one classification | `patterns/p2_routing.py` |
| P3 | Parallel sections + guardrail | code | `patterns/p3_parallel.py` |
| P4 | Evaluator-optimizer | code loop, model judges | `patterns/p4_evaluator.py` |
| P5 | Single agent with tools | model | `patterns/p5_agent.py` |
| P6 | Orchestrator-workers | model plans, workers in parallel | `patterns/p6_orchestrator.py` |
| P7 | Manager with specialists as tools | model | `patterns/p7_manager.py` |
| P8 | Single agent with skills loaded on demand | model | `patterns/p8_skills.py`, `skills/` |

Every architecture returns the same thing (a category, actions, a reply) and passes the same gate in code:
refunds and credits over $100 and every escalation wait for a person (`support/resolution.py`).

## What gets measured

`evals/run_patterns.py` runs each architecture on each email with its own meter and records:

- **resolved**: right category and exactly the right actions (refunds by charge and amount, credits, help
  articles, escalations, feature requests)
- **2-issue**: the same, on the six emails that ask two different things
- **critical**: overpaying, refunding the wrong charge, missing an escalation, or paying out on a security email
- **reply**: 1 to 5 from an Opus judge (with `--judge`; the judge's cost isn't counted)
- **$/email**, **p50/p95 seconds**, **model calls per email**

The answer key is not hand-written: each email lists what the customer asks for, and `scripts/make_data.py`
applies the written policy to the account data to get the right answer.

## The same team on each Claude surface

| Layer | File | What it shows |
|---|---|---|
| Claude API | `patterns/` | each architecture written out in plain Python |
| MCP server | `support_mcp/server.py` | the tools, served once for every client |
| Agent SDK | `sdk/agent_sdk_support.py` | P7 with SDK subagents (`AgentDefinition`), depth and budget caps |
| Managed Agents | `managed/managed_support.py` | a coordinator and two saved specialist agents (`multiagent_20261001`) sharing one sandbox |
| Claude Code | `.claude/` (shipped as `claude-dir/`) | subagents, the `resolve-email` skill, the `triage-inbox` workflow, hooks |

To install the Claude Code files: `mkdir -p .claude && cp -R claude-dir/. .claude/`, then in Claude Code
run `/resolve-email E-035`, or ask it to run the `triage-inbox` workflow.

## Run everything for real

```bash
bash scripts/run_real.sh
```

Runs the tests, all nine architectures on all 40 emails, the Agent SDK, Managed Agents and Claude Code
versions, and keeps a log in `real_run.log`. Expect 30 to 45 minutes and roughly $10 to $15 of API usage.

## Models and prices

Set in `support/config.py`: `claude-sonnet-5-5` for decisions, `claude-haiku-5-5` for classification and
replies, `claude-opus-5-5` as the judge. Override with `ARCH_BIG_MODEL` and `ARCH_SMALL_MODEL`. Prices
used for cost are per million tokens (input/output): Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5
$0.10/$0.50 (checked 16 December 2026; see the Claude pricing page for current figures).

## Further reading

- Anthropic, *Building effective agents*
- Anthropic, *How we built our multi-agent research system*
- Claude blog, *Building multi-agent systems: when and how* and *When to fold subagents into your main agent loop*
- Claude docs: Agent SDK subagents; Managed Agents multiagent sessions; Claude Code subagents, skills, hooks and dynamic workflows
- OpenAI, *A practical guide to building agents* (concepts: manager vs decentralized handoffs)
- Google Cloud, *Choose a design pattern for your agentic AI system* (concepts: sequential, parallel, loop, coordinator, human-in-the-loop)
