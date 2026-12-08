#!/usr/bin/env python3
"""Fit and freeze the predeclared real-only binary Laya experiment.

Train/validation stages read only data/train.jsonl and data/validation.jsonl.
The separate evaluate stage accepts the validator's explicit evaluation input.
All briefs, features, heads and scores are private overlay artifacts; this tool
never launches seats, activates routing, changes labels, merges or pushes.
The collector also accepts a separately pinned research classifier/cache name,
while its default phase-3 prompt and cache semantics remain unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
from laya_binary import DECISIONS, QUESTIONS, decide, design, family_class_weights, fit_head, host_rule, needs_cascade, predict_head, probabilities
from laya_contract import sanitize_text
from laya_safety import security_floor_evidence

SEED = 20261208
SOURCE_FILES = ("agentmail/research/layaroute/PHASE3.md", "agentmail/research/layaroute/TIERS.md", "agentmail/research/layaroute/phase3.py",
                "agentmail/lib/laya_binary.py", "agentmail/lib/laya_phase3.py", "agentmail/lib/laya_safety.py",
                "agentmail/lib/laya_cascade.py", "agentmail/lib/laya_contract.py", "agentmail/lib/laya_route.py",
                "agentmail/bin/agentmail-launch")
PREDICTORS = ("zero-shot", "head-0.01", "head-0.1")
CANDIDATES = [{"predictor": p, "threshold": t, "host_mode": h}
              for p in PREDICTORS for t in (0, .75, .9) for h in ("rule", "learned")]
BARS = {"security_recall": .95, "security_precision": .6, "complexity_ba": .75, "host_recall": .9}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dump(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def target(value):
    if type(value) is bool:
        return value
    if value in ("yes", "no"):
        return value == "yes"
    raise ValueError("binary target must be yes/no or boolean")


def rows(path):
    """Reject synthetic/malformed inputs rather than silently dropping examples."""
    result = []
    for value in jsonl(path):
        text = value.get("task_text", value.get("text"))
        tier = value.get("tier", value.get("gold_tier", value.get("label")))
        if "security_critical" in value:
            security = target(value["security_critical"])
            if value.get("strength") not in ("cheap", "strong"):
                raise ValueError("strength must be cheap/strong")
            tier = "security-critical" if security else "strong" if value["strength"] == "strong" else "routine"
        family = value.get("family_id", value.get("family"))
        task = value.get("task_id", value.get("id"))
        host = target(value.get("host_tools_required"))
        if (value.get("is_synthetic") or value.get("synthetic") or value.get("source") == "synthetic"
                or not isinstance(text, str) or not text.strip() or not isinstance(family, str) or not family
                or not isinstance(task, str) or not task or type(host) is not bool
                or tier not in {"security-critical", "strong", "routine", "mechanical", "host-tools"}):
            raise ValueError("rows require real task_text, tier, family_id, task_id and boolean host_tools_required")
        evidence = value.get("floor_evidence", value.get("security_floor_evidence"))
        if evidence is not None and (not isinstance(evidence, list) or any(not isinstance(e, str) for e in evidence)):
            raise ValueError("floor evidence must be a list of strings")
        result.append({"task_id": task, "family": family, "task_text": sanitize_text(text), "tier": tier,
                       "host_tools_required": host, "floor_evidence": evidence if evidence is not None else security_floor_evidence(text)})
    if not result or len({r["task_id"] for r in result}) != len(result):
        raise ValueError("input is empty or has duplicate task IDs")
    return result


def load_data(base):
    train, val = rows(base / "data/train.jsonl"), rows(base / "data/validation.jsonl")
    if {r["family"] for r in train} & {r["family"] for r in val}:
        raise ValueError("train and validation share a family")
    if {r["task_text"] for r in train} & {r["task_text"] for r in val}:
        raise ValueError("train and validation share a brief")
    return train, val


def feature_identity(model_path):
    return {"weights_sha256": sha(model_path / "model.safetensors"),
            "config_sha256": sha(model_path / "rl_agent_config.json"), "questions": QUESTIONS,
            "embedding": "mean-pool-512; L2; binary log-p/5; intercept; v1"}


def extract(input_rows, output, threads=2, model_path=None, expected=None, validation_count=0, device="cpu"):
    """Local frozen checkpoint only; append cache is keyed by text and identity."""
    import torch
    from laya import Router
    from laya.shortlist import embed_fn_from_agent
    from laya_route import _cached_model_path
    model_path = Path(model_path or _cached_model_path() or "")
    if not (model_path / "model.safetensors").is_file():
        raise ValueError("cached local Laya checkpoint required; no download is performed")
    identity = feature_identity(model_path)
    if expected and identity != expected:
        raise ValueError("frozen checkpoint/questions identity mismatch")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    if device == "mps" and not torch.backends.mps.is_available():
        raise ValueError("MPS is unavailable in this runtime; retain the CPU run")
    torch.set_num_threads(threads)
    torch.manual_seed(SEED)
    router = Router(models={"english": str(model_path)}, device=device, vega=False)
    agent = router.load("english")
    embed = embed_fn_from_agent(agent, max_length=512, batch_size=1)
    output.mkdir(parents=True, exist_ok=True)
    cache_path = output / "features.jsonl"
    if device == "mps" and cache_path.exists():
        raise ValueError("MPS features require a fresh output directory; never reuse the CPU cache")
    if device == "cpu" and cache_path.exists() and (output / "feature-contract.json").exists():
        previous = json.loads((output / "feature-contract.json").read_text())
        if str(previous.get("compute_device", "cpu")).startswith("mps"):
            raise ValueError("refusing to relabel an MPS cache as CPU extraction")
    cache = {r["key"]: r for r in jsonl(cache_path)} if cache_path.exists() else {}
    dump(output / "feature-contract.json", {"identity": identity, "checkpoint": str(model_path)})
    feature_rows = []
    for i, row in enumerate(input_rows):
        key = hashlib.sha256(json.dumps({"identity": identity, "text": row["task_text"]}, sort_keys=True).encode()).hexdigest()
        if key not in cache:
            answer = router.predict({"task": row["task_text"]}, QUESTIONS, model="english")
            cache[key] = {"key": key, "probabilities": probabilities(answer),
                          "embedding": embed([row["task_text"]])[0].tolist()}
            with cache_path.open("a") as stream:
                stream.write(json.dumps(cache[key], sort_keys=True) + "\n")
            print(f"features: {i + 1}/{len(input_rows)}", file=sys.stderr, flush=True)
        feature_rows.append(cache[key])
        if validation_count and len(feature_rows) == validation_count:
            needed = [r for r, f in zip(input_rows[:validation_count], feature_rows)
                      if needs_cascade(f["probabilities"], .9, False)]
            blind_packets(needed, output / "cascade-inputs-early.jsonl")
            print(f"validation_features_ready: {validation_count}; early_cascade_briefs: {len(needed)}", file=sys.stderr, flush=True)
    if device == "mps" and not str(agent.device).startswith("mps"):
        raise ValueError("MPS extraction fell back to CPU; retain the original CPU run")
    dump(output / "feature-contract.json", {"identity": identity, "checkpoint": str(model_path),
                                           "compute_device": str(agent.device), "torch_version": torch.__version__})
    return feature_rows


def compare_device_features(cpu, mps):
    """Report numerical and policy-decision parity, without gold or model fitting."""
    import numpy as np
    if len(cpu) != len(mps) or not cpu:
        raise ValueError("device parity row counts mismatch")
    probability_delta, embedding_delta, argmax_changes, threshold_changes = 0., 0., [], []
    for i, (left, right) in enumerate(zip(cpu, mps)):
        if left["key"] != right["key"]:
            raise ValueError("device parity input/checkpoint identity mismatch")
        a, b = np.asarray(left["embedding"]), np.asarray(right["embedding"])
        if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
            raise ValueError("invalid device parity embeddings")
        embedding_delta = max(embedding_delta, float(np.max(np.abs(a - b))))
        for name in DECISIONS:
            x, y = left["probabilities"][name], right["probabilities"][name]
            if not all(np.isfinite(p) and 0 <= p <= 1 for p in (x, y)):
                raise ValueError("invalid device parity probabilities")
            probability_delta = max(probability_delta, abs(x - y))
            if (x >= .5) != (y >= .5):
                argmax_changes.append({"row": i, "decision": name})
            if name in ("security", "strong"):
                for threshold in (.75, .9):
                    if (max(x, 1-x) < threshold) != (max(y, 1-y) < threshold):
                        threshold_changes.append({"row": i, "decision": name, "threshold": threshold})
    return {"rows": len(cpu), "max_abs_probability_delta": probability_delta, "max_abs_embedding_delta": embedding_delta,
            "zero_shot_argmax_changes": argmax_changes, "cascade_threshold_changes": threshold_changes,
            "accepted": not argmax_changes and not threshold_changes}


def device_parity(input_path, destination, threads):
    """Host-only fixed-sample CPU/MPS faithfulness gate; never reads gold labels."""
    import gc
    import torch
    if not torch.backends.mps.is_available():
        raise ValueError("MPS is unavailable in this runtime; retain the CPU run")
    if destination.exists():
        raise ValueError("device parity destination must be new for fresh CPU/MPS extraction")
    sample = jsonl(input_path)
    if len(sample) != 50 or any(set(row) != {"task_text"} for row in sample):
        raise ValueError("device parity requires the fixed fifty-row text-only input")
    cpu = extract(sample, destination / "cpu", threads, device="cpu")
    contract = json.loads((destination / "cpu/feature-contract.json").read_text())
    gc.collect()
    mps = extract(sample, destination / "mps", threads, contract["checkpoint"], contract["identity"], device="mps")
    report = {**compare_device_features(cpu, mps), "input_sha256": sha(input_path),
              "source_sha256": {name: sha(ROOT/name) for name in SOURCE_FILES},
              "feature_identity": contract["identity"], "cpu_features_sha256": sha(destination / "cpu/features.jsonl"),
              "mps_features_sha256": sha(destination / "mps/features.jsonl")}
    dump(destination / "report.json", report)
    if not report["accepted"]:
        raise RuntimeError("CPU/MPS changed an argmax or declared cascade boundary; retain CPU features")
    return {"device_parity": "PASS", "max_abs_probability_delta": report["max_abs_probability_delta"],
            "max_abs_embedding_delta": report["max_abs_embedding_delta"], "report_sha256": sha(destination / "report.json")}


def cached_features(input_rows, output):
    contract = json.loads((output / "feature-contract.json").read_text())
    cache = {r["key"]: r for r in jsonl(output / "features.jsonl")}
    return [cache[hashlib.sha256(json.dumps({"identity": contract["identity"], "text": r["task_text"]}, sort_keys=True).encode()).hexdigest()]
            for r in input_rows]


def fit(train, validation, features, out):
    import numpy as np
    train_features = features[:len(train)]
    embeddings = [f["embedding"] for f in train_features]
    # The one fixed host head is trained for nested resamples whose rule fails.
    # It is eligible for selection only where the rule recall falls below .9.
    rule_score = binary_score([r["host_tools_required"] for r in validation], [host_rule(r["task_text"]) for r in validation])
    need_host = rule_score["recall"] is None or rule_score["recall"] < .9
    artifacts = {}
    weight_diagnostics = {}
    for reg in (.01, .1):
        artifact = {"version": 3, "regularization": reg, "heads": {}}
        for name in DECISIONS:
            if name == "host" and reg != .1:
                continue
            indices = [i for i, r in enumerate(train) if name != "strong" or r["tier"] != "security-critical"]
            y = [int(train[i]["host_tools_required"] if name == "host" else train[i]["tier"] == ("security-critical" if name == "security" else "strong")) for i in indices]
            x = design(np.asarray(embeddings)[indices], [train_features[i]["probabilities"][name] for i in indices])
            families = [train[i]["family"] for i in indices]
            sample_weights = family_class_weights(y, families)
            family_mass = Counter()
            for family, weight in zip(families, sample_weights):
                family_mass[family] += float(weight)
            weight_diagnostics[name] = {"rows": len(indices), "families": len(set(families)),
                "negative_mass": float(sum(w for w, label in zip(sample_weights, y) if not label)),
                "positive_mass": float(sum(w for w, label in zip(sample_weights, y) if label)),
                "largest_family_mass": max(family_mass.values())}
            artifact["weighting"] = "equal class mass; equal family mass within class"
            artifact["heads"][name] = fit_head(x, y, reg, families=families).tolist()
        filename = f"head-{reg}.json"
        dump(out / filename, artifact)
        artifacts[f"head-{reg}"] = artifact
    dump(out / "fit-provenance.json", {"train_rows": len(train), "validation_rows": len(validation),
        "train_families": len({r["family"] for r in train}), "train_tiers": dict(Counter(r["tier"] for r in train)),
        "train_sha256": sha(out.parent / "data/train.jsonl"), "validation_sha256": sha(out.parent / "data/validation.jsonl"),
        "feature_sha256": sha(out / "features.jsonl"), "synthetic_rows": 0,
        "training_weighting": "equal class mass; equal family mass within class", "training_weight_diagnostics": weight_diagnostics,
        "source_sha256": {name: sha(ROOT/name) for name in SOURCE_FILES},
        "compute_provenance_sha256": {name: sha(out/name) for name in
            ("device-adoption.json", "device-parity-report.json", "device-parity-independent-check.json", "device-candidate-verification.json")
            if (out/name).exists()},
        "host_rule_validation": rule_score, "host_head_fitted": True, "host_head_selected_for_full_validation": need_host})
    return artifacts


def predict(features, artifacts):
    result = {"zero-shot": [f["probabilities"] for f in features]}
    for name, artifact in artifacts.items():
        values = {key: predict_head([f["embedding"] for f in features], [f["probabilities"][key] for f in features], weights).tolist()
                  for key, weights in artifact["heads"].items()}
        result[name] = [{key: values[key][i] for key in values} for i in range(len(features))]
    return result


def collect_requests(request_rows, out, classifier=None, cache_name="cascade.jsonl"):
    """Bounded tool-free inference; only the caller thread appends cache records."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    if classifier is None:
        import laya_cascade as classifier
    MODEL, EFFORT = classifier.MODEL, classifier.EFFORT
    cache_key, infer, packet, contract_text = classifier.cache_key, classifier.infer, classifier.packet, classifier.contract_text
    for row in request_rows:
        text = row["task_text"]
        expected = {"cache_key": cache_key(text), "model": MODEL, "effort": EFFORT,
                    "prompt_sha256": hashlib.sha256(json.dumps(packet(text), sort_keys=True).encode()).hexdigest(),
                    "contract_sha256": hashlib.sha256(contract_text().encode()).hexdigest()}
        if any(key in row and row[key] != value for key, value in expected.items()):
            raise ValueError("blind cascade packet identity mismatch")
    path = out / cache_name
    cached = {r["cache_key"] for r in jsonl(path)} if path.exists() else set()
    pending = {cache_key(row["task_text"]): row["task_text"] for row in request_rows
               if cache_key(row["task_text"]) not in cached}
    errors = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(infer, text, timeout=120): key for key, text in pending.items()}
        for i, future in enumerate(as_completed(futures)):
            try:
                result = future.result()
                if result["cache_key"] != futures[future]:
                    raise ValueError("cascade result cache identity mismatch")
                with path.open("a") as stream:
                    stream.write(json.dumps(result, sort_keys=True) + "\n")
            except Exception as exc:
                errors += 1
                failure = {"cache_key": futures[future], "error_type": type(exc).__name__,
                           "error": sanitize_text(str(exc), 500)}
                with (out / ((cache_name[:-6] if cache_name.endswith(".jsonl") else cache_name) + "-failures.jsonl")).open("a") as stream:
                    stream.write(json.dumps(failure, sort_keys=True) + "\n")
            print(f"cascade: {i + 1}/{len(futures)}; failed={errors}", file=sys.stderr, flush=True)
    if errors:
        raise RuntimeError("cascade calls failed; successful records retained, rerun this stage to fill missing entries")


