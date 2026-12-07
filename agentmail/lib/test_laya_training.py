"""Prove train/validation selection is independent of holdout gold labels.

Small synthetic numeric features exercise the actual fit stage offline. Skipped
under stdlib-only Python; run in the task's existing Laya environment. These
fixtures are not part of the real experiment or its reported metrics.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

try:
    import numpy  # noqa: F401
except ImportError:
    numpy = None


@unittest.skipIf(numpy is None, "training independence check needs the Laya environment")
class TrainingIndependenceTests(unittest.TestCase):
    def test_transfer_distribution_counts_real_training_rows_only(self):
        source = Path(__file__).resolve().parents[1] / "research/layaroute/train_router.py"
        spec = importlib.util.spec_from_file_location("laya_transfer_cohort_test", source)
        pipeline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pipeline)
        train = [{"label": "security-critical", "synthetic": False}, {"label": "mechanical", "synthetic": True}]
        val = [{"label": "strong", "synthetic": False}]
        held = [{"label": "routine", "synthetic": False, "family_id": "unseen"}]
        train_p = numpy.array([[1, 0, 0, 0, 0], [0, 0, 0, 1, 0]])
        other_p = numpy.array([[1, 0, 0, 0, 0]])
        names = ("trained_real", "trained_synthetic")
        cohort = {"excluding_seen_family": {"approaches": {"raw_" + name: {} for name in names}}}
        with mock.patch.object(pipeline, "predictions", side_effect=[
                (train, {name: train_p for name in names}, {}),
                (val, {name: other_p for name in names}, {})]):
            result = pipeline.transfer_diagnostics(Path("."), held, {name: other_p for name in names}, cohort, [])
        counts = result["per_tier_top_choice_distributions"]["trained_synthetic"]["real_train"]
        self.assertEqual(sum(counts.values()), 1)
        self.assertEqual(counts["security-critical"], 1)
        self.assertEqual(counts["mechanical"], 0)
        self.assertFalse(result["frozen_head_transfer"]["trained_real"]["synthetic_cohort_is_in_sample"])
        self.assertTrue(result["frozen_head_transfer"]["trained_synthetic"]["synthetic_cohort_is_in_sample"])

    def test_report_verdict_uses_unseen_cohort_and_does_not_choose_native_after_test(self):
        source = Path(__file__).resolve().parents[1] / "research/layaroute/train_router.py"
        spec = importlib.util.spec_from_file_location("laya_seen_cohort_test", source)
        pipeline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pipeline)
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            out = data / "phase2b"
            out.mkdir()
            (data / "model-tiers.json").write_text("{}")
            rows = []
            for index, label in enumerate(["security-critical"] * 10 + ["strong", "routine", "host-tools"] + ["security-critical"] * 30):
                rows.append({"task_id": f"fixture-{index}", "task_text": f"Synthetic cohort fixture {index}",
                    "label": label, "split": "holdout", "synthetic": False,
                    "family_id": "seen" if index >= 13 else f"family-{index}", "security_floor_evidence": []})
            primary = numpy.zeros((len(rows), len(pipeline.TIERS)))
            native = numpy.zeros_like(primary)
            fallback = {}
            import hashlib
            for index, row in enumerate(rows):
                primary[index, pipeline.TIERS.index("strong" if index < 2 else row["label"])] = 1
                native[index, pipeline.TIERS.index(row["label"])] = 1
                fallback[hashlib.sha256(row["task_text"].encode()).hexdigest()] = {
                    "tier": row["label"], "confidence": .99, "host_tools_required": False}
            config = {"chosen_predictor": "trained_synthetic", "threshold": 0}
            native_config = {"chosen_predictor": "fine_tuned", "threshold": 0}
            (out / "frozen-primary.json").write_text(json.dumps(config))
            (out / "native-cascade-selection.json").write_text(json.dumps(native_config))
            plan = {"native_compared": True, "artifact_sha256": {}, "primary_config": "frozen-primary.json",
                "primary_config_sha256": pipeline.sha(out / "frozen-primary.json"),
                "native_config": "native-cascade-selection.json", "native_config_sha256": pipeline.sha(out / "native-cascade-selection.json"),
                "declared_primary_config": "frozen-primary.json", "excluded_family_ids": ["seen"]}
            (out / "holdout-plan.json").write_text(json.dumps(plan))
            pipeline.write(out / "rows.jsonl", rows + [{"label": "routine", "split": "train", "synthetic": False}])
            (out / "recheck-application.json").write_text("{}")
            with mock.patch.object(pipeline, "predictions", return_value=(rows, {"trained_synthetic": primary, "fine_tuned": native}, {})), \
                    mock.patch.object(pipeline, "fallback_labels", return_value=fallback), \
                    mock.patch.object(pipeline, "bootstrap_metrics", return_value={}), \
                    mock.patch.object(pipeline, "transfer_diagnostics", return_value={}), \
                    contextlib.redirect_stdout(io.StringIO()):
                pipeline.report(out)
            result = json.loads((out / "report.json").read_text())
            self.assertTrue(result["cohorts"]["including_seen_family"]["approaches"]["primary_with_floor"]["passes"])
            self.assertFalse(result["cohorts"]["excluding_seen_family"]["approaches"]["primary_with_floor"]["passes"])
            self.assertTrue(result["cohorts"]["excluding_seen_family"]["approaches"]["native_alternative_with_floor"]["passes"])
            self.assertEqual(result["outcome"], "strong-only-selector-laya-shadow")

    def test_report_refuses_to_open_holdout_before_native_choice_is_frozen(self):
        source = Path(__file__).resolve().parents[1] / "research/layaroute/train_router.py"
        spec = importlib.util.spec_from_file_location("laya_holdout_gate_test", source)
        pipeline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pipeline)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "holdout-plan.json").write_text(json.dumps({"native_compared": False}))
            with mock.patch.object(pipeline, "predictions") as predictions:
                with self.assertRaisesRegex(ValueError, "must be frozen"):
                    pipeline.report(out)
            predictions.assert_not_called()
            self.assertFalse((out / "report.json").exists())
    def test_outcome_rule_uses_only_predeclared_primary_and_strong_selector(self):
        source = Path(__file__).resolve().parents[1] / "research/layaroute/train_router.py"
        spec = importlib.util.spec_from_file_location("laya_outcome_rule_test", source)
        pipeline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pipeline)
        def score(ba, recall):
            return {"balanced_accuracy": ba, "per_class": {"security-critical": {"recall": recall}}}
        self.assertEqual(pipeline.outcome_rule(score(.7, .95), score(1, 1)), "primary-to-independent-review")
        self.assertEqual(pipeline.outcome_rule(score(.69, 1), score(.8, .95)), "strong-only-selector-laya-shadow")
        self.assertEqual(pipeline.outcome_rule(score(1, .94), score(1, .94)), "stop")

    def test_native_exports_exclude_holdout_and_preserve_choice_order(self):
        source = Path(__file__).resolve().parents[1] / "research/layaroute/train_router.py"
        spec = importlib.util.spec_from_file_location("laya_native_export_test", source)
        pipeline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pipeline)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            pipeline.write(out / "rows.jsonl", [{"task_id": split, "task_text": "A self-contained synthetic fixture",
                "label": "routine", "split": split} for split in ("train", "validation", "holdout")])
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.native_inputs(out)
            for split in ("train", "validation"):
                exported = pipeline.read(out / f"native-{split}.jsonl")
                self.assertEqual([r["task_id"] for r in exported], [split])
                self.assertEqual(tuple(exported[0]["questions"]["tier"]["criteria"]), pipeline.TIERS)

    def test_changing_holdout_gold_cannot_change_fitted_parameters_or_selection(self):
        source = Path(__file__).resolve().parents[1] / "research/layaroute/train_router.py"
        spec = importlib.util.spec_from_file_location("laya_training_test_pipeline", source)
        pipeline = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pipeline)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            rows, features = [], []
            for index, tier in enumerate(pipeline.TIERS):
                for split in ("train", "validation", "holdout"):
                    row = {"task_id": f"fixture-{index}-{split}", "task_text": f"Independent fixture {index} {split}",
                           "label": tier, "split": split, "synthetic": False}
                    rows.append(row)
                    features.append({"key": pipeline.feature_key(row, "fixture"),
                                     "embedding": [int(i == index) for i in range(5)],
                                     "raw": [.8 if i == index else .05 for i in range(5)],
                                     "checkpoint_identity": "fixture"})
            pipeline.write(out / "rows.jsonl", rows)
            pipeline.write(out / "features.jsonl", features)
            (out / "feature-contract.json").write_text(json.dumps({"identity": "fixture"}))
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.fit(out)
            before = json.loads((out / "trained_real.json").read_text())
            chosen_before = json.loads((out / "selection.json").read_text())
            for row in rows:
                if row["split"] == "holdout":
                    row["label"] = "routine"
            pipeline.write(out / "rows.jsonl", rows)
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.fit(out)
            after = json.loads((out / "trained_real.json").read_text())
            chosen_after = json.loads((out / "selection.json").read_text())
            for key in ("weights", "temperature", "regularization"):
                self.assertEqual(before[key], after[key])
            for key in ("chosen", "ensemble_trained_weight", "validation"):
                self.assertEqual(chosen_before[key], chosen_after[key])


if __name__ == "__main__":
    unittest.main()
