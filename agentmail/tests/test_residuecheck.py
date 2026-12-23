"""residue-check on temp dirs and a temp HOME only: thresholds, once-a-day mail, --apply scope."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "lib"))
sys.path.insert(0, str(BASE / "tests"))
import residuecheck as rc
import test_treesweep as tt

DAY = 86400


class ResidueCheck(unittest.TestCase):
    # Reuse the temp git repo, temp HOME and stub treehouse from the tree-sweep tests.
    setUp, git, tree = tt.TreeSweep.setUp, tt.TreeSweep.git, tt.TreeSweep.tree

    def mail_root(self):
        root = self.tmp / "mail"
        (root / "attachments" / "webchk-1").mkdir(parents=True)
        (root / "attachments" / "webchk-1" / "a.bin").write_text("x" * 5000)
        (root / "attachments" / "notes").mkdir()
        (root / "attachments" / "notes" / "n.md").write_text("n")
        (root / "roster.json").write_text(json.dumps({"agents": {"worker": {"role": "child", "status": "closed"}}}))
        return root

    def logs(self, root):
        d = root / "testlane-x" / "logs"
        d.mkdir(parents=True)
        old, new = d / "old.log", d / "new.log"
        old.write_text("o")
        new.write_text("n")
        os.utime(old, (time.time() - 20 * DAY,) * 2)
        return old, new

    def data(self, root):
        return rc.collect(root, self.repo, self.tmp / "home", {"worker"})

    def test_under_limits_reports_nothing(self):
        self.tree("a")
        self.assertEqual(rc.breaches(self.data(self.mail_root())), [])

    def test_each_threshold_trips(self):
        tree = self.tree("a")
        (self.tmp / "home" / ".Trash").mkdir()
        (self.tmp / "home" / ".Trash" / "t").write_text("x" * 5000)
        os.utime(tree, (time.time() - 5 * DAY,) * 2)
        root = self.mail_root()
        with mock.patch.multiple(rc, POOLS_TOTAL=1, TREE_SINGLE=1, ATTACHMENTS=1, TRASH=1):
            found = " | ".join(rc.breaches(self.data(root)))
        for word in ("treehouse pools hold", "5 days old", "attachments hold", "Trash holds"):
            self.assertIn(word, found)
        with mock.patch.multiple(rc, TREE_SINGLE=1):  # a fresh tree is not flagged
            os.utime(tree, None)
            self.assertNotIn("days old", " ".join(rc.breaches(self.data(root))))

    def test_attachments_flag_build_outputs_and_big_items(self):
        root = self.mail_root()
        with mock.patch.object(rc, "BIG_ITEM", 1):
            text = rc.report(self.data(root))
        self.assertRegex(text, r"webchk-1 BUILD-OUTPUT OVER-1GB")
        self.assertRegex(text, r"notes OVER-1GB")
        self.assertNotRegex(text, r"notes BUILD-OUTPUT")

    def test_mail_once_a_day(self):
        root, sent = self.mail_root(), []
        send = lambda *a: sent.append(a)
        self.assertFalse(rc.mail_once_a_day(root, "boss", [], send))
        self.assertTrue(rc.mail_once_a_day(root, "boss", ["x"], send, now=1000.0))
        self.assertFalse(rc.mail_once_a_day(root, "boss", ["x"], send, now=1000.0 + DAY - 1))
        self.assertTrue(rc.mail_once_a_day(root, "boss", ["x"], send, now=1000.0 + DAY + 1))
        self.assertEqual(len(sent), 2)

    def test_apply_touches_only_closed_seat_trees_and_old_logs(self):
        mine, other = self.tree("mine", holder="worker"), self.tree("other", holder="open-seat")
        root = self.mail_root()
        old, new = self.logs(root)
        attach = sorted(p.name for p in (root / "attachments").rglob("*"))
        out = subprocess.run([str(BASE / "bin" / "residue-check"), "--apply", "-d", str(root), "--repo-root", str(self.repo)],
                             env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=self.tmp)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertFalse(mine.exists())
        self.assertTrue(other.exists())
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())
        self.assertTrue((self.tmp / "home" / ".Trash" / "agentmail-logs" / "testlane-x-old.log").exists())
        self.assertEqual(attach, sorted(p.name for p in (root / "attachments").rglob("*")))

    def test_without_apply_nothing_moves(self):
        mine = self.tree("mine", holder="worker")
        root = self.mail_root()
        old, _ = self.logs(root)
        subprocess.run([str(BASE / "bin" / "residue-check"), "-d", str(root), "--repo-root", str(self.repo)],
                       env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=self.tmp, check=True)
        self.assertTrue(mine.exists() and old.exists())


if __name__ == "__main__":
    unittest.main()