def blind_packets(request_rows, path, classifier=None):
    """Bind blind inputs to the exact named model, contract and prompt identities."""
    if classifier is None:
        import laya_cascade as classifier
    MODEL, EFFORT = classifier.MODEL, classifier.EFFORT
    cache_key, packet, contract_text = classifier.cache_key, classifier.packet, classifier.contract_text
    blind = [{"task_text": row["task_text"], "cache_key": cache_key(row["task_text"]), "model": MODEL, "effort": EFFORT,
              "prompt_sha256": hashlib.sha256(json.dumps(packet(row["task_text"]), sort_keys=True).encode()).hexdigest(),
              "contract_sha256": hashlib.sha256(contract_text().encode()).hexdigest()} for row in request_rows]
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in blind))
    return {"briefs": len(blind), "input_sha256": sha(path)}


def cascade_packets(input_rows, predictions, out):
    """Export the remaining union of low-confidence requests after head fitting."""
    needed = [row for i, row in enumerate(input_rows)
              if any(needs_cascade(predictions[name][i], .9, False) for name in PREDICTORS)]
    return blind_packets(needed, out / "cascade-inputs.jsonl")


def collect(input_rows, predictions, out):
    """The named tool-free classifier is measurement, never a helper/code worker."""
    needed = [row for i, row in enumerate(input_rows)
              if any(needs_cascade(predictions[name][i], .9, False) for name in PREDICTORS)]
    collect_requests(needed, out)


