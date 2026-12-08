"""Behavioral checks of phase-3 precedence, capability rules and failed inference.

All fixtures are synthetic tests, never primary experiment training data.
Numerical checks use NumPy only when installed; launcher tests remain stdlib.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laya_binary import decide, host_rule, needs_cascade, probabilities


class BinaryRoutingTests(unittest.TestCase):
    def test_security_floor_overrides_both_heads_and_keeps_host(self):
        result = decide({"security": .01, "strong": .01}, .9, True, True)
        self.assertEqual(result["tier"], "security-critical")
        self.assertTrue(result["host_tools_required"])
        self.assertEqual(result["cascade_decisions"], [])

    def test_cascade_replaces_only_low_confidence_decisions(self):
        result = decide({"security": .99, "strong": .51}, .75, False,
                        cascade={"tier": "routine"})
        self.assertEqual(result["tier"], "security-critical")
        self.assertEqual(result["cascade_decisions"], ["strong"])
        result = decide({"security": .51, "strong": .01}, .75, False,
                        cascade={"tier": "security-critical"})
        self.assertEqual(result["tier"], "security-critical")
        self.assertEqual(result["cascade_decisions"], ["security"])

    def test_cascade_security_answer_is_expensive_for_strong_decision(self):
        result = decide({"security": .05, "strong": .55}, .75, False,
                        cascade={"tier": "security-critical"})
        self.assertEqual(result["tier"], "strong")
        self.assertEqual(result["cascade_decisions"], ["strong"])

    def test_fallback_threshold_is_strict_and_zero_never_calls(self):
        self.assertEqual(needs_cascade({"security": .75, "strong": .25}, .75), [])
        self.assertEqual(needs_cascade({"security": .5, "strong": .5}, 0), [])
        with self.assertRaises(ValueError):
            decide({"security": .51, "strong": .51}, .75, False)

    def test_nonfinite_probability_cannot_become_valid_route(self):
        with self.assertRaises(ValueError):
            decide({"security": float("nan"), "strong": .5}, .75, False)
        with self.assertRaises(ValueError):
            probabilities({"answers": {"security": {"probabilities": {"yes": float("inf"), "no": 1}}}})

    def test_host_rule_requires_behavior_and_respects_exclusions(self):
        positives = ["Verify in a browser that the page loads.", "Capture a screenshot of the native view.",
                     "Acceptance: run the emulator flow.", "flutter build apk", "Run adb install app.apk",
                     "Do not edit the UI, but test on a physical device."]
        negatives = ["Edit lib/browser.dart and android/app/build.gradle.",
                     "Do not run the emulator.", "Source-only browser review.", "Fix Flutter unit tests.",
                     "Never open the browser.", "Research browser APIs from source files."]
        for text in positives:
            self.assertTrue(host_rule(text), text)
        for text in negatives:
            self.assertFalse(host_rule(text), text)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is optional in stdlib launcher suite")
    def test_duplicate_family_rows_cannot_dominate_training(self):
        import numpy as np
        from laya_binary import family_class_weights, fit_head, softmax
        x = np.array([[-1., 1.], [-.8, 1.], [1., 1.], [.8, 1.]])
        y = [0, 0, 1, 1]
        families = ["a", "b", "c", "d"]
        expanded = np.concatenate((x, np.repeat(x[:1], 243, axis=0)))
        expanded_y = y + [0] * 243
        expanded_families = families + ["a"] * 243
        weights = family_class_weights(expanded_y, expanded_families)
        self.assertAlmostEqual(sum(w for w, label in zip(weights, expanded_y) if not label), .5)
        self.assertAlmostEqual(sum(w for w, family in zip(weights, expanded_families) if family == "a"), .25)
        np.testing.assert_allclose(softmax(x @ fit_head(x, y, .01, families)),
                                   softmax(x @ fit_head(expanded, expanded_y, .01, expanded_families)), atol=1e-12)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is optional in stdlib launcher suite")
    def test_binary_head_learns_both_classes_and_checks_shapes(self):
        import numpy as np
        from laya_binary import design, fit_head, predict_head
        embedding = [[-1., 0.], [-.9, .1], [1., 0.], [.9, .1]]
        p = [.2, .25, .8, .75]
        x = design(embedding, p)
        weights = fit_head(x, [0, 0, 1, 1], .01)
        values = predict_head(embedding, p, weights)
        self.assertTrue(np.all(values[:2] < .5))
        self.assertTrue(np.all(values[2:] > .5))
        with self.assertRaises(ValueError):
            fit_head(x, [0, 0, 0, 0], .01)
        with self.assertRaises(ValueError):
            predict_head(embedding, p, [[1, 2]])


if __name__ == "__main__":
    unittest.main()
