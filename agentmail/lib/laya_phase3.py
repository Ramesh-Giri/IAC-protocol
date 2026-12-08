"""Serve a hash-frozen phase-3 advisory route using the research binary contract.

route_phase3 is called only for an explicit version-3 private router config.
It verifies source, model map, local checkpoint and learned-head identities.
Low-confidence calls reuse the existing tool-free cascade/cache; errors remain
unqualified so the launcher keeps the roster choice. No site setting is changed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from laya_binary import QUESTIONS, decide, host_rule, needs_cascade, predict_head, probabilities
from laya_contract import sanitize_text
from laya_safety import security_floor_evidence


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def route_phase3(raw_text, data, config):
    """Return evidence only; phase 3 authorizes advisory eligibility, not active selection."""
    from laya_route import repository_root, _weights_hash
    text = sanitize_text(raw_text)
    floor = security_floor_evidence(raw_text)
    brief_hash = hashlib.sha256(text.encode()).hexdigest()
    out = data / "phase3/build"
    choice = config["choice"]
    result = {"brief_hash": brief_hash, "classifier": choice["predictor"], "selector": "phase3-binary",
              "confidence_threshold": choice["threshold"], "security_floor_evidence": floor,
              "qualified": False, "advisory_only": True, "source": "static-fallback",
              "host_tools_required": host_rule(text), "gpt_pick": None, "laya_picks": None,
              "tier": "security-critical" if floor else "strong", "error": None}
    try:
        if config.get("advisory_only") is not True or config.get("version") != 3:
            raise ValueError("invalid phase3 advisory contract")
        for name, expected in config["source_sha256"].items():
            source = (repository_root() / name).resolve()
            if not source.is_relative_to(repository_root().resolve()) or digest(source) != expected:
                raise ValueError("phase3 source identity mismatch")
        if digest(data / "model-tiers.json") != config["model_map_sha256"]:
            raise ValueError("phase3 model map identity mismatch")
        feature = config["feature_contract"]
        checkpoint = Path(feature["checkpoint"])
        if (_weights_hash(str(checkpoint)) != feature["identity"]["weights_sha256"]
                or digest(checkpoint / "rl_agent_config.json") != feature["identity"]["config_sha256"]
                or feature["identity"]["questions"] != QUESTIONS):
            raise ValueError("phase3 frozen checkpoint/questions mismatch")
        from laya import Router
        from laya.shortlist import embed_fn_from_agent
        router = Router(models={"english": str(checkpoint)}, device="cpu", vega=False)
        raw = probabilities(router.predict({"task": text}, QUESTIONS, model="english"))
        p = dict(raw)
        embedding = None
        if choice["predictor"] != "zero-shot" or choice["host_mode"] == "learned":
            embedding = embed_fn_from_agent(router.load("english"), max_length=512, batch_size=1)([text])
        for predictor in set((choice["predictor"], "head-0.1" if choice["host_mode"] == "learned" else "zero-shot")):
            if predictor == "zero-shot":
                continue
            filename = predictor + ".json"
            if digest(out / filename) != config["artifacts_sha256"][filename]:
                raise ValueError("phase3 head identity mismatch")
            artifact = json.loads((out / filename).read_text())
            for name, weights in artifact["heads"].items():
                if (predictor == choice["predictor"] and name in {"security", "strong"}) or (name == "host" and choice["host_mode"] == "learned"):
                    p[name] = float(predict_head(embedding, [raw[name]], weights)[0])
        result["laya_picks"] = {"security": p["security"] >= .5, "strong": p["strong"] >= .5,
                                "probabilities": p}
        cascade = None
        low = needs_cascade(p, choice["threshold"], bool(floor))
        if low:
            from laya_cascade import cached_infer
            cascade = cached_infer(text, data / "runtime-cascade-cache.jsonl", timeout=120,
                                   seed_path=out / "cascade.jsonl")
        decision = decide(p, choice["threshold"], host_rule(text) if choice["host_mode"] == "rule" else p["host"] >= .5, bool(floor), cascade)
        initial = decide(p, 0, decision["host_tools_required"], False)
        result.update(decision, source="laya", laya_picks={"security": p["security"] >= .5, "strong": p["strong"] >= .5,
                      "probabilities": p}, gpt_pick={"tier": cascade["tier"], "confidence": cascade["confidence"]} if cascade else None,
                      tier_before_overrides=initial["tier"], path_taken="floor" if floor else "cascade" if low else "laya",
                      confidence=min(max(p[n], 1 - p[n]) for n in ("security", "strong")),
                      probabilities={"security-critical": p["security"], "strong": (1 - p["security"]) * p["strong"],
                                     "routine": (1 - p["security"]) * (1 - p["strong"]), "host-tools": 0., "mechanical": 0.},
                      suggested_model_per_provider=json.loads((data / "model-tiers.json").read_text())["tiers"].get(decision["tier"], {}))
    except Exception as exc:
        result.update(error=f"{type(exc).__name__}: phase3 route unavailable", path_taken="fallback",
                      probabilities={}, suggested_model_per_provider={}, confidence=0.)
    return result