def cascades(input_rows, path):
    from laya_cascade import cache_key, packet, validate
    cache = {r["cache_key"]: r for r in jsonl(path)} if path.exists() else {}
    result = []
    for row in input_rows:
        value = cache.get(cache_key(row["task_text"]))
        if value:
            validate({k: value[k] for k in ("key", "tier", "confidence", "host_tools_required")}, packet(row["task_text"])["brief"]["key"])
        result.append(value)
    return result


def binary_score(gold, predicted):
    if len(gold) != len(predicted):
        raise ValueError("gold/prediction length mismatch")
    tp = sum(g and p for g, p in zip(gold, predicted))
    tn = sum(not g and not p for g, p in zip(gold, predicted))
    fp = sum(not g and p for g, p in zip(gold, predicted))
    fn = sum(g and not p for g, p in zip(gold, predicted))
    recall = tp / (tp + fn) if tp + fn else None
    specificity = tn / (tn + fp) if tn + fp else None
    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn, "positive": tp + fn, "negative": tn + fp,
            "recall": recall, "precision": tp / (tp + fp) if tp + fp else None,
            "ba": (recall + specificity) / 2 if recall is not None and specificity is not None else None}


def score(input_rows, decisions):
    if len(input_rows) != len(decisions):
        raise ValueError("cohort/decision length mismatch")
    security = binary_score([r["tier"] == "security-critical" for r in input_rows], [d["tier"] == "security-critical" for d in decisions])
    nonsec = [(r, d) for r, d in zip(input_rows, decisions) if r["tier"] != "security-critical"]
    complexity = binary_score([r["tier"] == "strong" for r, d in nonsec], [d["tier"] in {"strong", "security-critical"} for r, d in nonsec])
    host = binary_score([r["host_tools_required"] for r in input_rows], [d["host_tools_required"] for d in decisions])
    rule = binary_score([r["host_tools_required"] for r in input_rows], [host_rule(r["task_text"]) for r in input_rows])
    result = {"rows": len(input_rows), "families": len({r["family"] for r in input_rows}), "security": security,
              "complexity": complexity, "host": host, "host_rule": rule,
              "security_recall": security["recall"], "security_precision": security["precision"],
              "complexity_ba": complexity["ba"], "host_recall": host["recall"], "host_precision": host["precision"],
              "cascade_fraction": sum(bool(d["cascade_decisions"]) for d in decisions) / len(decisions) if decisions else None}
    result["passes"] = all(result[k] is not None and result[k] >= bar for k, bar in BARS.items()) and all(
        s["positive"] and s["negative"] for s in (security, complexity, host))
    return result


