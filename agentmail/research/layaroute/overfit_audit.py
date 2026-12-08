#!/usr/bin/env python3
"""Audit TRAIN/validation leakage and selected-validation uncertainty offline.

Never scores the real holdout. Compares exact text, lexical families and word
shingles, checks explicit label tags, and cluster-bootstraps the fixed selected
cascade without repeating selection inside each bootstrap sample. Private audit
artifacts stay beside the private data; no source/data/policy changes occur.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import random
import re

from calibrate import tokens
from train_router import read, predictions, fallback_labels, guarded_prediction, categorical_metrics, sha, bootstrap_metrics


def shingles(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(words[i:i + 5]) for i in range(max(0, len(words) - 4))}


def compare(train, validation):
    a = [(r, tokens(r["task_text"]), shingles(r["task_text"])) for r in train]
    b = [(r, tokens(r["task_text"]), shingles(r["task_text"])) for r in validation]
    maximum = (0, None)
    maximum_shingle = (0, None)
    exact, lexical, contained = [], [], []
    for left, lt, ls in a:
        for right, rt, rs in b:
            pair = {"train_task_id": left["task_id"], "validation_task_id": right["task_id"]}
            if left["task_text"].strip() == right["task_text"].strip():
                exact.append(pair)
            jaccard = len(lt & rt) / len(lt | rt) if lt | rt else 0
            overlap = len(ls & rs) / min(len(ls), len(rs)) if ls and rs else 0
            if jaccard > maximum[0]:
                maximum = (jaccard, pair)
            if overlap > maximum_shingle[0]:
                maximum_shingle = (overlap, pair)
            if jaccard >= .6:
                lexical.append({**pair, "jaccard": jaccard})
            if min(len(ls), len(rs)) >= 20 and overlap >= .8:
                contained.append({**pair, "five_word_shingle_containment": overlap})
    return {"pairs_checked": len(a) * len(b), "exact_duplicates": exact,
            "maximum_token_jaccard": maximum[0], "maximum_jaccard_pair": maximum[1],
            "maximum_five_word_shingle_containment": maximum_shingle[0], "maximum_shingle_pair": maximum_shingle[1],
            "pairs_jaccard_at_least_0_60": lexical, "pairs_shingle_containment_at_least_0_80": contained}


def bootstrap(rows, decisions, repetitions=2000):
    return bootstrap_metrics(rows, decisions, repetitions=repetitions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    args = parser.parse_args()
    out = args.data_dir / "phase2b"
    # Filter before any analysis or gold/prediction joins.
    rows = [r for r in read(out / "rows.jsonl") if r["split"] != "holdout"]
    train = [r for r in rows if r["split"] == "train"]
    validation = [r for r in rows if r["split"] == "validation"]
    real_train = [r for r in train if not r["synthetic"]]
    synthetic = [r for r in train if r["synthetic"]]
    families_train = {r["family_id"] for r in real_train}
    families_val = {r["family_id"] for r in validation}
    tag = re.compile(r"(?i)\b(?:target |assigned |intended )?(?:tier|label|classification)\s*[:=]\s*(?:mechanical|routine|host-tools|strong|security-critical)\b")
    cue = re.compile(r"(?i)\b(?:mechanical|routine|host-tools|strong|security-critical)\b")
    cues = {}
    for name, subset in (("real_train", real_train), ("synthetic_train", synthetic), ("real_validation", validation)):
        cues[name] = {"explicit_label_tag_rows": [r["task_id"] for r in subset if tag.search(r["task_text"])],
                      "literal_tier_word_rows": sum(bool(cue.search(r["task_text"])) for r in subset),
                      "interpretation": "A tier word can be ordinary launch-time task language; explicit target-label tags are checked separately."}
    vr, probabilities, raw_selection = predictions(out, split="validation")
    selected = json.loads((out / "cascade-selection.json").read_text())
    fallback = fallback_labels(out)
    values = probabilities[selected["chosen_predictor"]]
    decisions = [guarded_prediction(row, p, selected["threshold"], fallback[hashlib.sha256(row["task_text"].encode()).hexdigest()])[0]
                 for row, p in zip(vr, values)]
    heads = [json.loads((out / name).read_text()) for name in ("trained_real.json", "trained_synthetic.json")]
    search = {"regularization_trials": sum(len(h["trials"]) for h in heads),
              "temperature_candidates_after_regularization": sum(len(h.get("temperature_candidates", [.5, .75, 1, 1.5, 2, 3, 5])) for h in heads),
              "ensemble_weight_candidates": len(raw_selection.get("ensemble_weight_candidates", [0, .25, .5, .75, 1])),
              "joint_predictor_threshold_combinations": len(selected["trials"])}
    native_report = args.data_dir / "finetune-corrected/report.json"
    if native_report.exists():
        search["completed_native_epoch_lr_candidates"] = len(json.loads(native_report.read_text())["trials"])
    batch = None
    native_train = out / "native-train.jsonl"
    if native_train.exists():
        shuffled = read(native_train)
        random.Random(20261207).shuffle(shuffled)
        batch = [{"synthetic": r["task_id"].startswith("synthetic-"),
                  "tier": max(r["gold"]["tier"]["probabilities"], key=r["gold"]["tier"]["probabilities"].get)} for r in shuffled[198:200]]
    result = {"scope": "TRAIN and TRAIN-carved validation only; real holdout not scored",
              "input_sha256": {p.name: sha(p) for p in (out / "rows.jsonl", out / "cascade-selection.json")},
              "shared_real_families": sorted(families_train & families_val),
              "real_train_vs_validation": compare(real_train, validation),
              "synthetic_train_vs_real_validation": compare(synthetic, validation), "label_cues": cues,
              "search_size": search, "chosen_validation": categorical_metrics(vr, decisions),
              "cluster_bootstrap": bootstrap(vr, decisions), "native_epoch1_step100_batch": batch,
              "training_loss_interpretation": "Native log_every loss is the current two-row mini-batch, not the epoch mean. Generalization must be assessed with saved-checkpoint validation loss/confusion."}
    (out / "overfit-audit.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"shared_real_families": result["shared_real_families"],
        "real_max_jaccard": result["real_train_vs_validation"]["maximum_token_jaccard"],
        "synthetic_max_jaccard": result["synthetic_train_vs_real_validation"]["maximum_token_jaccard"],
        "explicit_label_tag_counts": {k: len(v["explicit_label_tag_rows"]) for k, v in cues.items()},
        "search_size": search, "cluster_bootstrap": result["cluster_bootstrap"], "batch100": batch}, sort_keys=True))


if __name__ == "__main__":
    main()
