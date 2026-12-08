"""Bounded phase-4 launch advice and private, brief-free outcome evidence.

The launcher calls compute in a disposable process group. Only the validated
security decision can become advice; no prediction selects a model or runtime.
Heavy inference imports stay inside the worker. No training datasets are read.
"""
from __future__ import annotations

from datetime import datetime, timezone
from contextlib import redirect_stdout
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
FREEZE_SHA = "459120b1952c02bf087e484019e4d5105048f686815e31d2958aa2e6ca27686e"
TIMEOUT = 20.0
ADVICE = "Laya: likely security-critical - consider the strongest model (advice only)"


def data_directory():
    return Path(os.environ.get("LAYA_DATA_DIR") or ROOT / "local/laya")


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def unavailable(reason, heads=None, floor_hit=None):
    # Reasons are fixed codes, never exception/provider text containing a brief.
    return {"status": "laya unavailable", "reason": reason,
            "security_critical": None, "heads": heads, "cascade": None,
            "floor_hit": floor_hit, "advisory_only": True}


def mode(policy):
    value = policy.get("laya_mode", "shadow")
    return value if value in {"off", "shadow", "advisory"} else "shadow"


def advice(result):
    return ADVICE if (result.get("laya_mode") == "advisory"
                     and result.get("status") == "available"
                     and result.get("security_critical") is True) else None