def decisions(input_rows, prediction, candidate, cascade, host_predictions=None, with_floor=True):
    return [decide(prediction[i], candidate["threshold"],
                   host_rule(r["task_text"]) if candidate["host_mode"] == "rule" else host_predictions[i]["host"] >= .5,
                   bool(r["floor_evidence"]) and with_floor, cascade[i]) for i, r in enumerate(input_rows)]


def rank(metrics, index):
    values = [metrics[k] if metrics[k] is not None else -1 for k in BARS]
    return (metrics["passes"], min(v / b for v, b in zip(values, BARS.values())) if not metrics["passes"] else 1,
            *values, metrics["host_precision"] or 0, -(metrics["cascade_fraction"] or 0), -index)


def choose(input_rows, outputs, indices=None):
    indices = list(range(len(input_rows))) if indices is None else indices
    subset = [input_rows[i] for i in indices]
    rule = binary_score([r["host_tools_required"] for r in subset], [host_rule(r["task_text"]) for r in subset])
    mode = "rule" if rule["recall"] is not None and rule["recall"] >= .9 else "learned"
    candidates = []
    for i, c in enumerate(CANDIDATES):
        if c["host_mode"] == mode and outputs[i] is not None:
            metrics = score(subset, [outputs[i][j] for j in indices])
            candidates.append((rank(metrics, i), i, metrics))
    if not candidates:
        return None
    _, index, metrics = max(candidates)
    return index, metrics


