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

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "study fitting needs the existing Laya environment")
    def test_real_only_fit_select_roundtrip_ignores_unlisted_files(self):
        # Numerical fixture only; these examples never enter the real experiment.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "data").mkdir()
            out = base / "build"
            out.mkdir()
            train, validation, features = [], [], []
            for split, count in (("train", 8), ("validation", 4)):
                records = []
                for i in range(count):
                    security = i % 4 < 2
                    strong = i % 4 == 2
                    host = i % 2 == 0
                    row = {"id": split + str(i), "family_id": split + str(i),
                           "task_text": "Bounded source task " + split + str(i),
                           "security_critical": "yes" if security else "no", "strength": "strong" if strong else "cheap",
                           "host_tools_required": "yes" if host else "no", "security_floor_evidence": []}
                    records.append(row)
                    features.append({"embedding": [1. if security else -1., 1. if strong else -1., 1. if host else -1.],
                        "probabilities": {"security": .95 if security else .05, "strong": .95 if strong else .05,
                                          "host": .95 if host else .05}})
                (base / "data" / (split + ".jsonl")).write_text("".join(json.dumps(r) + "\n" for r in records))
            # No stage is allowed to enumerate unrelated labels or evaluation inputs.
            (base / "unlisted-labels.jsonl").write_text("THIS MUST NEVER BE OPENED")
            (out / "features.jsonl").write_text("fixture cache")
            original_read = Path.read_text
            def read(path, *args, **kwargs):
                if path.name == "unlisted-labels.jsonl":
                    raise AssertionError("unlisted labels were accessed")
                return original_read(path, *args, **kwargs)
            with mock.patch.object(Path, "read_text", read):
                train, validation = phase3.load_data(base)
                artifacts = phase3.fit(train, validation, features, out)
                predictions = phase3.predict(features[len(train):], artifacts)
                cascade = [{"tier": r["tier"]} for r in validation]
                report = phase3.select(validation, predictions, cascade, out)
            self.assertTrue(report["validation"]["passes"])
            self.assertEqual(report["choice"]["host_mode"], "learned")
            self.assertEqual(len(report["trials"]), 18)
            self.assertEqual(report["uncertainty"]["seed"], 20261208)

    def test_cascade_collection_uses_only_uncertain_briefs_and_resumes_failures(self):
        from laya_cascade import cache_key, packet
        rows = [{"task_text": text, "tier": "private-gold-not-in-prompt"}
                for text in ("First uncertain source task", "Second uncertain source task", "Confident task")]
        predictions = {name: [{"security": .51, "strong": .99}, {"security": .99, "strong": .51},
                             {"security": .99, "strong": .99}] for name in phase3.PREDICTORS}
        attempts = []
        failed_once = set()
        def infer(text, timeout):
            attempts.append(text)
            if text == rows[0]["task_text"] and text not in failed_once:
                failed_once.add(text)
                raise RuntimeError("temporary measurement failure")
            return {"key": packet(text)["brief"]["key"], "tier": "routine", "host_tools_required": False,
                    "confidence": .8, "cache_key": cache_key(text)}
        with tempfile.TemporaryDirectory() as tmp, mock.patch("laya_cascade.infer", side_effect=infer):
            out = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "successful records retained"):
                phase3.collect(rows, predictions, out)
            phase3.collect(rows, predictions, out)
            phase3.collect(rows, predictions, out)
            cache = phase3.jsonl(out / "cascade.jsonl")
            failures = phase3.jsonl(out / "cascade-failures.jsonl")
            self.assertEqual(len(failures), 1)
            self.assertEqual(failures[0]["error_type"], "RuntimeError")
            self.assertEqual(failures[0]["cache_key"], cache_key(rows[0]["task_text"]))
            self.assertEqual(len(cache), 2)
            self.assertEqual(attempts.count(rows[0]["task_text"]), 2)
            self.assertEqual(attempts.count(rows[1]["task_text"]), 1)
            self.assertNotIn(rows[2]["task_text"], attempts)
            self.assertTrue(all("private-gold" not in text for text in attempts))

    def test_blind_cascade_export_drops_all_gold_and_metadata(self):
        row = {"task_text": "Bounded uncertain task", "tier": "private-gold", "family": "private-family",
               "metadata": {"model": "assigned-model"}, "outcome": "success"}
        predictions = {name: [{"security": .51, "strong": .51}] for name in phase3.PREDICTORS}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            phase3.cascade_packets([row], predictions, out)
            exported = phase3.jsonl(out / "cascade-inputs.jsonl")[0]
            self.assertEqual(set(exported), {"task_text", "cache_key", "model", "effort", "prompt_sha256", "contract_sha256"})
            self.assertEqual(exported["task_text"], row["task_text"])
            exported["cache_key"] = "stale"
            with mock.patch("laya_cascade.infer") as infer, self.assertRaisesRegex(ValueError, "packet identity"):
                phase3.collect_requests([exported], out)
            infer.assert_not_called()

    def test_feature_cache_order_cannot_shuffle_training_labels(self):
        import hashlib
        rows = [{"task_text": "First task"}, {"task_text": "Second task"}]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "feature-contract.json").write_text(json.dumps({"identity": {}}))
            cached = [{"key": hashlib.sha256(json.dumps({"identity": {}, "text": row["task_text"]}, sort_keys=True).encode()).hexdigest(),
                       "embedding": [i]} for i, row in enumerate(rows)]
            (out / "features.jsonl").write_text("".join(json.dumps(r) + "\n" for r in reversed(cached)))
            values = phase3.cached_features(rows, out)
            self.assertEqual([r["embedding"] for r in values], [[0], [1]])

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "device comparison needs the existing Laya environment")
    def test_device_gate_rejects_argmax_and_cascade_boundary_changes(self):
        original = {"key": "same", "embedding": [1., 2.], "probabilities": {"security": .2, "strong": .6, "host": .7}}
        identical = json.loads(json.dumps(original))
        self.assertTrue(phase3.compare_device_features([original], [identical])["accepted"])
        identical["probabilities"]["strong"] = .4
        rejected = phase3.compare_device_features([original], [identical])
        self.assertFalse(rejected["accepted"])
        self.assertEqual(len(rejected["zero_shot_argmax_changes"]), 1)
        identical["probabilities"]["strong"] = .8
        rejected = phase3.compare_device_features([original], [identical])
        self.assertFalse(rejected["accepted"])
        self.assertEqual(rejected["cascade_threshold_changes"][0]["threshold"], .75)

    def test_cli_nested_choice_uses_indented_structured_output(self):
        from contextlib import redirect_stdout
        import io
        output = io.StringIO()
        with redirect_stdout(output):
            phase3.emit({"choice": {"predictor": "zero-shot", "threshold": .75}, "passes": True})
        self.assertEqual(output.getvalue(), 'choice:\n  predictor: "zero-shot"\n  threshold: 0.75\npasses: true\n')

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
