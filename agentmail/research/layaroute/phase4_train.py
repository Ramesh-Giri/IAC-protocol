#!/usr/bin/env python3
"""Host-executor training/prediction for the committed full-encoder experiment.

The phase4 CLI validates private manifests before calling these entry points.
Uses cached local Laya and torch only; no download, cascade or sealed discovery.
Each trajectory saves epoch/RNG/optimizer provenance and reloads scored artifacts.
"""
from __future__ import annotations

import gc
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

SEED = 20261208


def imports():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    from laya import train as native
    return torch, native


def make_model(base, device):
    torch, native = imports()
    native_model, tokenizer, _ = native.load_checkpoint(str(base))
    encoder = native_model.encoder
    del native_model
    for parameter in encoder.parameters():
        parameter.requires_grad_(True)
    class MultiTask(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = encoder
            self.heads = torch.nn.ModuleDict({name: torch.nn.Linear(encoder.config.hidden_size, 2)
                                             for name in ("security", "strong", "host")})
        def forward(self, tokens):
            hidden = self.encoder(**tokens).last_hidden_state
            mask = tokens["attention_mask"].unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(1) / mask.sum(1).clamp_min(1)
            return {name: head(pooled) for name, head in self.heads.items()}
    return MultiTask().float().to(device), tokenizer


def tokens_for(tokenizer, texts):
    # Tokenization is precomputed once; rows never enter the package's choice API.
    return tokenizer(texts, truncation=True, max_length=512, padding=False,
                     return_attention_mask=True, return_token_type_ids=False)


def batch_tokens(torch, encoded, indices, tokenizer, device):
    values = [{k: encoded[k][i] for k in ("input_ids", "attention_mask")} for i in indices]
    return {k: v.to(device) for k, v in tokenizer.pad(values, padding=True, return_tensors="pt").items()}


def parameter_sha(model):
    digest = hashlib.sha256()
    for name, tensor in model.encoder.state_dict().items():
        digest.update(name.encode())
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def targets_weights(rows):
    from laya_binary import family_class_weights
    from laya_multitask import DECISIONS
    result = {}
    for name in DECISIONS:
        eligible = [i for i, row in enumerate(rows) if name != "strong" or row["tier"] != "security-critical"]
        labels = [int(rows[i]["host_tools_required"] if name == "host" else
                      rows[i]["tier"] == ("security-critical" if name == "security" else "strong")) for i in eligible]
        weights = family_class_weights(labels, [rows[i]["family"] for i in eligible]).tolist()
        full_labels, full_weights = [0] * len(rows), [0.] * len(rows)
        for i, label, weight in zip(eligible, labels, weights):
            full_labels[i], full_weights[i] = label, weight
        result[name] = {"labels": full_labels, "weights": full_weights,
                        "class_mass": [sum(w for w, y in zip(weights, labels) if y == c) for c in (0, 1)],
                        "eligible": len(eligible)}
    return result


def enable_activation_checkpointing(encoder):
    """Replay each encoder layer without retaining its forward activations."""
    encoder.activation_checkpointing_enable(activation_checkpointing_kwargs={
        "use_reentrant": False, "preserve_rng_state": True})
    if not encoder.is_gradient_checkpointing:
        raise ValueError("encoder activation checkpointing did not enable")


def train(rows, request, output, lr, metadata, device):
    from laya_multitask import model_text
    from phase3 import dump, sha
    torch, _ = imports()
    torch.set_num_threads(2)
    if device == "mps" and not torch.backends.mps.is_available():
        raise ValueError("MPS unavailable; executor must use its normal host runtime")
    random.seed(SEED)
    torch.manual_seed(SEED)
    if device == "mps":
        torch.mps.manual_seed(SEED)
    model, tokenizer = make_model(request["base_checkpoint"], device)
    enable_activation_checkpointing(model.encoder)
    encoded = tokens_for(tokenizer, [model_text(row, metadata) for row in rows])
    weights = targets_weights(rows)
    optimizer = torch.optim.AdamW([{"params": model.encoder.parameters(), "lr": lr},
                                  {"params": model.heads.parameters(), "lr": .0003}], weight_decay=.01)
    base_encoder = parameter_sha(model)
    initial = {"request_sha256": request["request_sha256"], "lr": lr, "metadata": metadata,
               "base_encoder_sha256": base_encoder, "trainable_encoder_parameters": sum(p.numel() for p in model.encoder.parameters() if p.requires_grad),
               "total_encoder_parameters": sum(p.numel() for p in model.encoder.parameters()),
               "weight_diagnostics": {k: {"class_mass": v["class_mass"], "eligible": v["eligible"]} for k, v in weights.items()},
               "torch_version": str(torch.__version__), "device": device, "seed": SEED,
               "activation_checkpointing": {"enabled": True, "use_reentrant": False, "preserve_rng_state": True}}
    output.mkdir(parents=True, exist_ok=True)
    provenance = output / "provenance.json"
    if provenance.exists() and json.loads(provenance.read_text()) != initial:
        raise ValueError("trajectory provenance changed; refuse resume")
    dump(provenance, initial)
    completed = [epoch for epoch in range(1, 6) if (output / f"epoch-{epoch}.json").exists()]
    start_epoch = 0
    history = []
    if completed:
        if completed != list(range(1, max(completed) + 1)):
            raise ValueError("noncontiguous completed trajectory")
        start_epoch = max(completed)
        receipt = json.loads((output / f"epoch-{start_epoch}.json").read_text())
        checkpoint = output / receipt["resume_file"]
        if sha(checkpoint) != receipt["resume_sha256"]:
            raise ValueError("resume checkpoint mismatch")
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        if state["provenance"] != initial or state["epoch"] != start_epoch:
            raise ValueError("resume state identity mismatch")
        model.load_state_dict(state["model"], strict=True)
        optimizer.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["torch_rng"])
        random.setstate(state["python_rng"])
        if device == "mps":
            torch.mps.set_rng_state(state["mps_rng"])
        history = state["history"]
    for epoch in range(start_epoch + 1, 6):
        start = time.monotonic()
        model.train()
        order = list(range(len(rows)))
        random.shuffle(order)
        epoch_loss, updates, encoder_gradients = 0., 0, 0
        for offset in range(0, len(order), 16):
            window = order[offset:offset + 16]
            optimizer.zero_grad(set_to_none=True)
            for position in range(0, len(window), 2):
                indices = window[position:position + 2]
                logits = model(batch_tokens(torch, encoded, indices, tokenizer, device))
                loss = sum((torch.nn.functional.cross_entropy(logits[name], torch.tensor([weights[name]["labels"][i] for i in indices], device=device), reduction="none") *
                            torch.tensor([weights[name]["weights"][i] for i in indices], device=device)).sum() for name in logits)
                # Unbiased whole-cohort weighted mean for an accumulation window.
                loss = loss * len(rows) / len(window)
                if not torch.isfinite(loss):
                    raise ValueError("nonfinite training loss")
                loss.backward()
                epoch_loss += float(loss.detach().cpu())
            norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
            if not torch.isfinite(norm):
                raise ValueError("nonfinite training gradient")
            encoder_gradients += int(any(p.grad is not None and bool(torch.count_nonzero(p.grad)) for p in model.encoder.parameters()))
            optimizer.step()
            updates += 1
            if updates % 25 == 0:
                print(f"training: lr={lr} metadata={metadata} epoch={epoch} updates={updates}", file=sys.stderr, flush=True)
        encoder_sha = parameter_sha(model)
        if encoder_sha == base_encoder or not encoder_gradients:
            raise ValueError("full encoder did not update")
        metrics = {"epoch": epoch, "loss_sum": epoch_loss, "updates": updates,
                   "encoder_nonzero_gradient_updates": encoder_gradients, "encoder_sha256": encoder_sha,
                   "elapsed_seconds": time.monotonic() - start}
        history.append(metrics)
        state = {"epoch": epoch, "model": {k: v.detach().cpu() for k, v in model.state_dict().items()},
                 "optimizer": optimizer.state_dict(), "torch_rng": torch.get_rng_state(),
                 "python_rng": random.getstate(), "mps_rng": torch.mps.get_rng_state() if device == "mps" else None,
                 "provenance": initial, "history": history}
        receipt = {**metrics, "provenance": initial}
        if epoch in (3, 5):
            checkpoint = output / f"epoch-{epoch}.pt"
            temporary = checkpoint.with_suffix(".pt.tmp")
            torch.save({"epoch": epoch, "model": state["model"], "provenance": initial}, temporary)
            temporary.replace(checkpoint)
            receipt["checkpoint_sha256"] = sha(checkpoint)
        resume = output / f"resume-{epoch % 2}.pt"
        temporary = resume.with_suffix(".pt.tmp")
        torch.save(state, temporary)
        temporary.replace(resume)
        receipt.update(resume_file=resume.name, resume_sha256=sha(resume))
        # Receipt publication commits the completed epoch only after every artifact.
        receipt_tmp = output / f"epoch-{epoch}.json.tmp"
        dump(receipt_tmp, receipt)
        receipt_tmp.replace(output / f"epoch-{epoch}.json")
        print(f"completed: lr={lr} metadata={metadata} epoch={epoch} encoder={encoder_sha}", file=sys.stderr, flush=True)
        del state
    del model, optimizer
    gc.collect()
    if device == "mps":
        torch.mps.empty_cache()


def predict(rows, request, checkpoint, metadata, device):
    from laya_multitask import DECISIONS, model_text
    torch, _ = imports()
    if device == "mps" and not torch.backends.mps.is_available():
        raise ValueError("MPS unavailable")
    model, tokenizer = make_model(request["base_checkpoint"], device)
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if state["provenance"]["request_sha256"] != request["request_sha256"] or state["provenance"]["metadata"] != metadata or state["epoch"] not in (3, 5):
        raise ValueError("prediction checkpoint identity mismatch")
    model.load_state_dict(state["model"], strict=True)
    model.eval()
    encoded = tokens_for(tokenizer, [model_text(row, metadata) for row in rows])
    result = []
    with torch.no_grad():
        for start in range(0, len(rows), 2):
            indices = list(range(start, min(start + 2, len(rows))))
            logits = model(batch_tokens(torch, encoded, indices, tokenizer, device))
            values = {k: torch.softmax(v, -1)[:, 1].cpu().tolist() for k, v in logits.items()}
            result.extend({name: values[name][i] for name in DECISIONS} for i in range(len(indices)))
    del state, model
    gc.collect()
    if device == "mps":
        torch.mps.empty_cache()
    return result