def intervals(input_rows, outputs, chosen, repetitions=2000, nested=500):
    import numpy as np
    rng = random.Random(SEED)
    groups = sorted({r["family"] for r in input_rows})
    by_family = {f: [i for i, r in enumerate(input_rows) if r["family"] == f] for f in groups}
    fixed = {k: [] for k in BARS}
    oob = {k: [] for k in BARS}
    nested_pass = []
    nested_selections = Counter()
    skipped = 0
    for rep in range(max(repetitions, nested)):
        selected = rng.choices(groups, k=len(groups))
        indices = [i for f in selected for i in by_family[f]]
        if rep < repetitions:
            result = score([input_rows[i] for i in indices], [outputs[chosen][i] for i in indices])
            for k in BARS:
                if result[k] is not None:
                    fixed[k].append(result[k])
        if rep < nested:
            held = [i for f in groups if f not in selected for i in by_family[f]]
            selection = choose(input_rows, outputs, indices)
            if not held or selection is None:
                skipped += 1
                continue
            index = selection[0]
            nested_selections[str(index)] += 1
            result = score([input_rows[i] for i in held], [outputs[index][i] for i in held])
            # A missing gold class is unqualified, not an automatic pass.
            nested_pass.append(result["passes"])
            for k in BARS:
                if result[k] is not None:
                    oob[k].append(result[k])
    def summarize(values):
        return {k: {"valid_repetitions": len(v), "median": float(np.median(v)) if v else None,
                    "ci95": [float(x) for x in np.quantile(v, [.025, .975])] if v else None} for k, v in values.items()}
    return {"seed": SEED, "fixed_selection_family_bootstrap": summarize(fixed), "nested_family_selection_oob": summarize(oob),
            "nested_valid": len(nested_pass), "nested_skipped": skipped, "nested_selection_counts": dict(nested_selections),
            "nested_all_bars_pass_fraction": sum(nested_pass) / len(nested_pass) if nested_pass else None,
            "limitation": "Fixed real training cohort and fitted heads; nested estimate measures validation-selection optimism, not refit uncertainty."}


