#!/usr/bin/env python3
"""Generate training-only Laya briefs from one provider in bounded batches."""
from __future__ import annotations

import argparse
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


def _prompt(tier: str, count: int, contract: str, seed: str,
            boundary_pair: str | None = None, host_tools_required: bool | None = None) -> str:
    boundary_note = ""
    if boundary_pair == "mechanical-routine":
        boundary_note = "Make each task sit near the mechanical/routine boundary. Keep deterministic edits clearly mechanical; make routine examples require a small behavior decision or bounded diagnosis beyond an exact transformation."
    elif boundary_pair == "routine-strong":
        boundary_note = "Make each task sit near the routine/strong boundary. Routine examples must remain bounded under a clear contract; strong examples must require real cross-state, concurrency, restart/recovery, architecture, or broad-evidence reasoning. Do not use file count alone as the distinction."
    elif boundary_pair == "strong-security-critical":
        boundary_note = "Make each task sit near the strong/security-critical boundary. Strong examples may involve money-like or account-adjacent state but must not change a trust boundary. Security-critical examples must explicitly name the asset and enforcement property whose failure enables unauthorized access, identity confusion, secret disclosure, invalid proof, custody/payment loss, or bypass."
    elif boundary_pair == "host-tools-flag":
        boundary_note = ("Make each task sit near the host-tools capability boundary while keeping its tier strong. "
                         f"The intended host_tools_required value is {host_tools_required}. "
                         "For true, acceptance must require an indispensable device/emulator/browser/GUI/native build result. "
                         "For false, include similar platform terminology only as context and make source review/build logs sufficient; do not require host interaction.")
    if boundary_pair:
        boundary_note += " Write realistic, messy fleet-style briefs with multiple paragraphs, constraints, file paths, and explicit acceptance criteria. Use generic names and paths only."
    return f"""Create exactly {count} distinct synthetic task briefs for supervised training of a launch-time work-tier classifier.
Target tier for every example: {tier}.
Use this prospective contract only to shape the examples; never put tier names or classifier instructions inside task_text.

CONTRACT
{contract}

Requirements:
- Each brief must read like a real, self-contained task request with objective, relevant constraints, and acceptance criteria.
- Do not include answers, solutions, model names, provider names, tier labels, personal names, organization/repository handles, secrets, URLs, or real project identifiers.
- Avoid shallow keyword cues. For example, do not make every security brief use the word security or every host-tools brief say Flutter; describe the actual asset or indispensable validation.
- Vary domains, wording, length, and acceptance style. Keep each brief 80 to 300 words.
- Include both borderline and clear examples for the target tier, but do not make a brief ambiguous enough that a competent independent reviewer cannot label it from the brief alone.
- For host-tools target examples, the acceptance must require a native/device/browser/GUI/hardware result that source-only reasoning cannot provide. For other tiers, use host_tools_required=false unless the contract requires otherwise; report the capability flag separately.
- Do not make variants of one another. Use no repeated template with only nouns changed.
- Use seed {seed} as a diversity cue only; do not include it in the output.
{boundary_note}

Return JSON only: {{"examples":[{{"task_text":"...","host_tools_required":false}}]}}.
"""


