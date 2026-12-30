#!/usr/bin/env bash
# Everything for real: nine architectures on the 40 emails, then the Agent SDK, Managed Agents and Claude
# Code versions. Keeps a log of what happened.
#   bash scripts/run_real.sh            (from the project folder, with ANTHROPIC_API_KEY set)
# Expect roughly 30-45 minutes and about $10-15 of API usage in total.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
LOG=real_run.log
: > "$LOG"
step() { echo; echo "===== STEP $1: ${*:2}" | tee -a "$LOG"; local s=$(date +%s); "${@:2}" 2>&1 | tee -a "$LOG"; echo "STEP $1 exit=${PIPESTATUS[0]} seconds=$(( $(date +%s) - s ))" | tee -a "$LOG"; }

# Earlier outputs move aside (not deleted), so approvals from an old run don't count in this one.
if [ -d data/outbox ] || [ -f data/approvals.jsonl ]; then
  OLD=evals/old-$(date +%Y%m%d-%H%M%S); mkdir -p "$OLD"
  [ -d data/outbox ] && mv data/outbox "$OLD/"
  [ -f data/approvals.jsonl ] && mv data/approvals.jsonl "$OLD/"
fi

# Claude Code's project files travel as claude-dir/ and are copied into .claude/ here.
if [ -d claude-dir ]; then mkdir -p .claude && cp -R claude-dir/. .claude/; fi

step data $PY scripts/make_data.py
step tests $PY -m pytest -q
step smoke $PY evals/run_patterns.py --patterns P0,P1,P5 --limit 3 --judge --fail-on-error
if grep -q "^ERROR " "$LOG"; then echo "Smoke test failed; stopping before the full run." | tee -a "$LOG"; exit 1; fi
step all_nine $PY evals/run_patterns.py --judge --concurrency 4
step sdk $PY sdk/agent_sdk_support.py E-035 E-037 E-030 E-016 E-024
step managed $PY managed/managed_support.py --limit 12

if command -v claude >/dev/null; then
  ALLOW="mcp__fernway__lookup_account,mcp__fernway__list_charges,mcp__fernway__check_status,mcp__fernway__search_kb,mcp__fernway__get_article,mcp__fernway__submit_resolution,Read,Skill,Agent"
  step cc_skill claude -p "/resolve-email E-035" --permission-mode dontAsk --allowedTools "$ALLOW" --max-turns 20 --output-format text
  step cc_workflow claude -p "Run the triage-inbox workflow with args [\"E-013\", \"E-024\", \"E-030\", \"E-036\", \"E-016\", \"E-020\"] and report its result." --permission-mode dontAsk --allowedTools "$ALLOW,Workflow" --max-turns 20 --output-format text
  step cc_outbox ls data/outbox
  step cc_audit tail -8 data/audit/claude_code.jsonl
fi
echo "REAL_RUN_DONE" | tee -a "$LOG"