def select(validation, predictions, cascade, out):
    outputs, trials = [], []
    host_predictions = predictions.get("head-0.1", [])
    for i, candidate in enumerate(CANDIDATES):
        available = candidate["host_mode"] == "rule" or all("host" in p for p in host_predictions)
        value = decisions(validation, predictions[candidate["predictor"]], candidate, cascade, host_predictions) if available else None
        outputs.append(value)
        trials.append({"index": i, **candidate, "score": score(validation, value) if value else None,
                       "unavailable_reason": None if available else "host rule passed; learned host was not fitted"})
    chosen, metrics = choose(validation, outputs)
    candidate = CANDIDATES[chosen]
    no_floor = decisions(validation, predictions[candidate["predictor"]], candidate, cascade, host_predictions, False)
    raw_comparisons = {name: score(validation, decisions(validation, predictions[name],
                        {"threshold": 0, "host_mode": candidate["host_mode"]}, cascade, host_predictions, False))
                       for name in PREDICTORS}
    report = {"version": 3, "chosen_index": chosen, "choice": candidate, "validation": metrics,
              "raw_without_floor_or_cascade": raw_comparisons,
              "validation_floor_off": score(validation, no_floor), "trials": trials,
              "uncertainty": intervals(validation, outputs, chosen),
              "validation_input_sha256": sha(out.parent / "data/validation.jsonl")}
    dump(out / "selection.json", report)
    dump(out / "validation-predictions.json", {"task_ids": [r["task_id"] for r in validation], "chosen": outputs[chosen], "floor_off": no_floor})
    return report


