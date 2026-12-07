#!/usr/bin/env python3
"""Run one provider/model across selected synthetic benchmark questions.

Answers and usage receipts are appended to ignored local/laya/bench/results.jsonl.
The harness does not grade results; grading must use the other provider.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path


def make_prompt(question: dict) -> str:
    prompt = (
        "You are answering one synthetic model-tier benchmark. Do not browse, run tools, "
        "or modify files. Answer only the task, concisely.\n\n"
        + question["question"]
    )
    if question.get("context"):
        prompt += "\n\nFixture:\n" + question["context"]
    return prompt


def codex(model: str, prompt: str, timeout: float) -> tuple[str, dict, int]:
    binary = shutil.which("codex")
    if not binary:
        raise RuntimeError("codex CLI not found")
    root = Path(__file__).resolve().parents[3]
    local_home = root / "local/codex-home"
    env = os.environ.copy()
    env["CODEX_HOME"] = str(local_home if local_home.exists() else Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"))
    command = [binary, "exec", "--model", model, "--sandbox", "read-only", "--skip-git-repo-check",
               "--ephemeral", "-C", "/private/tmp", "--json", prompt]
    started = time.monotonic()
    proc = subprocess.run(command, text=True, capture_output=True, env=env, timeout=timeout)
    wall_ms = int((time.monotonic() - started) * 1000)
    answer, usage = "", {}
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "item.completed" and event.get("item", {}).get("type") == "agent_message":
            answer += event["item"].get("text", "")
        if event.get("type") == "turn.completed":
            usage = event.get("usage", {})
    if proc.returncode and not answer:
        raise RuntimeError((proc.stderr or proc.stdout or f"codex exit {proc.returncode}")[-1200:])
    return answer.strip(), {"input_tokens": usage.get("input_tokens"),
                            "output_tokens": usage.get("output_tokens"),
                            "cached_input_tokens": usage.get("cached_input_tokens")}, wall_ms


def claude(model: str, prompt: str, timeout: float, max_budget_usd: float) -> tuple[str, dict, int]:
    binary = shutil.which("claude")
    if not binary:
        raise RuntimeError("claude CLI not found")
    system = "You are answering one synthetic benchmark. Do not use tools or browse; answer only the task concisely."
    command = [binary, "-p", "--model", model, "--effort", "medium", "--system-prompt", system,
               "--output-format", "json", "--no-session-persistence", "--permission-prompts", "none",
               "--max-budget-usd", f"{max_budget_usd:.2f}", prompt]
    started = time.monotonic()
    # Benchmark inference is isolated from the repository and its agent
    # instructions. The prompt already contains the complete synthetic task.
    proc = subprocess.run(command, text=True, capture_output=True, timeout=timeout, cwd="/private/tmp")
    wall_ms = int((time.monotonic() - started) * 1000)
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        payload = {}
    model_usage = payload.get("modelUsage", {}).get(model, {})
    usage = {
        "input_tokens": model_usage.get("inputTokens"),
        "output_tokens": model_usage.get("outputTokens"),
        "cache_read_input_tokens": model_usage.get("cacheReadInputTokens"),
        "cache_creation_input_tokens": model_usage.get("cacheCreationInputTokens"),
        "cost_usd": model_usage.get("costUSD", payload.get("total_cost_usd")),
    }
    answer = payload.get("result", "")
    if proc.returncode or payload.get("is_error") or not answer:
        reason = payload.get("errors") or proc.stderr or payload.get("subtype") or "no answer"
        raise RuntimeError(json.dumps({"reason": reason, "usage": usage, "wall_ms": wall_ms}))
    return str(answer).strip(), usage, wall_ms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=("codex", "claude"), required=True)
    ap.add_argument("--model", action="append", required=True)
    ap.add_argument("--question", action="append", help="Q1 through Q5; default all")
    ap.add_argument("--questions", type=Path, required=True)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--timeout", type=float, default=180)
    ap.add_argument("--claude-max-budget-usd", type=float, default=1.00,
                    help="per-answer cap; weekly provider cap is monitored separately")
    args = ap.parse_args()
    questions = json.loads(args.questions.read_text())
    selected = {q for q in (args.question or [q["id"] for q in questions])}
    rows = [q for q in questions if q["id"] in selected]
    call = codex if args.provider == "codex" else claude
    args.results.parent.mkdir(parents=True, exist_ok=True)
    for model in args.model:
        for question in rows:
            started = time.monotonic()
            row = {"provider": args.provider, "model": model, "question_id": question["id"],
                   "tier": question["tier"], "answer": None, "score": None, "status": "error",
                   "wall_ms": None, "usage": {}, "error": None}
            try:
                if args.provider == "claude":
                    answer, usage, wall_ms = call(model, make_prompt(question), args.timeout, args.claude_max_budget_usd)
                else:
                    answer, usage, wall_ms = call(model, make_prompt(question), args.timeout)
                row.update(answer=answer, usage=usage, wall_ms=wall_ms, status="ok")
            except Exception as exc:
                error_text = str(exc)
                # Preserve provider-reported usage/cost on budget-capped or
                # otherwise failed attempts so the ledger accounts for spend.
                try:
                    detail = json.loads(error_text)
                except ValueError:
                    detail = {}
                if isinstance(detail, dict):
                    row["usage"] = detail.get("usage") or {}
                    row["error"] = json.dumps(detail, ensure_ascii=False)[:1500]
                else:
                    row["error"] = error_text[:1500]
                row["wall_ms"] = int((time.monotonic() - started) * 1000)
                error_text = row["error"].lower()
                if any(term in error_text for term in ("unknown model", "model not found", "not available", "unsupported model")):
                    row["status"] = "unavailable"
                elif "refus" in error_text:
                    row["status"] = "refused"
            with args.results.open("a") as fh:
                fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            print(json.dumps({"provider": args.provider, "model": model,
                              "question_id": question["id"], "status": row["status"],
                              "wall_ms": row["wall_ms"], "usage": row["usage"],
                              "error": row["error"]}, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
