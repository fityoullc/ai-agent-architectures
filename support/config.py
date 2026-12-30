"""One place for models, prices, paths and limits.

Pin exact model IDs: an alias can move to a new model under you; an ID can't.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("ARCH_DATA", ROOT / "data"))
OUTBOX = DATA / "outbox"            # resolutions submitted by the Agent SDK, Claude Code and MCP runs
APPROVALS = DATA / "approvals.jsonl"  # refunds and credits waiting for a person
RUNS = ROOT / "evals" / "runs"      # one JSON file per pattern run
SKILLS = ROOT / "skills"            # skills the folded single agent loads on demand

BIG = os.environ.get("ARCH_BIG_MODEL", "claude-sonnet-5-5")      # judgment: billing, planning, agents
SMALL = os.environ.get("ARCH_SMALL_MODEL", "claude-haiku-5-5")   # narrow steps: classify, extract, write
JUDGE = "claude-opus-5-5"                                        # grades reply quality against a rubric

# USD per million tokens (input, output). Checked against the pricing page on 16 December 2026:
# https://platform.claude.com/docs/en/about-claude/pricing  (Haiku 5.5 price is for prompts up to 100k tokens)
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

APPROVAL_OVER = 100.00   # any refund or credit above this waits for a person (policy rule P4)
MAX_STEPS = 12           # model calls in one agent loop
MAX_ROUNDS = 3           # draft-critique rounds in the evaluator-optimizer


def cost(model: str, input_tokens: int, output_tokens: int) -> float:
    i, o = PRICES[model]
    return (input_tokens * i + output_tokens * o) / 1_000_000