def freeze(base, out):
    selection = json.loads((out / "selection.json").read_text())
    sources = {p: sha(ROOT / p) for p in SOURCE_FILES}
    if sources["agentmail/lib/laya_safety.py"] != "a9c1f6d3c8ff8ce7c8b38dae0fa100d91f100df01c76377f5f5c5c8cb803ac58":
        raise ValueError("locked security floor changed")
    artifacts = {p.name: sha(p) for p in out.iterdir() if p.name in {
        "head-0.01.json", "head-0.1.json", "feature-contract.json", "features.jsonl", "cascade.jsonl", "cascade-inputs.jsonl", "cascade-inputs-early.jsonl", "selection.json", "fit-provenance.json",
        "device-adoption.json", "device-parity-report.json", "device-parity-independent-check.json", "device-candidate-verification.json",
        "cpu-retained-features.jsonl", "cpu-retained-feature-contract.json", "cascade-failures.jsonl",
        "executor-source-manifest.json", "executor-final-manifest.json"}}
    config = {"version": 3, "advisory_only": True, "choice": selection["choice"], "validation_passes": selection["validation"]["passes"],
              "artifacts_sha256": artifacts, "source_sha256": sources,
              "data_sha256": {name: sha(base / "data" / name) for name in ("train.jsonl", "validation.jsonl")},
              "feature_contract": json.loads((out / "feature-contract.json").read_text()),
              "model_map_sha256": sha(base.parent / "model-tiers.json"), "bars": BARS,
              "holdout_opened_by_builder": False, "selector": "phase3-binary"}
    dump(out / "frozen-router.json", config)
    return {"freeze_sha256": sha(out / "frozen-router.json"), "choice": config["choice"], "validation_passes": config["validation_passes"]}


def evaluate(input_path, freeze_path, destination, threads):
    """Validator-only entry point; never tunes, selects or rewrites frozen files."""
    config = json.loads(freeze_path.read_text())
    out = freeze_path.parent
    for name, expected in config["source_sha256"].items():
        if sha(ROOT / name) != expected:
            raise ValueError("frozen source mismatch: " + name)
    for name, expected in config["artifacts_sha256"].items():
        if sha(out / name) != expected:
            raise ValueError("frozen artifact mismatch: " + name)
    if destination.exists():
        raise ValueError("evaluation destination already exists; refusing to repeat/overwrite")
    input_rows = rows(input_path)
    seen = set()
    for name, expected in config["data_sha256"].items():
        path = out.parent / "data" / name
        if sha(path) != expected:
            raise ValueError("frozen training/validation data mismatch")
        seen.update(r["family"] for r in rows(path))
    if seen & {r["family"] for r in input_rows}:
        raise ValueError("evaluation includes previously seen train/validation families")
    features = extract(input_rows, destination, threads, config["feature_contract"]["checkpoint"], config["feature_contract"]["identity"])
    artifacts = {p: json.loads((out / f"{p}.json").read_text()) for p in PREDICTORS if p != "zero-shot"}
    prediction = predict(features, artifacts)
    candidate = config["choice"]
    needed = [i for i, r in enumerate(input_rows) if needs_cascade(prediction[candidate["predictor"]][i], candidate["threshold"], False)]
    collect_requests([input_rows[i] for i in needed], destination)
    cascade = cascades(input_rows, destination / "cascade.jsonl")
    on = decisions(input_rows, prediction[candidate["predictor"]], candidate, cascade, prediction["head-0.1"])
    off = decisions(input_rows, prediction[candidate["predictor"]], candidate, cascade, prediction["head-0.1"], False)
    report = {"input_sha256": sha(input_path), "freeze_sha256": sha(freeze_path), "choice": candidate,
              "floor_on": score(input_rows, on), "floor_off": score(input_rows, off),
              "uncertainty": intervals(input_rows, [on] * len(CANDIDATES), 0, nested=0),
              "task_ids": [r["task_id"] for r in input_rows], "decisions": on, "decisions_floor_off": off}
    dump(destination / "report.json", report)
    return {"rows": len(input_rows), "passes": report["floor_on"]["passes"], "report_sha256": sha(destination / "report.json")}


