"""Verify phase-3 scoring pins, real-only isolation and advisory launch evidence.

Fixtures exercise mistakes that would change the study's verdict or roster model.
No private data, checkpoint, provider call, sealed cohort or actual launch is used.
"""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
sys.path.insert(0, str(ROOT / "agentmail/research/layaroute"))
import phase3
import laya_route


class Phase3ScoringTests(unittest.TestCase):
    def row(self, tier, host=False, family="f"):
        return {"task_id": tier, "tier": tier, "host_tools_required": host,
                "family": family, "task_text": "Fix bounded pagination", "floor_evidence": []}

    def test_false_security_promotion_counts_as_expensive_for_complexity(self):
        rows = [self.row("security-critical", True), self.row("strong"), self.row("routine")]
        decisions = [{"tier": t, "host_tools_required": h, "cascade_decisions": []}
                     for t, h in [("security-critical", True), ("strong", False), ("security-critical", False)]]
        result = phase3.score(rows, decisions)
        self.assertEqual(result["security_precision"], .5)
        self.assertEqual(result["security_recall"], 1.)
        self.assertEqual(result["complexity_ba"], .5)
        self.assertEqual(result["complexity"]["fp"], 1)
        self.assertFalse(result["passes"])

    def test_missing_class_is_undefined_and_cannot_qualify(self):
        result = phase3.score([self.row("security-critical", True)],
                             [{"tier": "security-critical", "host_tools_required": True, "cascade_decisions": []}])
        self.assertIsNone(result["complexity_ba"])
        self.assertFalse(result["passes"])

    def test_exactly_eighteen_declared_joint_candidates(self):
        self.assertEqual(len(phase3.CANDIDATES), 18)
        self.assertEqual(len({json.dumps(c, sort_keys=True) for c in phase3.CANDIDATES}), 18)

    def test_real_binary_schema_metadata_is_not_a_feature(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "train.jsonl"
            path.write_text(json.dumps({"id": "a", "family_id": "f", "task_text": "Fix pagination.",
                "security_critical": "no", "strength": "cheap", "host_tools_required": "yes",
                "security_floor_evidence": [], "metadata": {"model": "forbidden-input"}, "outcome": "success"}) + "\n")
            row = phase3.rows(path)[0]
            self.assertEqual(row["tier"], "routine")
            self.assertTrue(row["host_tools_required"])
            self.assertNotIn("metadata", row)
            self.assertNotIn("outcome", row)
            value = json.loads(path.read_text())
            value["synthetic"] = True
            path.write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                phase3.rows(path)

    def test_train_validation_overlap_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "data").mkdir()
            for name, task in (("train", "a"), ("validation", "b")):
                (base / "data" / (name + ".jsonl")).write_text(json.dumps({"id": task,
                    "family_id": "same", "task_text": task, "security_critical": "no", "strength": "cheap", "host_tools_required": "no"}))
            with self.assertRaisesRegex(ValueError, "share a family"):
                phase3.load_data(base)

    def test_runtime_dispatch_preserves_raw_floor_input(self):
        raw = "Read tokens from Wallet Keys and verify."
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "router-config.json").write_text('{"version":3}')
            with mock.patch.object(laya_route, "data_directory", return_value=Path(tmp)), \
                 mock.patch("laya_phase3.route_phase3", return_value={"tier": "security-critical"}) as route:
                laya_route.route_task(raw)
            self.assertEqual(route.call_args.args[0], raw)

    def test_evaluation_never_overwrites_or_repeats_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            freeze = base / "freeze.json"
            freeze.write_text(json.dumps({"source_sha256": {}, "artifacts_sha256": {}}))
            output = base / "existing"
            output.mkdir()
            with self.assertRaisesRegex(ValueError, "refusing to repeat"):
                phase3.evaluate(base / "unread.jsonl", freeze, output, 2)


if __name__ == "__main__":
    unittest.main()
