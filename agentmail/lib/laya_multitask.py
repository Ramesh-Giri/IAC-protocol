"""Pure phase-4 input and three-head decision contract.

Consumed by research training/evaluation, independent of torch and providers.
Only project metadata and brief-derived repo/extension tokens are inputs.
The caller supplies private rows and cascade records; this module has no writes.
"""
from __future__ import annotations

import math
import re

from laya_contract import sanitize_text

DECISIONS = ("security", "strong", "host")
THRESHOLD = .75
CANDIDATES = [{"lr": lr, "epochs": epochs, "metadata": metadata}
              for lr in (1e-5, 2e-5) for epochs in (3, 5) for metadata in (True, False)]
FLOOR_SHA = "a9c1f6d3c8ff8ce7c8b38dae0fa100d91f100df01c76377f5f5c5c8cb803ac58"


def safe_token(value):
    """No arbitrary metadata prose or label-shaped field is admitted."""
    value = sanitize_text(value, 48) if isinstance(value, str) else "unknown"
    return value.lower() if re.fullmatch(r"[A-Za-z0-9_.-]{1,48}", value) else "unknown"


def metadata_prefix(text, metadata):
    project = safe_token(metadata.get("project"))
    # Only explicit repository-style paths/names survive; no directory enumeration.
    repos = sorted(set(re.findall(r"\b([A-Za-z0-9_-]+(?:_app|_sdk|_backend|_website|_platform|\.git))\b", text)))[:6]
    extensions = sorted(set(re.findall(r"\b[A-Za-z0-9_-]+\.(py|js|ts|tsx|jsx|dart|kt|java|swift|rs|go|sh|json|yaml|yml|md|html|css|toml|sql)\b", text, re.I)))[:12]
    return (f"[project={project}; repos={','.join(repos) or 'unknown'}; "
            f"ext={','.join(extensions) or 'unknown'}]")[:320]


def model_text(row, metadata):
    text = sanitize_text(row["task_text"])
    return metadata_prefix(text, row.get("input_metadata", {})) + "\n" + text if metadata else text


def needed(probabilities, floor=False):
    if set(probabilities) != set(DECISIONS) or any(type(p) not in (int, float) or not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities.values()):
        raise ValueError("three finite binary probabilities required")
    return [name for name in DECISIONS if not (name == "security" and floor)
            and max(probabilities[name], 1 - probabilities[name]) < THRESHOLD]


def decide(probabilities, floor=False, cascade=None):
    low = needed(probabilities, floor)
    bits = {name: p >= .5 for name, p in probabilities.items()}
    if low:
        if cascade is None or cascade.get("tier") not in {"security-critical", "strong", "routine", "mechanical", "host-tools"} or type(cascade.get("host_tools_required")) is not bool:
            raise ValueError("uncertain decisions require a valid cascade")
        for name in low:
            bits[name] = (cascade["host_tools_required"] if name == "host" else
                          cascade["tier"] == "security-critical" if name == "security" else
                          cascade["tier"] in {"security-critical", "strong"})
    return {"tier": "security-critical" if floor or bits["security"] else "strong" if bits["strong"] else "routine",
            "host_tools_required": bits["host"], "cascade_decisions": low, "binary": bits, "floor": bool(floor)}


def candidate_id(candidate):
    if candidate not in CANDIDATES:
        raise ValueError("candidate outside committed search")
    return f"lr{candidate['lr']:.0e}-e{candidate['epochs']}-meta{int(candidate['metadata'])}"
