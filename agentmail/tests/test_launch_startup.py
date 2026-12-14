"""Replay tmux captures offline through the launch and verification path."""
import contextlib
import io
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch


LAUNCH = Path(__file__).resolve().parents[1] / "bin" / "agentmail-launch"

# Codex 0.177.x screen tails with fixture directory and task title.
TITLED = """› Ask Codex to do anything

  GPT-6.1-Sol medium · ~/Work/project · Check the project
  ← for agents · ? for shortcuts
"""
WARNING = """› Ask Codex to do anything

  GPT-6-Luna medium · ~/Work/project
  ← for agents ⚠ 1 warning · f2 to view
"""
TITLELESS = """›

  GPT-6.1-Sol medium · ~/Work/project
  ← for agents · ? for shortcuts
"""
TRUST = """Folder access
/tmp/fixture
Trust this folder? Codex can read, edit, and run files here, subject to your permission settings.
> 1. Trust and continue
  2. Back to Agent Command Center
enter continue - esc back
"""
HOOKS = """5 hooks need review
5 hooks are new or changed.
t trust all
"""
LOGIN = """Error: Login failed. Run codex login to sign in again.
"""
CRASH = """thread 'main' panicked at codex/src/main.rs
fatal error: failed to start
"""


class LaunchStartupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.launch = runpy.run_path(str(LAUNCH))

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.mail = self.root / "fixture"
        (self.mail / "new").mkdir(parents=True)
        (self.mail / "cur").mkdir()

    def replay(self, screen, move_at=None, dead=False):
        captures = 0

        def tmux(args, **kwargs):
            nonlocal captures
            self.assertEqual(args[0], "tmux")
            self.assertNotEqual(args[1], "send-keys")
            out = {"list-windows": "seats", "split-window": "%42", "display-message": "@1",
                   "list-clients": "@1", "capture-pane": screen}.get(args[1], "")
            if args[-1] == "#{pane_dead}":
                out = "1" if dead else "0"
            if args[1] == "capture-pane":
                captures += 1
            if (args[1] == "split-window" and move_at == 0 or
                    args[1] == "capture-pane" and move_at == captures):
                (self.mail / "new/task.md").rename(self.mail / "cur/task.md")
            return subprocess.CompletedProcess(args, 0, out, "")

        with patch.dict("os.environ", IAC_GRID_WINDOW="seats"), patch("time.sleep"), \
                patch("subprocess.run", side_effect=tmux), contextlib.redirect_stderr(io.StringIO()) as errors:
            ok, detail = self.launch["spawn"]("tmux", "fixture", "cd /tmp/fixture && cli 'boot prompt'",
                                               mail_root=str(self.root))
        if ok:
            self.assertNotIn("WARNING:", errors.getvalue(), detail)
        return ok

    def test_ready_composers_need_no_input(self):
        for pane in (TITLED, WARNING, TITLELESS, TITLED.rstrip() + "      ⚠ 2 warnings · f2 to view",
                     WARNING.replace("← for agents", "? for shortcuts"),
                     "• Working (2s • esc to interrupt)\n" + WARNING):
            with self.subTest(pane=pane):
                self.assertTrue(self.replay(pane))

    def test_failures_override_footer_and_mail(self):
        for pane in (TRUST, HOOKS, LOGIN, CRASH, "Trust this folder?\n/tmp/fixture\nTrust and continue"):
            for suffix in ("", WARNING):
                with self.subTest(pane=pane, suffix=suffix):
                    (self.mail / "new/task.md").touch()
                    self.assertFalse(self.replay(pane + "\n" + suffix, move_at=1))
                    (self.mail / "cur/task.md").unlink()

    def test_only_fresh_move_confirms_an_unrecognized_layout(self):
        unknown = "New Codex layout"
        (self.mail / "cur/old.md").touch()
        (self.mail / "new/task.md").touch()
        self.assertFalse(self.replay(unknown))
        self.assertTrue(self.replay(unknown, move_at=3))
        self.assertFalse(self.replay(unknown))
        (self.mail / "cur/task.md").unlink()
        (self.mail / "new/task.md").touch()
        self.assertTrue(self.replay(unknown, move_at=0))

    def test_mail_can_verify_a_blank_live_pane_but_never_a_dead_pane(self):
        (self.mail / "new/task.md").touch()
        self.assertTrue(self.replay("", move_at=2))
        (self.mail / "cur/task.md").unlink()
        (self.mail / "new/task.md").touch()
        self.assertFalse(self.replay("New Codex layout", move_at=1, dead=True))
        self.assertFalse(self.replay(TITLED, dead=True))

    def test_partial_screens_and_unrelated_text_are_not_ready(self):
        for pane in (WARNING.split("\n", 2)[-1], WARNING.replace("f2 to view", "f2 to vie"),
                     TITLED.replace("Ask Codex to do anything", "unsent text")):
            self.assertFalse(self.replay(pane))
