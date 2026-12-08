#!/usr/bin/env python3
"""Prepare, execute and freeze the registered phase-4 multi-task study.

Private datasets/checkpoints stay in the explicit output directory.
Selection reads only train/validation; evaluate is a separate validator-only call.
No command changes activation, launches a seat, downloads, merges or pushes.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
from laya_contract import sanitize_text
from laya_multitask import CANDIDATES, FLOOR_SHA, candidate_id, decide, needed
import phase3 as p3
import laya_cascade as legacy_cascade
import laya_phase4_cascade as phase4_cascade

VERSION = "4.0.0"
SOURCE_FILES = (*p3.SOURCE_FILES, "agentmail/lib/laya_multitask.py",
                "agentmail/research/layaroute/PHASE4.md", "agentmail/research/layaroute/phase4.py",
                "agentmail/research/layaroute/phase4_train.py", "agentmail/lib/laya_phase4_cascade.py",
                "agentmail/research/layaroute/PHASE4-RUBRIC.md")


def source_hashes():
    result = {name: p3.sha(ROOT / name) for name in SOURCE_FILES}
    if result["agentmail/lib/laya_safety.py"] != FLOOR_SHA:
        raise ValueError("locked security floor changed")
    return result


def checked(path, hashes):
    for name, expected in hashes.items():
        if p3.sha(Path(path) / name) != expected:
            raise ValueError("frozen file hash mismatch: " + name)


def read_rows(path):
    # phase3 rejects synthetic, duplicate IDs, malformed labels and empty input.
    original = p3.jsonl(path)
    result = p3.rows(path)
    for row, raw in zip(result, original):
        metadata = raw.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError("metadata must be an object")
        row["input_metadata"] = {"project": metadata.get("project")}
    return result


def load_data(base):
    train, validation = read_rows(base / "data/train.jsonl"), read_rows(base / "data/validation.jsonl")
    for name in ("family", "task_id", "task_text"):
        if {r[name] for r in train} & {r[name] for r in validation}:
            raise ValueError("training and validation overlap: " + name)
    return train, validation


def request(output):
    path = output / "request.json"
    value = json.loads(path.read_text())
    checked(ROOT, value["sources"])
    checked(Path(value["base_checkpoint"]), value["checkpoint_files"])
    checked(Path(value["data_base"]) / "data", value["data_files"])
    checked(Path(value["baseline_dir"]), value["baseline_files"])
    privacy = Path(value["privacy_terms"])
    if p3.sha(privacy) != value["privacy_terms_sha256"]:
        raise ValueError("private sanitizer terms changed")
    os.environ["LAYA_PRIVACY_TERMS"] = str(privacy)
    value["request_sha256"] = p3.sha(path)
    return value


def prepare(base, checkpoint, baseline_dir, output, privacy_terms):
    if output.exists():
        raise ValueError("prepare requires a new output directory")
    if any(part.lower() == "sealed" for path in (base, checkpoint, baseline_dir, output) for part in path.parts):
        raise ValueError("builder stages refuse sealed paths")
    os.environ["LAYA_PRIVACY_TERMS"] = str(privacy_terms.resolve())
    train, validation = load_data(base)
    for values in (train, validation):
        for key in ("security", "strong", "host"):
            eligible = [r for r in values if key != "strong" or r["tier"] != "security-critical"]
            targets = {r["host_tools_required"] if key == "host" else r["tier"] == ("security-critical" if key == "security" else "strong") for r in eligible}
            if targets != {False, True}:
                raise ValueError("both classes required in each split/head: " + key)
    baseline = json.loads((baseline_dir / "frozen-router.json").read_text())
    if baseline["choice"] != {"predictor": "zero-shot", "threshold": .75, "host_mode": "learned"}:
        raise ValueError("phase3 frozen zero-shot baseline required")
    baseline_files = {name: p3.sha(baseline_dir / name) for name in
                      ("frozen-router.json", "feature-contract.json", "head-0.1.json", "features.jsonl", "cascade.jsonl")}
    for name in baseline_files.keys() - {"frozen-router.json"}:
        if baseline_files[name] != baseline["artifacts_sha256"][name]:
            raise ValueError("phase3 baseline artifact mismatch")
    contract = json.loads((baseline_dir / "feature-contract.json").read_text())
    if p3.feature_identity(checkpoint) != contract["identity"]:
        raise ValueError("original cached baseline checkpoint required")
    checkpoint_files = {str(p.relative_to(checkpoint)): p3.sha(p) for p in checkpoint.rglob("*") if p.is_file()}
    data_files = {name: p3.sha(base / "data" / name) for name in ("train.jsonl", "validation.jsonl")}
    value = {"version": 4, "sources": source_hashes(), "data_base": str(base.resolve()), "data_files": data_files,
             "base_checkpoint": str(checkpoint.resolve()), "checkpoint_files": checkpoint_files,
             "baseline_dir": str(baseline_dir.resolve()), "baseline_files": baseline_files,
             "candidates": CANDIDATES, "train_rows": len(train), "validation_rows": len(validation),
             "bars": p3.BARS, "holdout_opened_by_builder": False,
             "privacy_terms": str(privacy_terms.resolve()), "privacy_terms_sha256": p3.sha(privacy_terms)}
    output.mkdir(parents=True)
    import shutil
    shutil.copyfile(baseline_dir / "cascade.jsonl", output / "baseline-cascade.jsonl")
    p3.dump(output / "request.json", value)
    return {"status": "prepared", "candidates": len(CANDIDATES), "request_sha256": p3.sha(output / "request.json")}


def trajectory_dir(output, candidate):
    return output / f"lr{candidate['lr']:.0e}-meta{int(candidate['metadata'])}"


def checkpoint_path(output, candidate):
    return trajectory_dir(output, candidate) / f"epoch-{candidate['epochs']}.pt"


def prediction_file(output, candidate):
    return output / (candidate_id(candidate) + "-validation.json")


def train(output, lr, metadata, device):
    req = request(output)
    if lr not in (1e-5, 2e-5):
        raise ValueError("learning rate outside declared grid")
    from phase4_train import train as fit
    rows = read_rows(Path(req["data_base"]) / "data/train.jsonl")
    candidate = {"lr": lr, "metadata": metadata, "epochs": 5}
    fit(rows, req, trajectory_dir(output, candidate), lr, metadata, device)
    request(output)  # Refuse qualification if inputs changed while fitting.
    return {"status": "trajectory_complete", "lr": lr, "metadata": metadata}


def predict_validation(output, device):
    req = request(output)
    validation = read_rows(Path(req["data_base"]) / "data/validation.jsonl")
    from phase4_train import predict
    for candidate in CANDIDATES:
        path = prediction_file(output, candidate)
        checkpoint = checkpoint_path(output, candidate)
        receipt = json.loads(checkpoint.with_suffix(".json").read_text())
        expected = {"candidate": candidate, "request_sha256": req["request_sha256"],
                    "checkpoint_sha256": p3.sha(checkpoint), "task_ids": [r["task_id"] for r in validation]}
        if (expected["checkpoint_sha256"] != receipt["checkpoint_sha256"] or receipt["epoch"] != candidate["epochs"] or
                any(receipt["provenance"].get(k) != v for k, v in {"request_sha256": req["request_sha256"], "lr": candidate["lr"], "metadata": candidate["metadata"]}.items())):
            raise ValueError("completed epoch checkpoint mismatch")
        if path.exists():
            old = json.loads(path.read_text())
            if any(old.get(k) != v for k, v in expected.items()):
                raise ValueError("stale validation prediction identity")
            continue
        predictions = predict(validation, req, checkpoint, candidate["metadata"], device)
        p3.dump(path, {**expected, "probabilities": predictions, "device": device, "reloaded_saved_artifact": True})
    request(output)
    return {"status": "predicted", "candidates": len(CANDIDATES)}


def predictions(output, validation, req):
    result = []
    for candidate in CANDIDATES:
        value = json.loads(prediction_file(output, candidate).read_text())
        if (value["candidate"] != candidate or value["request_sha256"] != req["request_sha256"] or
                value["task_ids"] != [r["task_id"] for r in validation] or
                value["checkpoint_sha256"] != p3.sha(checkpoint_path(output, candidate)) or
                len(value["probabilities"]) != len(validation)):
            raise ValueError("validation prediction provenance mismatch")
        for probabilities in value["probabilities"]:
            needed(probabilities)
        result.append(value["probabilities"])
    return result


def baseline_predictions(validation, req, destination=None):
    baseline_dir = Path(req["baseline_dir"])
    contract = json.loads((baseline_dir / "feature-contract.json").read_text())
    try:
        features = p3.cached_features(validation, baseline_dir)
    except KeyError:
        if destination is None:
            raise ValueError("validation baseline briefs absent from frozen features")
        features = p3.extract(validation, destination, 2, req["base_checkpoint"], contract["identity"])
    head = json.loads((baseline_dir / "head-0.1.json").read_text())
    return p3.predict(features, {"head-0.1": head})


def cascade_packets(output):
    req = request(output)
    validation = read_rows(Path(req["data_base"]) / "data/validation.jsonl")
    values = predictions(output, validation, req)
    baseline = baseline_predictions(validation, req, output / "baseline-features")
    wanted = [row for i, row in enumerate(validation) if any(needed(v[i], False) for v in values)]
    baseline_wanted = [row for i, row in enumerate(validation) if p3.needs_cascade(baseline["zero-shot"][i], .75, False)]
    p3.dump(output / "baseline-validation.json", {"task_ids": [r["task_id"] for r in validation], "predictions": baseline})
    result = p3.blind_packets(wanted, output / "cascade-inputs.jsonl", classifier=phase4_cascade)
    baseline_result = p3.blind_packets(baseline_wanted, output / "baseline-cascade-inputs.jsonl")
    return {"phase4_briefs": result["briefs"], "baseline_briefs": baseline_result["briefs"], "input_sha256": result["input_sha256"]}


def verified_cascades(rows, path, classifier=phase4_cascade):
    import hashlib
    MODEL, EFFORT = classifier.MODEL, classifier.EFFORT
    cache_key, packet, contract_text, validate = classifier.cache_key, classifier.packet, classifier.contract_text, classifier.validate
    records = p3.jsonl(path) if path.exists() else []
    cache = {}
    for record in records:
        key = record.get("cache_key")
        if key in cache and cache[key] != record:
            raise ValueError("conflicting cascade cache records")
        cache[key] = record
    result = []
    for row in rows:
        text = row["task_text"]
        value = cache.get(cache_key(text))
        if value:
            expected = {"model": MODEL, "effort": EFFORT,
                        "prompt_sha256": hashlib.sha256(json.dumps(packet(text), sort_keys=True).encode()).hexdigest(),
                        "contract_sha256": hashlib.sha256(contract_text().encode()).hexdigest()}
            if any(value.get(k) != v for k, v in expected.items()):
                raise ValueError("cascade cache model/prompt/contract mismatch")
            validate({k: value[k] for k in ("key", "tier", "confidence", "host_tools_required")}, packet(text)["brief"]["key"])
        result.append(value)
    return result


def outputs_for(rows, values, cascade, floor=True, raw=False):
    if len(values) != len(rows) or len(cascade) != len(rows):
        raise ValueError("cohort probability/cascade length mismatch")
    if raw:
        return [{"tier": "security-critical" if p["security"] >= .5 else "strong" if p["strong"] >= .5 else "routine",
                 "host_tools_required": p["host"] >= .5, "cascade_decisions": []} for p in values]
    return [decide(p, floor and bool(row["floor_evidence"]), c) for row, p, c in zip(rows, values, cascade)]


def choose(rows, outputs, indices=None):
    indices = list(range(len(rows))) if indices is None else indices
    choices = [(p3.rank(p3.score([rows[i] for i in indices], [value[i] for i in indices]), n), n)
               for n, value in enumerate(outputs)]
    return max(choices)[1]


def intervals(rows, outputs, chosen, repetitions=2000, nested=500):
    import numpy as np
    rng = random.Random(p3.SEED)
    groups = sorted({r["family"] for r in rows})
    by_family = {f: [i for i, r in enumerate(rows) if r["family"] == f] for f in groups}
    fixed, oob = ({k: [] for k in p3.BARS} for _ in range(2))
    counts, nested_pass, skipped = Counter(), [], 0
    for rep in range(max(repetitions, nested)):
        selected = rng.choices(groups, k=len(groups))
        indices = [i for f in selected for i in by_family[f]]
        if rep < repetitions:
            scores = p3.score([rows[i] for i in indices], [outputs[chosen][i] for i in indices])
            for k in fixed:
                if scores[k] is not None:
                    fixed[k].append(scores[k])
        if rep < nested:
            held = [i for f in groups if f not in selected for i in by_family[f]]
            if not held:
                skipped += 1
                continue
            index = choose(rows, outputs, indices)
            counts[str(index)] += 1
            scores = p3.score([rows[i] for i in held], [outputs[index][i] for i in held])
            nested_pass.append(scores["passes"])
            for k in oob:
                if scores[k] is not None:
                    oob[k].append(scores[k])
    def summary(values):
        return {k: {"valid_repetitions": len(v), "median": float(np.median(v)) if v else None,
                    "ci95": [float(x) for x in np.quantile(v, [.025, .975])] if v else None} for k, v in values.items()}
    return {"seed": p3.SEED, "fixed_selection_family_bootstrap": summary(fixed), "nested_family_selection_oob": summary(oob),
            "nested_valid": len(nested_pass), "nested_skipped": skipped, "nested_selection_counts": dict(counts),
            "nested_all_bars_pass_fraction": sum(nested_pass) / len(nested_pass) if nested_pass else None,
            "limitation": "Fixed fitted encoder candidates and training cohort; nested estimates measure selection optimism, not refit uncertainty."}


def attribution(rows, values, decisions):
    result = {}
    for name in ("security", "strong", "host"):
        indices = [i for i, r in enumerate(rows) if name != "strong" or r["tier"] != "security-critical"]
        gold = {i: rows[i]["host_tools_required"] if name == "host" else
                   rows[i]["tier"] == ("security-critical" if name == "security" else "strong") for i in indices}
        final = {i: decisions[i]["host_tools_required"] if name == "host" else
                    decisions[i]["tier"] == "security-critical" if name == "security" else
                    decisions[i]["tier"] in {"strong", "security-critical"} for i in indices}
        cascade_indices = [i for i in indices if name in decisions[i]["cascade_decisions"]]
        head_indices = [i for i in indices if name not in decisions[i]["cascade_decisions"]]
        result[name] = {
            "eligible_rows": len(indices),
            "cascade_fraction": len(cascade_indices) / len(indices) if indices else None,
            "all_rows_cascade_fraction": sum(name in d["cascade_decisions"] for d in decisions) / len(rows) if rows else None,
            "raw_binary_head": p3.binary_score([gold[i] for i in indices], [values[i][name] >= .5 for i in indices]),
            "post_cascade_binary": p3.binary_score([gold[i] for i in indices], [decisions[i]["binary"][name] for i in indices]),
            "final_metric": p3.binary_score([gold[i] for i in indices], [final[i] for i in indices]),
            "cascade_decided_final": p3.binary_score([gold[i] for i in cascade_indices], [final[i] for i in cascade_indices]),
            "head_decided_final": p3.binary_score([gold[i] for i in head_indices], [final[i] for i in head_indices]),
        }
    result["limitation"] = "Groups use each decision's own cascade membership; no-own-cascade groups include floor and cross-decision tier promotions."
    return result


def sensitivity(path, rows, decisions):
    raw = p3.jsonl(path)
    if len(raw) != len(rows):
        raise ValueError("sensitivity cohort row mismatch")
    opus_rows, labels = [], []
    for source, row in zip(raw, rows):
        if source.get("id", source.get("task_id")) != row["task_id"]:
            raise ValueError("sensitivity cohort identity mismatch")
        pair = []
        for field in ("labels_a_opus", "labels_b_sol"):
            value = source.get(field)
            if not isinstance(value, dict) or value.get("strength") not in {"cheap", "strong"}:
                raise ValueError("mandatory sensitivity labels absent or invalid: " + field)
            pair.append({"security": p3.target(value.get("security_critical")), "strong": value["strength"] == "strong",
                         "host": p3.target(value.get("host_tools_required"))})
        a, b = pair
        opus_rows.append({**row, "tier": "security-critical" if a["security"] else "strong" if a["strong"] else "routine",
                          "host_tools_required": a["host"]})
        labels.append((a, b))
    agreed = {}
    for name in ("security", "strong", "host"):
        indices = [i for i, (a, b) in enumerate(labels) if a[name] == b[name]
                   and (name != "strong" or rows[i]["tier"] != "security-critical")]
        predicted = [decisions[i]["host_tools_required"] if name == "host" else
                     decisions[i]["tier"] == "security-critical" if name == "security" else
                     decisions[i]["tier"] in {"strong", "security-critical"} for i in indices]
        agreed[name] = p3.binary_score([labels[i][0][name] for i in indices], predicted)
    agreed.update(security_recall=agreed["security"]["recall"], security_precision=agreed["security"]["precision"],
                  complexity_ba=agreed["strong"]["ba"], host_recall=agreed["host"]["recall"])
    return {"non_gating": True, "opus_only": p3.score(opus_rows, decisions), "agreed_per_target": agreed,
            "eligibility": "Opus-only uses Opus security for strength eligibility; agreed-strength uses primary non-security gold and per-target Opus/Sol agreement."}


def select(output):
    req = request(output)
    rows = read_rows(Path(req["data_base"]) / "data/validation.jsonl")
    values = predictions(output, rows, req)
    cascade = verified_cascades(rows, output / "cascade.jsonl")
    outputs = [outputs_for(rows, value, cascade) for value in values]
    chosen = choose(rows, outputs)
    trials = [{"index": i, "candidate": c, "score": p3.score(rows, outputs[i]),
               "floor_off": p3.score(rows, outputs_for(rows, values[i], cascade, False)),
               "raw": p3.score(rows, outputs_for(rows, values[i], cascade, False, True))} for i, c in enumerate(CANDIDATES)]
    baseline = json.loads((output / "baseline-validation.json").read_text())
    if baseline["task_ids"] != [r["task_id"] for r in rows]:
        raise ValueError("baseline validation row order mismatch")
    bp = baseline["predictions"]
    baseline_cascade = verified_cascades(rows, output / "baseline-cascade.jsonl", legacy_cascade)
    bc = {"predictor": "zero-shot", "host_mode": "learned", "threshold": .75}
    baseline_on = p3.decisions(rows, bp["zero-shot"], bc, baseline_cascade, bp["head-0.1"])
    baseline_off = p3.decisions(rows, bp["zero-shot"], bc, baseline_cascade, bp["head-0.1"], False)
    report = {"version": 4, "chosen_index": chosen, "choice": CANDIDATES[chosen], "validation": trials[chosen]["score"],
              "trials": trials, "baseline": {"choice": bc, "floor_on": p3.score(rows, baseline_on), "floor_off": p3.score(rows, baseline_off)},
              "uncertainty": intervals(rows, outputs, chosen), "request_sha256": req["request_sha256"]}
    floor_off = outputs_for(rows, values[chosen], cascade, False)
    report["attribution"] = {"floor_on": attribution(rows, values[chosen], outputs[chosen]), "floor_off": attribution(rows, values[chosen], floor_off)}
    validation_path = Path(req["data_base"]) / "data/validation.jsonl"
    report["sensitivity"] = {"floor_on": sensitivity(validation_path, rows, outputs[chosen]), "floor_off": sensitivity(validation_path, rows, floor_off)}
    p3.dump(output / "selection.json", report)
    p3.dump(output / "validation-decisions.json", {"task_ids": [r["task_id"] for r in rows], "chosen": outputs[chosen],
            "chosen_floor_off": outputs_for(rows, values[chosen], cascade, False), "baseline": baseline_on})
    return {"status": "selected", "choice": report["choice"], "validation_passes": report["validation"]["passes"]}


def freeze(output):
    req = request(output)
    selection = json.loads((output / "selection.json").read_text())
    if selection["request_sha256"] != req["request_sha256"]:
        raise ValueError("selection request mismatch")
    devices = {json.loads(prediction_file(output, c).read_text())["device"] for c in CANDIDATES}
    if len(devices) != 1 or not devices <= {"cpu", "mps"}:
        raise ValueError("all validation predictions must share one supported device")
    prediction_device = next(iter(devices))
    # Bind all candidates, not just the winner, to the evidence used for selection.
    paths = {"request.json", "selection.json", "validation-decisions.json", "baseline-validation.json", "cascade-inputs.jsonl", "cascade.jsonl", "baseline-cascade-inputs.jsonl", "baseline-cascade.jsonl"}
    for c in CANDIDATES:
        paths.update((str(prediction_file(output, c).relative_to(output)),
                      str(checkpoint_path(output, c).relative_to(output)),
                      str(checkpoint_path(output, c).with_suffix(".json").relative_to(output)),
                      str((trajectory_dir(output, c) / "provenance.json").relative_to(output))))
    config = {"version": 4, "choice": selection["choice"], "validation_passes": selection["validation"]["passes"],
              "advisory_only": True, "prediction_device": prediction_device, "request": req, "artifacts": {name: p3.sha(output / name) for name in sorted(paths)},
              "bars": p3.BARS, "holdout_opened_by_builder": False,
              "model_map": str(Path(req["data_base"]).parent / "model-tiers.json")}
    config["model_map_sha256"] = p3.sha(Path(config["model_map"]))
    path = output / "frozen-router.json"
    if path.exists():
        raise ValueError("freeze already exists; refusing replacement")
    p3.dump(path, config)
    return {"status": "frozen", "choice": config["choice"], "freeze_sha256": p3.sha(path), "validation_passes": config["validation_passes"]}


def atomic_dump(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    p3.dump(temporary, value)
    temporary.replace(path)


def check_device(config, device):
    if config.get("prediction_device") != device:
        raise ValueError("evaluation device differs from frozen validation-prediction device; use --device " + str(config.get("prediction_device")))


@contextmanager
def evaluation_lock(destination):
    with (destination / ".evaluation.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("evaluation run is already owned by a live process") from None
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def evaluate(input_path, freeze_path, destination, device):
    if destination.exists() and ((destination / "report.json").exists() or not (destination / "run-start.json").exists()):
        raise ValueError("evaluation destination is complete or unrecognized; refusing repeat/overwrite")
    config = json.loads(freeze_path.read_text())
    check_device(config, device)
    output = freeze_path.parent
    checked(output, config["artifacts"])
    req = request(output)
    if req != config["request"] or p3.sha(Path(config["model_map"])) != config["model_map_sha256"]:
        raise ValueError("frozen request/model map mismatch")
    train, validation = load_data(Path(req["data_base"]))
    rows = read_rows(input_path)
    for key in ("family", "task_id", "task_text"):
        if {r[key] for r in train + validation} & {r[key] for r in rows}:
            raise ValueError("evaluation overlaps training/validation: " + key)
    identity = {"input_sha256": p3.sha(input_path), "freeze_sha256": p3.sha(freeze_path), "device": device}
    fresh = not destination.exists()
    if fresh:
        destination.mkdir(parents=True)
    with evaluation_lock(destination):
        started = destination / "run-start.json"
        if started.exists():
            if json.loads(started.read_text()) != identity:
                raise ValueError("resumed evaluation input/freeze/device identity mismatch")
        elif fresh:
            atomic_dump(started, identity)
        else:
            raise ValueError("evaluation has no matching run-start receipt")
        if (destination / "report.json").exists():
            raise ValueError("completed evaluation refuses repeat")
        if not fresh and not (destination / "inference-ready.json").exists():
            raise ValueError("unfinished inference cannot repeat; only missing cascade records may resume")
        return evaluate_run(rows, req, config, output, destination, identity, device, input_path)


def evaluate_run(rows, req, config, output, destination, identity, device, input_path):
    ids = [r["task_id"] for r in rows]
    ready_path = destination / "inference-ready.json"
    learned_path = destination / "learned-probabilities.json"
    baseline_path = destination / "baseline-predictions.json"
    if ready_path.exists():
        ready = json.loads(ready_path.read_text())
        if ready["identity"] != identity or ready["task_ids"] != ids:
            raise ValueError("resumed inference identity mismatch")
        checked(destination, ready["artifacts"])
        values = json.loads(learned_path.read_text())["probabilities"]
        bp = json.loads(baseline_path.read_text())
    else:
        if (destination / "cascade.jsonl").exists():
            raise ValueError("cascade exists without immutable inference receipt")
        if learned_path.exists():
            learned = json.loads(learned_path.read_text())
            if learned["identity"] != identity or learned["task_ids"] != ids:
                raise ValueError("resumed learned probability identity mismatch")
            values = learned["probabilities"]
        else:
            from phase4_train import predict
            candidate = config["choice"]
            values = predict(rows, req, checkpoint_path(output, candidate), candidate["metadata"], device)
            atomic_dump(learned_path, {"identity": identity, "task_ids": ids, "probabilities": values})
        if len(values) != len(rows):
            raise ValueError("saved learned prediction count mismatch")
        for probabilities in values:
            needed(probabilities)
        # Collection cannot start until all inference artifacts are complete and
        # hash-bound. Only this completed inference may survive a cascade retry.
        contract = json.loads((Path(req["baseline_dir"]) / "feature-contract.json").read_text())
        features = p3.extract(rows, destination / "baseline-features", 2, req["base_checkpoint"], contract["identity"])
        head = json.loads((Path(req["baseline_dir"]) / "head-0.1.json").read_text())
        bp = p3.predict(features, {"head-0.1": head})
        atomic_dump(baseline_path, bp)
        wanted = [r for i, r in enumerate(rows) if needed(values[i], False)]
        baseline_wanted = [r for i, r in enumerate(rows) if p3.needs_cascade(bp["zero-shot"][i], .75, False)]
        p3.blind_packets(wanted, destination / "cascade-inputs.jsonl", classifier=phase4_cascade)
        p3.blind_packets(baseline_wanted, destination / "baseline-cascade-inputs.jsonl")
        names = ("learned-probabilities.json", "baseline-predictions.json", "baseline-features/features.jsonl",
                 "baseline-features/feature-contract.json", "cascade-inputs.jsonl", "baseline-cascade-inputs.jsonl")
        atomic_dump(ready_path, {"identity": identity, "task_ids": ids, "artifacts": {name: p3.sha(destination / name) for name in names}})
    # Validate successes before a missing-only retry. No old holdout cache is used.
    cascade = verified_cascades(rows, destination / "cascade.jsonl")
    packets = p3.jsonl(destination / "cascade-inputs.jsonl")
    p3.collect_requests(packets, destination, classifier=phase4_cascade)
    baseline_cascade = verified_cascades(rows, destination / "baseline-cascade.jsonl", legacy_cascade)
    baseline_packets = p3.jsonl(destination / "baseline-cascade-inputs.jsonl")
    p3.collect_requests(baseline_packets, destination, cache_name="baseline-cascade.jsonl")
    baseline_cascade = verified_cascades(rows, destination / "baseline-cascade.jsonl", legacy_cascade)
    cascade = verified_cascades(rows, destination / "cascade.jsonl")
    on, off = outputs_for(rows, values, cascade), outputs_for(rows, values, cascade, False)
    bc = {"predictor": "zero-shot", "host_mode": "learned", "threshold": .75}
    baseline_on = p3.decisions(rows, bp["zero-shot"], bc, baseline_cascade, bp["head-0.1"])
    baseline_off = p3.decisions(rows, bp["zero-shot"], bc, baseline_cascade, bp["head-0.1"], False)
    report = {**identity, "choice": config["choice"],
              "floor_on": p3.score(rows, on), "floor_off": p3.score(rows, off), "raw": p3.score(rows, outputs_for(rows, values, cascade, False, True)),
              "baseline": {"floor_on": p3.score(rows, baseline_on), "floor_off": p3.score(rows, baseline_off)},
              "uncertainty": intervals(rows, [on], 0, nested=0), "task_ids": ids,
              "decisions": on, "decisions_floor_off": off, "baseline_decisions": baseline_on, "probabilities": values,
              "fresh_phase4_cascade_briefs": len(packets), "fresh_baseline_cascade_briefs": len(baseline_packets)}
    report["attribution"] = {"floor_on": attribution(rows, values, on), "floor_off": attribution(rows, values, off)}
    report["sensitivity"] = {"floor_on": sensitivity(input_path, rows, on), "floor_off": sensitivity(input_path, rows, off)}
    checked(output, config["artifacts"])
    checked(destination, json.loads(ready_path.read_text())["artifacts"])
    request(output)
    atomic_dump(destination / "report.json", report)
    return {"status": "evaluated", "rows": len(rows), "passes": report["floor_on"]["passes"], "report_sha256": p3.sha(destination / "report.json")}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        p3.emit({"error": message, "help": "Valid commands: prepare, train, predict, packets, collect, select, freeze, evaluate, self-check; use <command> --help for flags."})
        self.exit(2)


def main():
    if sys.argv[1:] in (["-v"], ["-V"], ["--version"]):
        print(VERSION)
        return 0
    parser = Parser(description=__doc__, epilog="Example: phase4.py prepare --help; phase4.py train --help")
    subs = parser.add_subparsers(dest="stage", parser_class=Parser)
    for name in ("prepare", "train", "predict", "packets", "collect", "select", "freeze", "evaluate", "self-check"):
        sub = subs.add_parser(name, help=name + " the registered study", description=name + " stage; all file paths explicit, no activation")
        if name not in ("evaluate", "self-check"):
            sub.add_argument("--output", type=Path, required=True, help="private build output")
        if name == "prepare":
            sub.add_argument("--base", type=Path, required=True, help="phase4 data base containing data/train.jsonl and data/validation.jsonl")
            sub.add_argument("--checkpoint", type=Path, required=True, help="original cached base Laya checkpoint")
            sub.add_argument("--baseline", type=Path, required=True, help="phase3 frozen build directory")
            sub.add_argument("--privacy-terms", type=Path, required=True, help="existing private sanitizer terms file, frozen by hash")
        if name in ("train", "predict", "evaluate"):
            sub.add_argument("--device", choices=("cpu", "mps"), default="mps", help="authorized executor device, default mps")
        if name == "train":
            sub.add_argument("--lr", type=float, choices=(1e-5, 2e-5), required=True)
            sub.add_argument("--metadata", choices=("on", "off"), required=True)
        if name == "evaluate":
            sub.add_argument("--input", type=Path, required=True, help="validator-owned cohort")
            sub.add_argument("--freeze", type=Path, required=True)
            sub.add_argument("--destination", type=Path, required=True, help="new destination, or matching unfinished run for missing-only cascade resume")
    args = parser.parse_args()
    if args.stage is None:
        p3.emit({"bin": str(Path(__file__)).replace(str(Path.home()), "~", 1), "description": "Registered phase4 full-encoder study",
                 "status": "no command selected; 8 candidates; private explicit inputs; no activation", "help": "Run phase4.py prepare --help or phase4.py self-check"})
        return 0
    try:
        if args.stage == "self-check":
            assert len(CANDIDATES) == 8 and len({candidate_id(c) for c in CANDIDATES}) == 8
            source_hashes()
            p3.emit({"status": "self_check_pass", "candidates": 8, "floor": "locked"})
            return 0
        if args.stage == "prepare":
            result = prepare(args.base, args.checkpoint, args.baseline, args.output, args.privacy_terms)
        elif args.stage == "train":
            result = train(args.output, args.lr, args.metadata == "on", args.device)
        elif args.stage == "predict":
            result = predict_validation(args.output, args.device)
        elif args.stage == "packets":
            result = cascade_packets(args.output)
        elif args.stage == "collect":
            request(args.output)
            p3.collect_requests(p3.jsonl(args.output / "cascade-inputs.jsonl"), args.output, classifier=phase4_cascade)
            (args.output / "cascade.jsonl").touch(exist_ok=True)
            p3.collect_requests(p3.jsonl(args.output / "baseline-cascade-inputs.jsonl"), args.output, cache_name="baseline-cascade.jsonl")
            (args.output / "baseline-cascade.jsonl").touch(exist_ok=True)
            request(args.output)
            result = {"status": "cascade_complete"}
        elif args.stage == "select":
            result = select(args.output)
        elif args.stage == "freeze":
            result = freeze(args.output)
        else:
            result = evaluate(args.input, args.freeze, args.destination, args.device)
        p3.emit(result)
        return 0
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        p3.emit({"error": sanitize_text(str(exc), 500), "help": "Inspect private receipts, correct the stated identity/input issue, then use this stage's --help; never bypass a frozen identity."})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
