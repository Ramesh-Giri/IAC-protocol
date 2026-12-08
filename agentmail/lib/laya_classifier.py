"""Train and serve a softmax head on frozen local Laya encoder features.

The research pipeline owns splitting and selection; this module has no access
to labels at inference. Parameters live in the ignored site overlay. NumPy is
loaded only on the learned-head path, leaving ordinary launcher checks stdlib.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

TIERS = ("security-critical", "strong", "host-tools", "mechanical", "routine")


def softmax(logits):
    logits = np.asarray(logits, dtype=np.float64)
    exp = np.exp(logits - logits.max(axis=-1, keepdims=True))
    return exp / exp.sum(axis=-1, keepdims=True)


def design(embeddings, raw_probabilities):
    """Use normalized frozen encoder vectors and Laya's five log probabilities."""
    x = np.asarray(embeddings, dtype=np.float64)
    x = x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
    p = np.clip(np.asarray(raw_probabilities, dtype=np.float64), 1e-8, 1)
    p /= p.sum(axis=1, keepdims=True)
    return np.concatenate((x, np.log(p) / 5, np.ones((len(x), 1))), axis=1)


def fit_head(x, labels, regularization, steps=600):
    """Full-batch class-balanced softmax with deterministic Adam updates."""
    y = np.asarray(labels, dtype=int)
    target = np.eye(len(TIERS))[y]
    counts = np.bincount(y, minlength=len(TIERS))
    weights = np.array([len(y) / (max(1, counts[t]) * max(1, np.count_nonzero(counts))) for t in y])
    weights /= weights.sum()
    params = np.zeros((x.shape[1], len(TIERS)), dtype=np.float64)
    first = np.zeros_like(params)
    second = np.zeros_like(params)
    for step in range(1, steps + 1):
        error = (softmax(x @ params) - target) * weights[:, None]
        penalty = params.copy()
        penalty[-1] = 0  # no penalty on the intercept
        gradient = x.T @ error + regularization * penalty
        first = .9 * first + .1 * gradient
        second = .999 * second + .001 * gradient * gradient
        params -= .03 * (first / (1 - .9**step)) / (np.sqrt(second / (1 - .999**step)) + 1e-8)
    return params


def save_head(path: Path, params, temperature: float, metadata: dict):
    path.write_text(json.dumps({"version": 1, "tiers": list(TIERS),
        "weights": params.tolist(), "temperature": float(temperature),
        "feature_contract": "L2-normalized Laya encoder mean pool (512 tokens), log zero-shot probabilities / 5, intercept",
        **metadata}, sort_keys=True) + "\n")


def predict_head(embeddings, raw_probabilities, artifact: dict):
    if artifact.get("tiers") != list(TIERS):
        raise ValueError("learned Laya head has a different tier ordering")
    return softmax(design(embeddings, raw_probabilities) @ np.asarray(artifact["weights"]) /
                   float(artifact["temperature"]))
