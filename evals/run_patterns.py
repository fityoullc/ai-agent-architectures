"""Run architectures over the support emails and record everything: decision, grade, cost, time, calls.

    python evals/run_patterns.py                         # all nine, all 40 emails
    python evals/run_patterns.py --patterns P0,P5 --limit 10 --judge

Each (pattern, email) gets its own meter, so cost and calls are per email. Emails run a few at a time.
Results go to evals/runs/<timestamp>/<pattern>.jsonl; then the scoreboard is printed and saved.
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import anthropic  # noqa: E402

from evals.graders import grade, judge_reply  # noqa: E402
from evals.scoreboard import scoreboard  # noqa: E402
from patterns import PATTERNS  # noqa: E402
from support import world  # noqa: E402
from support.config import RUNS  # noqa: E402
from support.llm import LLM, Meter  # noqa: E402
from support.resolution import gate, write_outbox  # noqa: E402


def one(pid, email, client, judge, run_id=""):
    llm = LLM(client, Meter())
    t0 = time.perf_counter()
    try:
        out = PATTERNS[pid].run(email, llm)
        error = None
    except Exception as e:                         # a crash is a result too: record it, keep going
        out, error = {"resolution": None, "trace": []}, f"{type(e).__name__}: {e}"
    seconds = time.perf_counter() - t0
    res = out["resolution"]
    if res:
        res = write_outbox(f"{pid}-{email['id']}", gate(res, email["id"], f"{pid}@{run_id}"))
    g = grade(res, email["label"])
    row = {"pattern": pid, "email": email["id"], "kinds": email["kinds"], "seconds": round(seconds, 2),
           "usd": round(llm.meter.usd, 6), "calls": llm.meter.calls, "tokens": llm.meter.tokens, "grade": g,
           "resolution": res, "trace": out.get("trace"), "error": error}
    if judge and res:
        jl = LLM(client, Meter())                  # the judge's cost is not the architecture's cost
        try:
            row["judge"] = judge_reply(jl, email, email["label"], res.get("reply", ""))
        except Exception as e:                     # a failed judgement mustn't lose the run
            row["judge_error"] = f"{type(e).__name__}: {e}"
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--patterns", default=",".join(PATTERNS))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="", help="comma-separated email IDs")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--fail-on-error", action="store_true", help="exit 3 if any email raised an error")
    ap.add_argument("--fake", action="store_true", help="offline rehearsal with canned answers, no API calls")
    args = ap.parse_args()

    emails = world.emails()
    if args.only:
        emails = [e for e in emails if e["id"] in args.only.split(",")]
    if args.limit:
        emails = emails[: args.limit]
    out_dir = RUNS / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.fake:
        from tests.fake import FakeClient
        client = FakeClient()
    else:
        client = anthropic.Anthropic(max_retries=6)
    for pid in args.patterns.split(","):
        t0 = time.time()
        with ThreadPoolExecutor(args.concurrency) as pool:
            rows = list(pool.map(lambda e: one(pid, e, client, args.judge, out_dir.name), emails))
        with open(out_dir / f"{pid}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        ok = sum(r["grade"]["resolved"] for r in rows)
        crit = sum(bool(r["grade"]["critical"]) for r in rows)
        print(f"{pid} {PATTERNS[pid].NAME:<22} resolved {ok}/{len(rows)}  critical {crit}  "
              f"${sum(r['usd'] for r in rows):.3f}  {time.time() - t0:.0f}s", flush=True)
    print()
    print(scoreboard(out_dir))
    print(f"\nSaved to {out_dir}")
    errors = [json.loads(line) for f in out_dir.glob("*.jsonl") for line in open(f)]
    errors = [r for r in errors if r["error"] or r.get("judge_error")]
    for r in errors[:5]:
        print(f"ERROR {r['pattern']} {r['email']}: {r['error'] or r['judge_error']}")
    if args.fail_on_error and errors:
        sys.exit(3)


if __name__ == "__main__":
    main()
