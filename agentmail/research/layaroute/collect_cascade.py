#!/usr/bin/env python3
"""Collect blind strong fallback decisions through the exact live cascade path.

Only cascade-inputs.jsonl (keys and sanitized briefs) is read. Gold, split files,
Laya features and outcomes are inaccessible through this program's data flow.
An interrupted run resumes from prompt/model-bound cache entries. No site policy
or launcher is changed. Raw provider error text is not printed.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
from laya_cascade import cached_infer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.inputs.read_text().splitlines() if line.strip()]
    for index, row in enumerate(rows):
        try:
            label = cached_infer(row["task_text"], args.output, args.timeout)
            if label["key"] != row["key"]:
                raise ValueError("input text/key mismatch")
        except Exception as exc:
            print(json.dumps({"error": type(exc).__name__, "completed": index,
                              "help": "Resolve inference availability, then rerun the same command to resume."}))
            return 1
        print(json.dumps({"completed": index + 1, "total": len(rows)}), file=sys.stderr, flush=True)
    print(json.dumps({"status": "complete", "rows": len(rows), "output": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