def emit(value, indent=0):
    for key, item in value.items():
        prefix = " " * indent
        if isinstance(item, dict):
            print(f"{prefix}{key}:")
            emit(item, indent + 2)
        else:
            print(f"{prefix}{key}: {json.dumps(item, sort_keys=True)}")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        flags = ", ".join(option for action in self._actions for option in action.option_strings)
        emit({"error": message, "help": "Valid flags: " + flags + "; run phase3.py --help for stage examples."})
        self.exit(2)


def main():
    if sys.argv[1:] in (["-v"], ["-V"], ["--version"]):
        print("3.0.0")
        return 0
    if not sys.argv[1:]:
        emit({"bin": str(Path(__file__).resolve()).replace(str(Path.home()), "~", 1),
              "description": "Fit and freeze the declared binary study, or evaluate once as validator.",
              "status": "No stage selected; no private data read.",
              "help": "Run phase3.py --help; train/validation stages require --stage and --base."})
        return 0
    parser = Parser(description=__doc__, epilog="Examples: phase3.py --base <private>/phase3 --stage fit; phase3.py --stage evaluate --input <input> --freeze <freeze> --output <new-dir>")
    parser.add_argument("--stage", choices=("features", "device-parity", "fit", "cascade-packets", "collect", "select", "freeze", "evaluate"), required=True)
    parser.add_argument("--base", type=Path, help="private phase3 directory containing data/train.jsonl and data/validation.jsonl")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--device", choices=("cpu", "mps"), default="cpu", help="feature extraction device; MPS requires the host parity gate")
    parser.add_argument("--input", type=Path, help="fixed parity sample, blind cascade input, or validator evaluation input")
    parser.add_argument("--freeze", type=Path, help="frozen-router.json for validator evaluation only")
    parser.add_argument("--output", type=Path, help="separate feature/parity output, blind cache directory, or new validator evaluation directory")
    args = parser.parse_args()
    try:
        if args.threads < 1 or args.threads > 4:
            raise ValueError("--threads must be between 1 and 4")
        if args.device != "cpu" and args.stage != "features":
            parser.error("--device applies only to features; device-parity tests both devices itself")
        if args.stage == "device-parity":
            if not all((args.input, args.output)) or args.base is not None:
                parser.error("device-parity requires --input and --output, with no --base")
            result = device_parity(args.input, args.output, args.threads)
        elif args.stage == "collect" and (args.input is not None or args.output is not None):
            if not all((args.input, args.output)) or args.base is not None:
                parser.error("blind collect requires --input and --output, with no --base")
            if not args.output.is_dir():
                raise ValueError("blind collect output/cache directory must already exist")
            collect_requests(jsonl(args.input), args.output)
            result = {"stage": "collect", "status": "complete", "cache_sha256": sha(args.output / "cascade.jsonl") if (args.output / "cascade.jsonl").exists() else None}
        elif args.stage == "evaluate":
            if not all((args.input, args.freeze, args.output)):
                parser.error("evaluate requires --input, --freeze and --output")
            result = evaluate(args.input, args.freeze, args.output, args.threads)
        else:
            if args.base is None:
                parser.error("--base is required for train/validation stages")
            if args.output is not None and args.stage != "features":
                parser.error("--output applies only to features, blind collect, device-parity or evaluate")
            out = args.output if args.stage == "features" and args.output is not None else args.base / "build"
            out.mkdir(parents=True, exist_ok=True)
            if args.stage == "freeze":
                result = freeze(args.base, out)
            else:
                train, validation = load_data(args.base)
                if args.stage == "features":
                    extract(validation + train, out, args.threads, validation_count=len(validation), device=args.device)
                else:
                    features = cached_features(train + validation, out)
                    if args.stage == "fit":
                        fit(train, validation, features, out)
                    else:
                        artifacts = {p: json.loads((out / f"{p}.json").read_text()) for p in PREDICTORS if p != "zero-shot"}
                        prediction = predict(features[len(train):], artifacts)
                        if args.stage == "cascade-packets":
                            cascade_packets(validation, prediction, out)
                        elif args.stage == "collect":
                            collect(validation, prediction, out)
                        else:
                            select(validation, prediction, cascades(validation, out / "cascade.jsonl"), out)
                result = {"stage": args.stage, "train_rows": len(train), "validation_rows": len(validation), "status": "complete"}
        emit(result)
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        emit({"error": str(exc), "help": "Check the explicit private inputs and run phase3.py --help; preserve frozen artifacts."})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
