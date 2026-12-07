"""Shared deterministic post-inference rails for research and live routing.

The Laya confidence threshold is fit on train-carved validation. A strong-model
decision below the fixed .8 confidence floor promotes one tier. Category-only
security evidence is applied last. No models, text parsing or side effects.
"""
STRONG_CONFIDENCE_FLOOR = .8
STRENGTH = ("mechanical", "routine", "strong", "security-critical")


def stronger(tier):
    index = STRENGTH.index(tier) if tier in STRENGTH else 1
    return STRENGTH[min(index + 1, len(STRENGTH) - 1)]


def apply(tier, confidence, threshold, floor_evidence=(), strong=None):
    path = "laya"
    reasons = []
    if confidence < threshold:
        if strong is None:
            tier = stronger(tier)
            path = "fallback"
            reasons.append("low-confidence:one-tier-promotion")
        else:
            tier = strong["tier"]
            path = "cascade"
            reasons.append("low-confidence:strong-cascade")
            if strong["confidence"] < STRONG_CONFIDENCE_FLOOR:
                tier = stronger(tier)
                reasons.append("strong-low-confidence:one-tier-promotion")
    if floor_evidence:
        tier = "security-critical"
        path = "floor"
        reasons.append("security-intent-floor")
    return tier, path, reasons


def strong_only(strong, floor_evidence=()):
    """The predeclared no-Laya selector: floor, then strong confidence rail."""
    tier, path, reasons = strong["tier"], "cascade", ["strong-selector"]
    if floor_evidence:
        tier, path = "security-critical", "floor"
        reasons.append("security-intent-floor")
    if strong["confidence"] < STRONG_CONFIDENCE_FLOOR:
        tier = stronger(tier)
        reasons.append("strong-low-confidence:one-tier-promotion")
    return tier, path, reasons
