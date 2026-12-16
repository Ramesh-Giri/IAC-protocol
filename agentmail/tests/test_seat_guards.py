"""Opt-in seat guards: the turn-end mail-watcher hook and the main-checkout launch refusal."""
import json
import os
import runpy
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "bin" / "mail-stop-hook"
sys.path.insert(0, str(ROOT / "lib"))
from iac import lock


class StopHookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_hook(self, payload="{}", root=None):
        return subprocess.run([sys.executable, str(HOOK), "web", "-d", root or self.tmp.name],
                              input=payload, capture_output=True, text=True, timeout=30)

    def test_blocks_only_while_the_watcher_lock_is_free(self):
        blocked = self.run_hook()
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("mail-watch", blocked.stderr)
        with lock(self.tmp.name, "watch-web"):
            self.assertEqual(self.run_hook().returncode, 0)

    def test_blocks_once_per_turn_and_fails_open(self):
        self.assertEqual(self.run_hook('{"stop_hook_active": true}').returncode, 0)
        self.assertEqual(self.run_hook("not json").returncode, 2)
        self.assertEqual(self.run_hook(root=os.path.join(self.tmp.name, "absent")).returncode, 0)


class LaunchGuardTests(unittest.TestCase):
    def setUp(self):
        self.launch = runpy.run_path(str(ROOT / "bin" / "agentmail-launch"))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.main, self.tree, self.plain = base / "repo", base / "tree", base / "plain"
        self.plain.mkdir()
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null"]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for args in (["init", "-q", str(self.main)],
                     ["-C", str(self.main), "commit", "-q", "--allow-empty", "-m", "x"],
                     ["-C", str(self.main), "worktree", "add", "-q", "--detach", str(self.tree)]):
            subprocess.run(git + args, check=True, env=env)
        (self.main / "sub").mkdir()

    def refusal(self, home, flag="1", **extra):
        seat = {"id": "web", "role": "child", "task_id": "t-1", "home": str(home), **extra}
        with patch.dict(os.environ, {"IAC_WORKTREE_ISOLATION_ENABLED": flag}):
            return self.launch["_isolation_refusal"](seat)

    def test_refuses_a_task_seat_in_the_main_checkout(self):
        self.assertIn("main checkout", self.refusal(self.main))
        self.assertIn("main checkout", self.refusal(self.main / "sub"))

    def test_allows_off_worktree_non_repo_and_exempt_seats(self):
        self.assertIsNone(self.refusal(self.main, flag=""))
        self.assertIsNone(self.refusal(self.tree))
        self.assertIsNone(self.refusal(self.plain))
        self.assertIsNone(self.refusal(self.main, task_id=None))
        self.assertIsNone(self.refusal(self.main, role="parent"))
        self.assertIsNone(self.refusal(self.main, main_checkout=True))

    def command(self, flag, **extra):
        seat = {"id": "web", "role": "child", "home": str(self.plain), **extra}
        with patch.dict(os.environ, {"IAC_STOP_HOOK_ENABLED": flag}):
            return shlex.split(self.launch["build_command"](seat, self.tmp.name))

    def test_hook_is_wired_only_for_claude_children_when_enabled(self):
        self.assertNotIn("--settings", self.command(""))
        self.assertNotIn("--settings", self.command("1", role="parent"))
        self.assertNotIn("--settings", self.command("1", runtime="codex-cli"))
        parts = self.command("1")
        hook = json.loads(parts[parts.index("--settings") + 1])["hooks"]["Stop"][0]["hooks"][0]["command"]
        self.assertEqual(shlex.split(hook)[1:], [str(HOOK), "web", "-d", self.tmp.name])
        self.assertLess(parts.index("--settings"), len(parts) - 2)

    def test_workers_run_at_utility_qos_and_the_parent_does_not(self):
        with patch.dict(self.launch["build_command"].__globals__, {"TASKPOLICY": sys.executable}):
            self.assertEqual(self.command("")[3:6], [sys.executable, "-c", "utility"])
            self.assertNotIn("utility", self.command("", role="parent"))
        with patch.dict(self.launch["build_command"].__globals__, {"TASKPOLICY": "/nonexistent/taskpolicy"}):
            self.assertNotIn("utility", self.command(""))


if __name__ == "__main__":
    unittest.main()
