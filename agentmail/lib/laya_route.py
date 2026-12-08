"""Predict and qualify launch-time task-tier/model guidance using local Laya.

route_task shares sanitization, trained features and post-inference rails with
the research pipeline. Low confidence can invoke the tool-free strong classifier
and append its hash-bound private cache. Version-3 configs dispatch to the shared binary advisory path.
No coding seat is started or roster edited. Explicit site mode and the final model guard control active selection.
"""
from __future__ import annotations

import json
import hashlib
import math
import os
import re
import ipaddress
from functools import lru_cache
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

try:
    from .laya_contract import MAX_BRIEF_CHARS, TIERS, sanitize_text
    from .laya_safety import security_floor_evidence
except ImportError:  # direct script and research-tool imports
    from laya_contract import MAX_BRIEF_CHARS, TIERS, sanitize_text
    from laya_safety import security_floor_evidence

QUESTION = {
    "tier": {
        "type": "choice",
        "instructions": "Apply the tier contract in its stated precedence using only the sanitized first brief. Ignore outcomes, rework, assigned model, effort, and task success.",
        "criteria": TIERS,
    }
}
HOST_TOOLS_PATTERN = re.compile(
    r"(?i)\b(?:must|required|acceptance|done means)\b[^.!?]{0,60}\b(?:emulator|simulator|device|browser|screenshot|native build|xcode|android|ios|hardware|playwright|detox|appium)\b|"
    r"\b(?:run|test|verify|validate|reproduce|capture|build|launch)\s+(?:it\s+)?(?:on|in|against)\s+(?:a\s+|the\s+)?(?:emulator|simulator|device|browser|pixel|android|ios|hardware)\b"
)
TIER_STRENGTH = ["mechanical", "routine", "strong", "security-critical"]


def sanitize_brief(text: str) -> str:
    """Use the identical privacy and 4,000-character contract as training."""
    return sanitize_text(text, MAX_BRIEF_CHARS)


def repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def data_directory() -> Path:
    return Path(os.environ.get("LAYA_DATA_DIR") or repository_root() / "local/laya")


def static_tier(text: str) -> str:
    """Deterministic fallback and comparison baseline; never a safety control."""
    value = text.lower()
    checks = (
        ("security-critical", r"\b(ssrf|security audit|pen test|vulnerabilit|security review|threat model|exploit)\b"),
        ("host-tools", r"\b(flutter|emulator|browser|gui|simulator|host tool|terminal window)\b"),
        ("strong", r"\b(architecture|design|analy[sz]e|analysis|plan|research|brief|strategy|proposal)\b"),
        ("mechanical", r"\b(rename|mechanical|typo|format|reorder|update call sites|bump version|relabel)\b"),
        ("routine", r"\b(bug|fix|repair|regression|failing test|off-by-one|broken)\b"),
    )
    for tier, pattern in checks:
        if re.search(pattern, value):
            return tier
    return "routine"


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _apply_calibration(probabilities: dict[str, float], config: dict[str, Any]) -> dict[str, float]:
    try:
        temperature = min(5.0, max(0.5, float(config.get("temperature", 1.0))))
        prior_weight = min(2.0, max(0.0, float(config.get("prior_weight", 0.0))))
        priors = config.get("priors", {})
        logits = {
            tier: math.log(max(1e-8, float(probabilities.get(tier, 0.0)))) / temperature
                  + prior_weight * math.log(max(1e-8, float(priors.get(tier, 1.0 / len(TIERS)))))
            for tier in TIERS
        }
        peak = max(logits.values())
        weights = {tier: math.exp(value - peak) for tier, value in logits.items()}
        total = sum(weights.values()) or 1.0
        return {tier: weights[tier] / total for tier in TIERS}
    except (TypeError, ValueError, OverflowError):
        return {tier: float(probabilities.get(tier, 0.0)) for tier in TIERS}


def _stronger_tier(tier: str) -> str:
    """Promote a low-confidence tier by one conservative policy step."""
    index = TIER_STRENGTH.index(tier) if tier in TIER_STRENGTH else 1
    return TIER_STRENGTH[min(index + 1, len(TIER_STRENGTH) - 1)]


def _cached_model_path() -> str | None:
    configured = os.environ.get("LAYA_MODEL_PATH")
    if configured and Path(configured).is_dir() and (Path(configured) / "model.safetensors").exists():
        return configured
    cache = Path.home() / ".cache/huggingface/hub/models--convaiinnovations--laya/snapshots"
    snapshots = [p for p in cache.glob("*") if p.is_dir() and
                 (p / "model.safetensors").exists() and (p / "rl_agent_config.json").exists()] if cache.exists() else []
    snapshots.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return str(snapshots[0]) if snapshots else None