def _run_codex(model: str, prompt: str, timeout: float) -> tuple[str, dict, int]:
    binary = shutil.which("codex")
    if not binary:
        raise RuntimeError("codex CLI not found")
    local_home = ROOT / "local/codex-home"
    env = os.environ.copy()
    env["CODEX_HOME"] = str(local_home if local_home.exists() else Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"))
    command = [binary, "exec", "--model", model, "-c", 'model_reasoning_effort="high"',
               "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral", "-C", "/private/tmp", "--json", "-"]
    started = time.monotonic()
    proc = subprocess.run(command, input=prompt, text=True, capture_output=True, env=env,
                          timeout=timeout, cwd="/private/tmp")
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
    if proc.returncode or not answer:
        raise RuntimeError((proc.stderr or proc.stdout or f"codex exit {proc.returncode}")[-2000:])
    return answer.strip(), usage, int((time.monotonic() - started) * 1000)


def _run_claude(model: str, prompt: str, timeout: float, budget: float) -> tuple[str, dict, int]:
    binary = shutil.which("claude")
    if not binary:
        raise RuntimeError("claude CLI not found")
    command = [binary, "-p", "--model", model, "--effort", "medium", "--output-format", "json",
               "--system-prompt", "Return only the requested JSON. Do not use tools or browse.",
               "--no-session-persistence", "--permission-prompts", "none", "--max-budget-usd", f"{budget:.2f}", prompt]
    started = time.monotonic()
    proc = subprocess.run(command, text=True, capture_output=True, timeout=timeout, cwd="/private/tmp")
    wall_ms = int((time.monotonic() - started) * 1000)
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        payload = {}
    usage = payload.get("modelUsage", {}).get(model, {})
    if proc.returncode or payload.get("is_error") or not payload.get("result"):
        raise RuntimeError(json.dumps({"error": payload.get("errors") or proc.stderr or "no answer",
                                       "usage": usage, "cost_usd": payload.get("total_cost_usd"), "wall_ms": wall_ms}))
    return str(payload["result"]).strip(), usage, wall_ms


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(text)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", choices=("codex", "claude"), required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--tier", choices=tuple(TIERS), required=True)
    ap.add_argument("--count", type=int, default=25)
    ap.add_argument("--batch-id", required=True)
    ap.add_argument("--boundary-pair", choices=("mechanical-routine", "routine-strong", "strong-security-critical", "host-tools-flag"))
    ap.add_argument("--host-tools-required", choices=("true", "false"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--claude-max-budget-usd", type=float, default=0.75)
    ap.add_argument("--timeout", type=float, default=240)
    args = ap.parse_args()
    if not 1 <= args.count <= 25:
        raise SystemExit("count must be between 1 and 25")
    if args.boundary_pair == "host-tools-flag" and args.host_tools_required is None:
        raise SystemExit("host-tools-flag boundary batches require --host-tools-required true|false")
    intended_host_tools = (args.host_tools_required == "true") if args.boundary_pair == "host-tools-flag" else (True if args.tier == "host-tools" else None)
    contract = (ROOT / "agentmail/research/layaroute/TIERS.md").read_text()
    prompt = _prompt(args.tier, args.count, contract, args.batch_id, args.boundary_pair, intended_host_tools)
    if args.provider == "codex":
        answer, usage, wall_ms = _run_codex(args.model, prompt, args.timeout)
        cost_usd = None
    else:
        answer, usage, wall_ms = _run_claude(args.model, prompt, args.timeout, args.claude_max_budget_usd)
        cost_usd = usage.get("costUSD")
    payload = _parse_json(answer)
    examples = payload.get("examples")
    if not isinstance(examples, list) or len(examples) != args.count:
        raise SystemExit(f"expected exactly {args.count} examples")
    rows = []
    for index, example in enumerate(examples, 1):
        text = sanitize_text(str(example.get("task_text", "")))
        if not 80 <= len(text) <= 4000:
            raise SystemExit(f"example {index} has invalid sanitized length {len(text)}")
        generated_host_flag = bool(example.get("host_tools_required"))
        expected_host_flag = intended_host_tools
        if args.boundary_pair and args.boundary_pair != "host-tools-flag":
            expected_host_flag = generated_host_flag
        if args.boundary_pair == "host-tools-flag" and generated_host_flag != intended_host_tools:
            raise SystemExit(f"example {index} did not follow requested host_tools_required flag")
        rows.append({"task_id": f"synthetic-{args.tier}-{args.provider}-{args.batch_id}-{index:02d}",
                     "task_text": text, "intended_tier": args.tier,
                     "host_tools_required": generated_host_flag,
                     "intended_host_tools_required": expected_host_flag,
                     "boundary_pair": args.boundary_pair,
                     "generator_provider": args.provider, "generator_model": args.model,
                     "batch_id": args.batch_id, "generation_usage": usage,
                     "generation_cost_usd": cost_usd, "generation_wall_ms": wall_ms,
                     "training_only": True})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"provider": args.provider, "model": args.model, "tier": args.tier,
                      "generated": len(rows), "usage": usage, "cost_usd": cost_usd, "wall_ms": wall_ms}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
