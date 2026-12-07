#!/usr/bin/env python3
"""Independently label one synthetic-brief batch with the other provider."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
from laya_contract import TIERS, sanitize_text  # noqa: E402


def _codex(model: str, prompt: str, timeout: float) -> tuple[str, dict, int]:
    binary = shutil.which("codex")
    if not binary:
        raise RuntimeError("codex CLI not found")
    local_home = ROOT / "local/codex-home"
    env = os.environ.copy()
    env["CODEX_HOME"] = str(local_home if local_home.exists() else Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"))
    command = [binary, "exec", "--model", model, "-c", 'model_reasoning_effort="high"', "--sandbox", "read-only",
               "--skip-git-repo-check", "--ephemeral", "-C", "/private/tmp", "--json", "-"]
    start = time.monotonic()
    proc = subprocess.run(command, input=prompt, text=True, capture_output=True, env=env, timeout=timeout, cwd="/private/tmp")
    text, usage = "", {}
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "item.completed" and event.get("item", {}).get("type") == "agent_message":
            text += event["item"].get("text", "")
        if event.get("type") == "turn.completed":
            usage = event.get("usage", {})
    if proc.returncode or not text:
        raise RuntimeError((proc.stderr or proc.stdout or f"codex exit {proc.returncode}")[-1500:])
    return text.strip(), usage, int((time.monotonic() - start) * 1000)


def _claude(model: str, prompt: str, timeout: float, budget: float) -> tuple[str, dict, int, float | None]:
    binary = shutil.which("claude")
    if not binary:
        raise RuntimeError("claude CLI not found")
    command = [binary, "-p", "--model", model, "--effort", "medium", "--output-format", "json",
               "--system-prompt", "Apply only the provided contract; return JSON and do not use tools or browse.",
               "--no-session-persistence", "--permission-prompts", "none", "--max-budget-usd", f"{budget:.2f}", prompt]
    start = time.monotonic()
    proc = subprocess.run(command, text=True, capture_output=True, timeout=timeout, cwd="/private/tmp")
    wall_ms = int((time.monotonic() - start) * 1000)
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        payload = {}
    usage = payload.get("modelUsage", {}).get(model, {})
    cost = payload.get("total_cost_usd")
    if proc.returncode or payload.get("is_error") or not payload.get("result"):
        raise RuntimeError(json.dumps({"error": payload.get("errors") or proc.stderr or "no labels",
                                       "usage": usage, "cost_usd": cost, "wall_ms": wall_ms}))
    return str(payload["result"]).strip(), usage, wall_ms, cost


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generator-provider", choices=("codex", "claude"), required=True)
    ap.add_argument("--labeler-provider", choices=("codex", "claude"), required=True)
    ap.add_argument("--labeler-model", required=True)
    ap.add_argument("--drafts", type=Path, required=True)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--claude-max-budget-usd", type=float, default=0.75)
    ap.add_argument("--timeout", type=float, default=240)
    args = ap.parse_args()
    if not 1 <= args.limit <= 25:
        raise SystemExit("limit must be between 1 and 25")
    drafts = [json.loads(line) for line in args.drafts.read_text().splitlines() if line.strip()]
    selected = [row for row in drafts if row.get("generator_provider") == args.generator_provider]
    batch = selected[args.offset:args.offset + args.limit]
    if not batch:
        raise SystemExit("no drafts in requested provider/offset batch")
    if any(row.get("generator_model") == args.labeler_model for row in batch):
        raise SystemExit("synthetic labeler must use a different model from the writer")
    contract = (ROOT / "agentmail/research/layaroute/TIERS.md").read_text()
    public = [{"key": hashlib.sha256(row["task_id"].encode()).hexdigest()[:20],
               "task_text": sanitize_text(row["task_text"])} for row in batch]
    prompt = ("Independently classify each synthetic first brief using the complete prospective tier contract below. "
              "Use only task_text. Do not infer from intended labels, generator/provider/model, or batch order. "
              "For each key return one tier, whether host/device/browser/GUI/native validation is indispensable to acceptance, and a short evidence-based reason. "
              "Return JSON only as "
              '{"labels":[{"key":"...","tier":"...","host_tools_required":false,"reason":"..."}]}.'
              "\n\nCONTRACT\n" + contract + "\n\nBRIEFS\n" + json.dumps(public, ensure_ascii=False))
    if args.labeler_provider == "claude":
        answer, usage, wall_ms, cost = _claude(args.labeler_model, prompt, args.timeout, args.claude_max_budget_usd)
    else:
        answer, usage, wall_ms = _codex(args.labeler_model, prompt, args.timeout)
        cost = None
    result = json.loads(answer.strip().split("\n", 1)[1].rsplit("```", 1)[0] if answer.strip().startswith("```") else answer)
    labels = {x.get("key"): x for x in result.get("labels", [])}
    if set(labels) != {x["key"] for x in public}:
        raise SystemExit("label coverage mismatch")
    args.labels.parent.mkdir(parents=True, exist_ok=True)
    with args.labels.open("a") as stream:
        for row, brief in zip(batch, public):
            label = labels[brief["key"]]
            tier = label.get("tier")
            if tier not in TIERS:
                raise SystemExit(f"invalid tier for {row['task_id']}")
            host_flag = label.get("host_tools_required")
            if type(host_flag) is not bool:
                raise SystemExit(f"invalid host_tools_required flag for {row['task_id']}")
            tier_agreement = tier == row.get("intended_tier")
            expected_host_flag = row.get("intended_host_tools_required")
            flag_agreement = expected_host_flag is None or host_flag == expected_host_flag
            agreed = tier_agreement and flag_agreement
            stream.write(json.dumps({**row, "task_text": brief["task_text"], "tier": tier,
                "labeler_provider": args.labeler_provider, "labeler_model": args.labeler_model,
                "labeler_host_tools_required": host_flag,
                "label_reason": str(label.get("reason", ""))[:500], "agreement": agreed,
                "agreement_tier": tier_agreement, "agreement_host_tools_flag": flag_agreement,
                "label_usage": usage, "label_cost_usd": cost, "label_wall_ms": wall_ms},
                ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"generator_provider": args.generator_provider, "labeler_provider": args.labeler_provider,
                      "labeler_model": args.labeler_model, "labeled": len(batch),
                      "agreement": sum(labels[brief["key"]].get("tier") == row.get("intended_tier") and
                                       (row.get("intended_host_tools_required") is None or labels[brief["key"]].get("host_tools_required") == row.get("intended_host_tools_required"))
                                       for row, brief in zip(batch, public)),
                      "usage": usage, "cost_usd": cost, "wall_ms": wall_ms}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
