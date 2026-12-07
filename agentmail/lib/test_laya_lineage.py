"""Offline checks for similarity-family grouping and explicit lineage edges."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "agentmail/research/layaroute/calibrate.py"
spec = importlib.util.spec_from_file_location("laya_calibrate_lineage_test", SCRIPT)
calibrate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibrate)


class LayaLineageTests(unittest.TestCase):
    def test_named_lineage_variants_share_families(self):
        tasks = [
            {"task_id": "relogin-1125", "task_text": "original secret recovery brief"},
            {"task_id": "reloginfix3-1125", "task_text": "fix for relogin task"},
            {"task_id": "relogin-rereview-1125", "task_text": "rereview same account work"},
            {"task_id": "zerofund-1125", "task_text": "stopped payment sequence"},
            {"task_id": "zerofundr-1125", "task_text": "RESUME prior approval and payment"},
            {"task_id": "agegatebuild-1124", "task_text": "age admission build"},
            {"task_id": "agefix-1125", "task_text": "fix for agegatebuild task"},
        ]
        groups = calibrate.family_groups(tasks)
        grouped = [{tasks[i]["task_id"] for i in group} for group in groups]
        self.assertTrue(any({"relogin-1125", "reloginfix3-1125", "relogin-rereview-1125"} <= g for g in grouped))
        self.assertTrue(any({"zerofund-1125", "zerofundr-1125"} <= g for g in grouped))
        self.assertTrue(any({"agegatebuild-1124", "agefix-1125"} <= g for g in grouped))

    def test_explicit_task_reference_connects_different_stems(self):
        tasks = [
            {"task_id": "alpha-root-1125", "task_text": "restore-state token baseline"},
            {"task_id": "followup-1126", "task_text": "resume alpha-root-1125. Preserve every existing snapshot byte."},
        ]
        groups = calibrate.family_groups(tasks)
        self.assertEqual(len(groups), 1)
        self.assertEqual(set(groups[0]), {0, 1})

    def test_private_sibling_override_connects_cross_project_briefs(self):
        tasks = [{"task_id": name, "task_text": text} for name, text in (
            ("red-audit-1124", "first implementation and its evidence"),
            ("blue-audit-1124", "second independent delivery surface"),
            ("green-audit-1124", "third unrelated naming convention"))]
        self.assertEqual(len(calibrate.family_groups(tasks)), 3)
        groups = calibrate.family_groups(tasks, [[r["task_id"] for r in tasks]])
        self.assertEqual(groups, [[0, 1, 2]])


if __name__ == "__main__":
    unittest.main()