def _python(data):
    for candidate in (data / ".venv/bin/python", ROOT / "local/.venv/bin/python"):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _run_worker(seat, data):
    env = dict(os.environ, LAYA_DATA_DIR=str(data), HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    if seat.get("codex_home"):
        env["CODEX_HOME"] = str(seat["codex_home"])
    proc = subprocess.Popen([_python(data), str(Path(__file__).resolve()), "--infer"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, env=env,
                            start_new_session=True)
    try:
        stdout, _ = proc.communicate(json.dumps({"brief": seat.get("description") or ""}),
                                     timeout=TIMEOUT)
        if proc.returncode or len(stdout) > 65536:
            return unavailable("worker_failed")
        value = json.loads(stdout)
        if not isinstance(value, dict) or value.get("status") not in {"available", "laya unavailable"}:
            return unavailable("invalid_response")
        return safe_result(value)
    finally:
        # Kill descendants too, including an in-flight provider, on success or timeout.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()


def clean_heads(heads):
    clean_heads = {}
    for key in ("security", "strength", "host"):
        head = heads[key]
        p, confidence = head["probability"], head["confidence"]
        if any(type(n) not in (float, int) or not math.isfinite(n) or not 0 <= n <= 1 for n in (p, confidence)):
            raise ValueError("invalid confidence")
        if type(head["answer"]) is not bool:
            raise ValueError("invalid head")
        clean_heads[key] = {"answer": head["answer"], "probability": p, "confidence": confidence}
    return clean_heads


def safe_result(value):
    """Allowlist all persisted worker fields; never serialize arbitrary responses."""
    if value.get("status") != "available":
        reason = value.get("reason")
        return unavailable(reason if reason in {"missing_artifacts", "identity_mismatch", "inference_failed",
                                               "cascade_unavailable", "provider_missing"} else "worker_failed",
                           clean_heads(value["heads"]) if value.get("heads") is not None else None,
                           value.get("floor_hit") if type(value.get("floor_hit")) is bool else None)
    if type(value.get("security_critical")) is not bool or type(value.get("floor_hit")) is not bool:
        raise ValueError("invalid decision")
    heads = clean_heads(value["heads"])
    cascade = value.get("cascade")
    if cascade is not None:
        from laya_phase4_cascade import MODEL, EFFORT, validate
        answer = {k: cascade[k] for k in ("key", "tier", "confidence", "host_tools_required")}
        if not isinstance(answer["key"], str) or not re.fullmatch(r"[0-9a-f]{64}", answer["key"]):
            raise ValueError("invalid cascade key")
        validate(answer, answer["key"])
        cascade = {**answer, "model": MODEL, "effort": EFFORT}
    return {"status": "available", "security_critical": value["security_critical"],
            "heads": heads, "cascade": cascade, "floor_hit": value["floor_hit"],
            "advisory_only": True, "reason": None}


def compute(seat, policy):
    start = time.monotonic()
    selected = mode(policy)
    value = unavailable("disabled")
    if selected == "off":
        value["status"] = "off"
    else:
        try:
            value = _run_worker(seat, data_directory())
        except subprocess.TimeoutExpired:
            value = unavailable("timeout")
        except Exception:
            value = unavailable("worker_failed")
    return {**value, "laya_mode": selected, "latency_ms": round((time.monotonic() - start) * 1000)}


def infer(brief):
    """Use the exact selected weights, input contract, device, floor and cascade."""
    import shutil
    from laya_multitask import FLOOR_SHA, needed, decide
    from laya_safety import security_floor_evidence
    data = data_directory()
    freeze = data / "phase4/build-checkpointed-1208/frozen-router.json"
    if not freeze.is_file():
        return unavailable("missing_artifacts")
    try:
        if digest(freeze) != FREEZE_SHA:
            raise ValueError("freeze")
        config = json.loads(freeze.read_text())
        req = config["request"]
        # Only runtime dependencies and selected artifacts matter at launch.
        # No training/validation rows, alternate candidates or model map are read.
        for name in ("laya_multitask.py", "laya_safety.py", "laya_contract.py", "laya_cascade.py",
                     "laya_phase4_cascade.py"):
            relative = "agentmail/lib/" + name
            if digest(ROOT / relative) != req["sources"][relative]:
                raise ValueError("source")
        for relative in ("agentmail/research/layaroute/phase4_train.py",
                         "agentmail/research/layaroute/PHASE4-RUBRIC.md"):
            if digest(ROOT / relative) != req["sources"][relative]:
                raise ValueError("source")
        if digest(ROOT / "agentmail/lib/laya_safety.py") != FLOOR_SHA:
            raise ValueError("floor")
        if config["choice"] != {"lr": 1e-5, "epochs": 3, "metadata": False} or config["prediction_device"] != "mps":
            raise ValueError("selected contract")
        for name, expected in req["checkpoint_files"].items():
            if digest(Path(req["base_checkpoint"]) / name) != expected:
                raise ValueError("base checkpoint")
        name = "lr1e-05-meta0/epoch-3.pt"
        checkpoint = freeze.parent / name
        if digest(checkpoint) != config["artifacts"][name]:
            raise ValueError("selected checkpoint")
        if digest(Path(req["privacy_terms"])) != req["privacy_terms_sha256"]:
            raise ValueError("sanitizer")
        os.environ["LAYA_PRIVACY_TERMS"] = req["privacy_terms"]
    except OSError:
        return unavailable("missing_artifacts")
    except (ValueError, KeyError, TypeError):
        return unavailable("identity_mismatch")
    sys.path.insert(0, str(ROOT / "agentmail/research/layaroute"))
    from phase4_train import predict
    from laya_contract import sanitize_text
    text = sanitize_text(brief)
    floor = bool(security_floor_evidence(brief))
    p = predict([{"task_text": text}], req, checkpoint, False, config["prediction_device"])[0]
    heads = {label: {"answer": p[key] >= .5, "probability": p[key],
                     "confidence": max(p[key], 1 - p[key])}
             for key, label in (("security", "security"), ("strong", "strength"), ("host", "host"))}
    cascade = None
    if needed(p, floor):
        if shutil.which("codex") is None:
            return unavailable("provider_missing", heads, floor)
        from laya_phase4_cascade import infer as classify
        try:
            cascade = classify(text, timeout=TIMEOUT)
        except Exception:
            return unavailable("cascade_unavailable", heads, floor)
    decision = decide(p, floor, cascade)
    return safe_result({"status": "available", "security_critical": decision["tier"] == "security-critical",
                        "heads": heads, "floor_hit": floor, "cascade": cascade})


def log_launch(seat, result):
    """Best effort private append; never include a brief or provider diagnostics."""
    try:
        from fleet_events import single_task_id
        record = {"launch_id": str(uuid.uuid4()), "timestamp": datetime.now(timezone.utc).isoformat(),
                  "seat": seat["id"], "task_id": single_task_id(seat),
                  "brief_sha256": hashlib.sha256((seat.get("description") or "").encode()).hexdigest(),
                  "roster_model": seat.get("model"), "roster_runtime": seat.get("runtime") or "claude-code",
                  **{key: result.get(key) for key in ("status", "reason", "security_critical", "heads", "cascade",
                                                     "floor_hit", "laya_mode", "latency_ms")}}
        path = data_directory() / "launches.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = (json.dumps(record, allow_nan=False, sort_keys=True) + "\n").encode()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        try:
            # One append syscall avoids interleaving small launch records.
            if os.write(fd, payload) != len(payload):
                raise OSError("short append")
        finally:
            os.close(fd)
    except Exception:
        pass


def join_outcomes(launches, events):
    """Attach only exact seat/task closes; preserve unclosed/legacy launches."""
    mapping = {"merged": "integrated", "merged_then_reworked": "rework",
               "not_integrated": "not_integrated", "failed": "failed",
               "abandoned": "not_integrated", "superseded": "not_integrated"}
    closed = {}
    for event in events:
        if event.get("event_type") == "closed" and event.get("task_id") and event.get("outcome") in mapping:
            closed[(event.get("seat_id"), event["task_id"])] = event
    for launch in launches:
        event = closed.get((launch.get("seat"), launch.get("task_id")))
        yield {**launch, "outcome": mapping[event["outcome"]] if event else None,
               "close_outcome": event["outcome"] if event else None,
               "close_event_id": event.get("event_id") if event else None}


if __name__ == "__main__":
    try:
        if sys.argv[1:] != ["--infer"]:
            raise ValueError("internal worker arguments")
        brief = json.load(sys.stdin)["brief"]
        with redirect_stdout(sys.stderr):
            result = infer(brief)
    except Exception:
        result = unavailable("inference_failed")
    print(json.dumps(result, allow_nan=False))