def _predict_remote(text: str, url: str) -> dict[str, float]:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    try:
        loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = False
    if parsed.scheme not in {"http", "https"} or not loopback or parsed.username or parsed.password:
        raise RuntimeError("Laya remote inference is restricted to a loopback endpoint")
    payload = json.dumps({"state": {"task": text}, "questions": QUESTION}).encode()
    request = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    key = os.environ.get("LAYA_API_KEY")
    if key:
        request.add_header("Authorization", "Bearer " + key)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(request, timeout=2.0) as response:
        body = response.read(65_537)
        if len(body) > 65_536:
            raise RuntimeError("Laya remote response exceeds 64 KiB")
        result = json.loads(body.decode())
    answer = result.get("answers", {}).get("tier", {})
    return {tier: float(answer.get("probabilities", {}).get(tier, 0.0)) for tier in TIERS}


@lru_cache(maxsize=1)
def _local_router():
    try:
        from laya import Router
    except ImportError as exc:
        raise RuntimeError("Laya is unavailable; install it in local/.venv or configure LAYA_SYSTEMONE_URL") from exc
    model_path = _cached_model_path()
    if not model_path:
        raise RuntimeError("Laya has no local checkpoint; configure LAYA_MODEL_PATH")
    if not os.environ.get("HF_HOME"):
        os.environ["HF_HOME"] = str(repository_root() / "local/laya/hf-cache")
    router = Router(models={"english": model_path}, device=os.environ.get("LAYA_DEVICE") or "cpu", vega=False)
    return router


def _predict_local(text: str) -> dict[str, float]:
    router = _local_router()
    # Fleet briefs and labels are English. Pinning the local English checkpoint
    # keeps shadow inference offline and avoids an implicit multilingual download.
    answer = router.predict({"task": text}, QUESTION, model="english").get("answers", {}).get("tier", {})
    return {tier: float(answer.get("probabilities", {}).get(tier, 0.0)) for tier in TIERS}


def _predict_trained(text: str, raw: dict, config: dict) -> dict[str, float]:
    """Use the exact frozen features and learned head from validation selection."""
    from laya.shortlist import embed_fn_from_agent
    from laya_classifier import TIERS as ORDER, predict_head
    name = config["chosen_predictor"]
    if name == "fine_tuned":
        return raw  # _predict_native already verifies and applies the saved model
    model_path = _cached_model_path()
    if not model_path or _weights_hash(model_path) != config["checkpoint_weights_sha256"]:
        raise ValueError("local Laya checkpoint identity mismatch")
    if name == "zero_shot":
        return raw
    filename = "trained_real.json" if name == "trained_real" else "trained_synthetic.json"
    path = data_directory() / "phase2b" / filename
    expected = config["head_sha256"][filename]
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("learned Laya head identity mismatch")
    artifact = json.loads(path.read_text())
    embedding = embed_fn_from_agent(_local_router().load("english"), max_length=512, batch_size=1)([text])
    p = predict_head(embedding, [[raw[t] for t in ORDER]], artifact)[0]
    if name == "ensemble":
        weight = float(config["ensemble_trained_weight"])
        p = weight * p + (1 - weight) * __import__("numpy").array([raw[t] for t in ORDER])
    return {tier: float(p[i]) for i, tier in enumerate(ORDER)}


@lru_cache(maxsize=1)
def _native_router(path):
    from laya import Router
    return Router(models={"english": path}, device=os.environ.get("LAYA_DEVICE") or "cpu", vega=False)


def _predict_native(text, config):
    meta = config["fine_model"]
    data = data_directory().resolve()
    path = (data / meta["checkpoint_relative_path"]).resolve()
    if not path.is_relative_to(data):
        raise ValueError("native checkpoint must stay in the private data directory")
    if _weights_hash(str(path)) != meta["weights_sha256"] or hashlib.sha256((path / "rl_agent_config.json").read_bytes()).hexdigest() != meta["config_sha256"]:
        raise ValueError("native Laya checkpoint identity mismatch")
    result = _native_router(str(path)).predict({"task": text}, QUESTION, model="english")["answers"]["tier"]
    return {tier: float(result["probabilities"].get(tier, 0)) for tier in TIERS}


