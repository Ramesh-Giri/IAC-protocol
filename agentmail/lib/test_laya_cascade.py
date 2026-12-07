"""Validate inference-only transport boundaries and shared post-inference policy.

Uses fake CLI event streams, never model calls. Exercises tool attempts, invalid
identity/confidence and unavailable inference so those cannot qualify routing.
"""
import json
import subprocess
import unittest
import tempfile
from pathlib import Path
from unittest import mock

import laya_cascade as cascade
import laya_policy as policy


class CascadeBoundaryTests(unittest.TestCase):
    def test_command_preserves_rules_and_disables_tool_features(self):
        argv = cascade.command("codex", ".", "response.json")
        self.assertNotIn("--ignore-rules", argv)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)
        self.assertIn("read-only", argv)
        for feature in ("hooks", "plugins", "apps", "shell_tool", "multi_agent"):
            self.assertIn(feature, argv)

    def test_inference_rejects_tool_events_before_returning_a_label(self):
        events = json.dumps({"type": "item.completed", "item": {"type": "command_execution"}})
        with mock.patch.object(cascade.shutil, "which", return_value="codex"), \
                mock.patch.object(cascade.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, events, "")):
            with self.assertRaisesRegex(RuntimeError, "tool"):
                cascade.infer("Fix pagination")

    def test_result_rejects_stale_identity_and_nonfinite_confidence(self):
        for key, confidence in (("wrong", .9), ("expected", float("nan")), ("expected", 1.1)):
            with self.subTest(key=key, confidence=confidence), self.assertRaises(ValueError):
                cascade.validate({"key": key, "tier": "routine", "host_tools_required": False,
                                  "confidence": confidence}, "expected")

    def test_shared_low_confidence_promotion_and_floor(self):
        low_strong = {"tier": "routine", "confidence": .6}
        self.assertEqual(policy.apply("mechanical", .2, .8, (), low_strong)[:2], ("strong", "cascade"))
        self.assertEqual(policy.apply("mechanical", .2, .8, ("custody",), low_strong)[:2], ("security-critical", "floor"))
        self.assertEqual(policy.apply("mechanical", .2, .8)[:2], ("routine", "fallback"))

    def test_strong_only_order_preserves_the_predeclared_rails(self):
        for tier in ("mechanical", "routine", "host-tools", "strong", "security-critical"):
            for confidence in (.1, .79, .8, .99):
                for floor in ((), ("custody",)):
                    strong = {"tier": tier, "confidence": confidence}
                    expected = policy.apply(tier, 0, 1.01, floor, strong)[0]
                    self.assertEqual(policy.strong_only(strong, floor)[0], expected)

    def test_live_inference_never_mutates_the_frozen_evaluation_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            text = "Fix pagination against the supplied examples"
            seed_row = {"key": cascade.packet(text)["brief"]["key"], "tier": "routine",
                        "host_tools_required": False, "confidence": .9,
                        "model": cascade.MODEL, "effort": cascade.EFFORT, "cache_key": cascade.cache_key(text)}
            seed = root / "seed.jsonl"
            seed.write_text(json.dumps(seed_row) + "\n")
            before = seed.read_bytes()
            live = root / "live.jsonl"
            with mock.patch.object(cascade, "infer") as infer:
                result = cascade.cached_infer(text, live, seed_path=seed)
            infer.assert_not_called()
            self.assertEqual(result, seed_row)
            self.assertFalse(live.exists())
            new_text = "A different independent brief"
            live_row = {**seed_row, "key": cascade.packet(new_text)["brief"]["key"], "cache_key": cascade.cache_key(new_text)}
            with mock.patch.object(cascade, "infer", return_value=live_row):
                cascade.cached_infer(new_text, live, seed_path=seed)
            self.assertEqual(seed.read_bytes(), before)
            self.assertEqual(json.loads(live.read_text()), live_row)


if __name__ == "__main__":
    unittest.main()
