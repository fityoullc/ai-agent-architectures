"""Turn a run folder into one table: one row per architecture.

    python evals/scoreboard.py evals/runs/<timestamp>
"""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from patterns import PATTERNS  # noqa: E402


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else 0


def summarize(rows):
    n = len(rows)
    multi = [r for r in rows if len(r["kinds"]) > 1]
    judged = [r["judge"]["score"] for r in rows if r.get("judge")]
    return {
        "emails": n,
        "resolved": sum(r["grade"]["resolved"] for r in rows) / n,
        "multi_issue_resolved": (sum(r["grade"]["resolved"] for r in multi) / len(multi)) if multi else None,
        "critical": sum(bool(r["grade"]["critical"]) for r in rows),
        "reply_score": round(statistics.mean(judged), 2) if judged else None,
        "usd_per_email": sum(r["usd"] for r in rows) / n,
        "p50_s": pct([r["seconds"] for r in rows], 0.5),
        "p95_s": pct([r["seconds"] for r in rows], 0.95),
        "calls_per_email": sum(r["calls"] for r in rows) / n,
        "errors": sum(bool(r["error"]) for r in rows),
    }


def scoreboard(run_dir: Path) -> str:
    rows, summary = [], {}
    for pid in PATTERNS:
        f = Path(run_dir) / f"{pid}.jsonl"
        if f.exists():
            summary[pid] = summarize([json.loads(line) for line in open(f)])
    (Path(run_dir) / "scoreboard.json").write_text(json.dumps(summary, indent=1))
    head = f"{'':4}{'architecture':<22}{'resolved':>9}{'2-issue':>8}{'critical':>9}{'reply':>6}{'$/email':>9}{'p50 s':>7}{'p95 s':>7}{'calls':>6}"
    rows.append(head)
    for pid, s in summary.items():
        multi = f"{s['multi_issue_resolved']:.0%}" if s["multi_issue_resolved"] is not None else "-"
        reply = f"{s['reply_score']:.1f}" if s["reply_score"] else "-"
        rows.append(f"{pid:<4}{PATTERNS[pid].NAME:<22}{s['resolved']:>9.0%}{multi:>8}{s['critical']:>9}{reply:>6}"
                    f"{s['usd_per_email']:>9.4f}{s['p50_s']:>7.1f}{s['p95_s']:>7.1f}{s['calls_per_email']:>6.1f}")
    return "\n".join(rows)


if __name__ == "__main__":
    print(scoreboard(Path(sys.argv[1])))