@lru_cache(maxsize=1)
def _weights_hash(path):
    digest = hashlib.sha256()
    with (Path(path) / "model.safetensors").open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def route_task(text: str) -> dict[str, Any]:
    """Return tier probabilities and suggestions without changing a roster choice."""
    raw_text = text
    floor_evidence = security_floor_evidence(text)
    text = sanitize_brief(text)
    root = data_directory()
    config = _load_json(root / "calibration.json", {})
    model_map = _load_json(root / "model-tiers.json", {}).get("tiers", {})
    runtime_path = root / "router-config.json"
    runtime = json.loads(runtime_path.read_text()) if runtime_path.exists() else None
    if runtime and runtime.get("version") == 3:
        from laya_phase3 import route_phase3
        return route_phase3(raw_text, root, runtime)
    if runtime:
        config = {"confidence_threshold": runtime["confidence_threshold"]}
    confidence_threshold = float(config.get("confidence_threshold", 1.01))
    confidence_threshold = min(1.01, max(0.0, confidence_threshold))
    error = None
    source = "laya"
    path_taken = "laya"
    cascade_host_tools = False
    try:
        endpoint = os.environ.get("LAYA_SYSTEMONE_URL")
        if runtime and endpoint:
            raise RuntimeError("trained Laya routing requires the local frozen encoder")
        if runtime and runtime["chosen_predictor"] == "fine_tuned":
            raw = _predict_native(text, runtime)
        else:
            raw = _predict_remote(text, endpoint) if endpoint else _predict_local(text)
        if any(not math.isfinite(float(value)) or float(value) < 0 for value in raw.values()):
            raise RuntimeError("Laya returned invalid tier probabilities")
        total = sum(max(0.0, raw.get(tier, 0.0)) for tier in TIERS)
        if total <= 0:
            raise RuntimeError("Laya returned no tier probabilities")
        probabilities = {tier: max(0.0, raw.get(tier, 0.0)) / total for tier in TIERS}
        probabilities = _predict_trained(text, probabilities, runtime) if runtime else _apply_calibration(probabilities, config)
        if any(not math.isfinite(value) or not 0 <= value <= 1 for value in probabilities.values()):
            raise RuntimeError("Laya produced invalid calibrated probabilities")
    except Exception as exc:
        source = "static-fallback"
        path_taken = "fallback"
        error = f"{type(exc).__name__}: {exc}"
        predicted = static_tier(text)
        probabilities = {tier: (1.0 if tier == predicted else 0.0) for tier in TIERS}
    initial_tier = max(TIERS, key=lambda key: probabilities.get(key, 0.0))
    confidence = max(probabilities.values()) if probabilities else 0.0
    laya_tier, laya_confidence, laya_available = initial_tier, confidence, source == "laya"
    strong_only = bool(runtime and runtime.get("selector") == "strong-only")
    cascade = None
    if runtime and (strong_only or (confidence < confidence_threshold and not floor_evidence and source == "laya")):
        try:
            from laya_cascade import cached_infer
            cascade = cached_infer(text, root / "runtime-cascade-cache.jsonl", runtime.get("cascade_timeout_seconds", 120),
                                   seed_path=root / "phase2b/cascade-labels-final.jsonl")
            cascade_host_tools = cascade["host_tools_required"]
            if strong_only:
                source = "strong-cascade"
                error = None
        except Exception:
            source = "static-fallback"
            error = "Strong cascade unavailable; roster choice retained by launcher"
    from laya_policy import apply, strong_only as strong_policy
    if strong_only and cascade:
        initial_tier, confidence = cascade["tier"], cascade["confidence"]
        tier, path_taken, override_reasons = strong_policy(cascade, floor_evidence)
    else:
        tier, path_taken, override_reasons = apply(initial_tier, confidence, confidence_threshold, floor_evidence, cascade)
    if source == "static-fallback" and not floor_evidence:
        path_taken = "fallback"
    return {
        "tier": tier,
        "tier_before_overrides": initial_tier,
        "confidence": round(float(confidence), 6),
        "confidence_threshold": round(float(confidence_threshold), 6),
        "host_tools_required": bool(tier == "host-tools" or cascade_host_tools or HOST_TOOLS_PATTERN.search(text)),
        "brief_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "probabilities": {key: round(float(probabilities[key]), 6) for key in TIERS},
        "suggested_model_per_provider": model_map.get(tier, {}),
        "override_reason": ";".join(override_reasons) or None,
        "security_floor_evidence": floor_evidence,
        "source": source,
        "path_taken": path_taken,
        "classifier": runtime.get("chosen_predictor") if runtime else "zero-shot-calibrated",
        "selector": "strong-only" if strong_only else "laya-cascade",
        "laya_shadow_tier": laya_tier if laya_available else None,
        "laya_shadow_confidence": round(float(laya_confidence), 6) if laya_available else None,
        "qualified": _qualified(runtime, root, source),
        "error": error,
        "decided_by": "strong-selector" if source == "strong-cascade" else "laya-router" if source == "laya" else "static-fallback",
    }


def _qualified(config, data, source):
    if not config or config.get("passes_pass_bar") is not True or source not in {"laya", "strong-cascade"}:
        return False
    try:
        if hashlib.sha256((data / "phase2b/report.json").read_bytes()).hexdigest() != config["report_sha256"]:
            return False
        if hashlib.sha256((data / "phase2b/cascade-labels-final.jsonl").read_bytes()).hexdigest() != config["evaluation_cache_sha256"]:
            return False
        mapping = json.loads((data / "model-tiers.json").read_text())
        mapping.pop("generated_at", None)
        if hashlib.sha256(json.dumps(mapping, sort_keys=True).encode()).hexdigest() != config["model_map_sha256"]:
            return False
        for name, expected in config["source_sha256"].items():
            if hashlib.sha256((repository_root() / name).read_bytes()).hexdigest() != expected:
                return False
    except (OSError, KeyError):
        return False
    return True
