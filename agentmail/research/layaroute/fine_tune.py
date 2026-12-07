#!/usr/bin/env python3
"""Fine-tune the native Laya checkpoint using train-only class-weighted CE.

Reads separate TRAIN and TRAIN-carved family validation exports only. Runs two
prospective learning rates, selects epoch/checkpoint by validation balanced
accuracy then security recall, and saves the exact selected checkpoint privately.
The real holdout is never opened. Uses installed laya.train APIs and PyTorch;
does not edit the package, system Python, runtime permissions or site policy.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from laya_classifier import TIERS
from calibrate import metric_rows


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def score(records):
    predicted, gold = [], []
    for _, logits, target, k in records:
        predicted.append(TIERS[int(max(range(k), key=lambda i: logits[i]))])
        gold.append(TIERS[int(max(range(k), key=lambda i: target[i]))])
    return metric_rows(gold, predicted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--device", choices=("mps", "cpu"), default="mps")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--encoder-lrs", type=float, nargs="+", default=[1e-5, 3e-5])
    parser.add_argument("--micro-batch", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261207)
    parser.add_argument("--timebox-seconds", type=int, default=7200)
    args = parser.parse_args()
    if not 1 <= args.timebox_seconds <= 7200 or not 1 <= args.epochs <= 8:
        parser.error("timebox must be 1..7200 seconds and epochs 1..8")
    import numpy as np
    import torch
    from laya import train as native
    from laya.calibrate import fit_temperature_map
    if args.device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("MPS unavailable in this runtime; use an authorized GPU-capable seat")
    train_rows, val_rows = read(args.train), read(args.validation)
    train_ids = {r["task_id"] for r in train_rows}
    if train_ids.intersection(r["task_id"] for r in val_rows):
        raise ValueError("TRAIN and validation IDs overlap")
    if not train_rows or not val_rows:
        raise ValueError("TRAIN and validation exports must both be non-empty")
    if any(tuple(r["questions"]["tier"]["criteria"]) != TIERS for r in train_rows + val_rows):
        raise ValueError("native choice order differs from the shared runtime contract")
    # No option shuffling: weights correspond to the shared contract's fixed order.
    labels = [max(TIERS, key=lambda t: r["gold"]["tier"]["probabilities"][t]) for r in train_rows]
    counts = collections.Counter(labels)
    class_weights = [len(labels) / (len(TIERS) * max(1, counts[t])) for t in TIERS]
    original_loss = native.soft_ce_loss

    def weighted_loss(logits, target, mask):
        weights = torch.tensor(class_weights, dtype=logits.dtype, device=logits.device)
        logp = torch.log_softmax(logits.masked_fill(~mask, -1e4), dim=-1)
        row_weights = (target * weights).sum(-1)
        return (-target * logp).sum(-1).mul(row_weights).sum() / row_weights.sum().clamp_min(1e-8)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    provenance = {"train_sha256": digest(args.train), "validation_sha256": digest(args.validation),
        "base_weights_sha256": digest(args.base / "model.safetensors"),
        "script_sha256": digest(Path(__file__)), "class_counts": dict(counts),
        "class_weights": dict(zip(TIERS, class_weights)), "device": args.device,
        "seed": args.seed, "torch": torch.__version__, "epochs": args.epochs,
        "encoder_lrs": args.encoder_lrs, "micro_batch": args.micro_batch, "grad_accum": args.grad_accum,
        "selection": "TRAIN-carved validation balanced accuracy, security-critical recall tie-break; holdout not opened"}
    (args.output_dir / "provenance.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
    start = time.monotonic()
    deadline = start + args.timebox_seconds
    trials = []
    best = None
    selected = args.output_dir / "selected-checkpoint"

    def expired(signum, frame):
        raise TimeoutError("native fine-tune reached its compute timebox")

    previous_alarm = signal.signal(signal.SIGALRM, expired)
    signal.alarm(args.timebox_seconds)
    try:
        native.soft_ce_loss = weighted_loss
        for learning_rate in args.encoder_lrs:
            if time.monotonic() >= deadline:
                break
            random.seed(args.seed)
            np.random.seed(args.seed)
            torch.manual_seed(args.seed)
            model, tokenizer, cfg = native.load_checkpoint(str(args.base))
            device = torch.device(args.device)
            model.to(device)
            max_len, head_len = cfg.get("max_len", 512), cfg.get("head_max_len", 192)
            train_items, skipped = native.items_from_rows(tokenizer, train_rows, max_len, head_len)
            val_items, skipped_val = native.items_from_rows(tokenizer, val_rows, max_len, head_len)
            if skipped or skipped_val or len(train_items) != len(train_rows) or len(val_items) != len(val_rows):
                raise ValueError("native Laya input conversion dropped an example")
            config = native.TrainConfig(epochs=args.epochs, micro_batch=args.micro_batch,
                grad_accum=args.grad_accum, encoder_lr=learning_rate, head_lr=3e-4,
                loss="soft-ce", freeze_encoder=False, shuffle_options=(), seed=args.seed,
                calib_frac=0, amp=False, gradient_checkpointing=True, log_every=25)

            def epoch_end(epoch, loss):
                nonlocal best
                records = native.calibration_records(model, tokenizer, val_items, device, max_len, head_len, batch_size=args.micro_batch)
                metrics = score(records)
                recall = metrics["per_class"]["security-critical"]["recall"] or 0
                row = {"encoder_lr": learning_rate, "epoch": epoch + 1, "training_loss": loss,
                       "validation": metrics, "elapsed_seconds": time.monotonic() - start}
                trials.append(row)
                key = (metrics["balanced_accuracy"], recall, -loss)
                if best is None or key > best[0]:
                    fitted = fit_temperature_map(records)
                    output_cfg = dict(cfg, temperature=fitted["temperature"], temperature_by_options=fitted["temperature_by_options"])
                    native.save_checkpoint(model, tokenizer, output_cfg, str(selected))
                    best = (key, row)
                    (args.output_dir / "selection.json").write_text(json.dumps({"selected": row, "trials": trials,
                        "provenance": provenance}, indent=2, sort_keys=True) + "\n")
                print(json.dumps({"encoder_lr": learning_rate, "epoch": epoch + 1,
                    "validation_balanced_accuracy": metrics["balanced_accuracy"], "validation_security_recall": recall,
                    "elapsed_seconds": row["elapsed_seconds"]}), flush=True)
                model.train()
            native.train_model(model, tokenizer, train_items, config, device, max_len, head_len, on_epoch_end=epoch_end)
            del model
            if args.device == "mps":
                torch.mps.empty_cache()
    except TimeoutError:
        print(json.dumps({"status": "timebox-reached", "selected_checkpoint_exists": selected.exists()}), flush=True)
    finally:
        native.soft_ce_loss = original_loss
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_alarm)
    if best is None:
        raise RuntimeError("no epoch completed; no qualified checkpoint was selected")
    # Qualify the saved float16 artifact after reload, rather than attributing
    # pre-save float32 predictions to its rounded weights.
    try:
        del model
    except UnboundLocalError:
        pass
    if args.device == "mps":
        torch.mps.empty_cache()
    saved_model, tokenizer, saved_cfg = native.load_checkpoint(str(selected))
    saved_model.to(torch.device(args.device))
    saved_val, dropped = native.items_from_rows(tokenizer, val_rows, saved_cfg.get("max_len", 512), saved_cfg.get("head_max_len", 192))
    if dropped:
        raise ValueError("saved checkpoint dropped a validation example")
    saved_records = native.calibration_records(saved_model, tokenizer, saved_val, torch.device(args.device),
        saved_cfg.get("max_len", 512), saved_cfg.get("head_max_len", 192), batch_size=args.micro_batch)
    report = {"selected": best[1], "trials": trials, "provenance": provenance,
              "selected_checkpoint_weights_sha256": digest(selected / "model.safetensors"),
              "saved_checkpoint_validation": score(saved_records),
              "elapsed_seconds": time.monotonic() - start, "holdout_opened": False}
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "complete", "selected": best[1], "checkpoint": str(selected)}, sort_keys=True))


if __name__ == "__main__":
    main()
