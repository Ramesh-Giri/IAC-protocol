"""Offline behavior tests for the read-only live fleet auditor."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "bin" / "rule-check"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "rule_check"


class RuleCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rule-check-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.mail = self.root / ".agent-mail"
        self.mail.mkdir()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.fakebin = self.root / "bin"
        self.fakebin.mkdir()
        self.write_fixtures()
        self.make_tool("tmux", """#!/bin/sh
case "$1" in
  list-windows) cat "$FIXTURE_DIR/tmux-windows.txt" ;;
  list-clients) cat "$FIXTURE_DIR/tmux-clients.txt" ;;
  display-message) printf '@1\\n' ;;
  list-panes) cat "$FIXTURE_DIR/tmux-panes.txt" ;;
  capture-pane) cat "$FIXTURE_DIR/tmux-screen.txt" ;;
  *) exit 1 ;;
esac
""")
        self.agent = self.mail / "worker"
        for box in ("new", "cur"):
            (self.agent / box).mkdir(parents=True)
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "codex-cli",
                                       "task_id": "task-x", "branch": "feature/x", "lead": "lead"}})
        (self.repo / "local").mkdir()
        self.helper_log = self.root / "helpers.json"
        (self.repo / "local" / "fleet.json").write_text(json.dumps({"helper_log": str(self.helper_log)}))
        self.helper_log.write_text(json.dumps([{"seat": "worker", "lead": "lead", "state": "Running"}]))
        self.now = dt.datetime.now(dt.timezone.utc)
        stamp = self.now.astimezone().isoformat()
        self.codex = self.root / "models.json"
        self.codex.write_text(json.dumps({"fetched_at": stamp, "models": [{"slug": "model-a"}]}))
        self.env = {"PATH": str(self.fakebin) + os.pathsep + os.environ.get("PATH", ""),
                    "FIXTURE_DIR": str(FIXTURES), "RULE_CHECK_REPO": str(self.repo),
                    "RULE_CHECK_PS_FILE": str(self.fixture_dir / "ps-live.txt"),
                    "CODEX_MODELS_CACHE": str(self.codex),
                    "CLAUDE_MODEL_CATALOG_GLOB": str(self.root / "none"),
                    "RULE_CHECK_NOW": self.now.isoformat()}

    def write_fixtures(self):
        self.env_fixture = self.root / "fixtures"
        self.env_fixture.mkdir()
        for name in ("ps-live.txt", "tmux-windows.txt", "tmux-clients.txt", "tmux-panes.txt", "tmux-screen.txt"):
            # Keep the fixture files reviewable while turning their visible escapes
            # into the tab/newline separators emitted by ps and tmux.
            content = (FIXTURES / name).read_text().replace("\\t", "\t").replace("\\n", "\n")
            (self.env_fixture / name).write_text(content)
        self.fixture_dir = self.env_fixture

    def make_tool(self, name, body):
        path = self.fakebin / name
        path.write_text(body)
        path.chmod(0o755)

    def write_roster(self, agents):
        owner = self.mail / "lead"
        (owner / "cur").mkdir(parents=True, exist_ok=True)
        (owner / "new").mkdir(exist_ok=True)
        (self.mail / "roster.json").write_text(json.dumps({"roster_owner": "lead", "agents": agents}))

    def set_fixture(self, name, text):
        (self.fixture_dir / name).write_text(text)

    def run_check(self, *args, lead="lead"):
        command = [sys.executable, str(SCRIPT), "-d", str(self.mail)]
        if lead:
            command.extend(("--lead", lead))
        command.extend(args)
        return subprocess.run(command, env=dict(self.env, FIXTURE_DIR=str(self.fixture_dir),
                                                 RULE_CHECK_PS_FILE=str(self.fixture_dir / "ps-live.txt")),
                              capture_output=True, text=True, timeout=5)

    def test_clean_live_helper_is_fast_and_read_only(self):
        before = self.helper_log.read_bytes()
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("rule-check: clean", result.stdout)
        self.assertEqual(self.helper_log.read_bytes(), before)

    def test_grid_prompt_orphan_and_catalogue_are_violations(self):
        self.set_fixture("tmux-clients.txt", "")
        self.set_fixture("tmux-screen.txt", "Folder access\nTrust this folder?\n› Trust and continue")
        self.set_fixture("ps-live.txt", "101 agentmail-run --seat worker\n102 mail-watch gone-seat\n")
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "codex-cli",
                                      "task_id": "task-x", "branch": "feature/x", "lead": "lead"},
                           "gone-seat": {"role": "child", "lead": "lead"}})
        self.codex.write_text(json.dumps({"fetched_at": "2000-01-01T00:00:00+00:00", "models": []}))
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        for expected in ("VIOLATION r30/69 fleet-grid: HIDDEN", "VIOLATION r68 worker: startup prompt reached the human",
                         "VIOLATION r30 gone-seat: ORPHAN-WATCH", "VIOLATION r19/46 codex-cli:"):
            self.assertIn(expected, result.stdout)

    def test_current_codex_and_claude_trust_screens_are_recognized(self):
        for fixture in ("screen-codex-trust.txt", "screen-claude-trust.txt"):
            with self.subTest(fixture=fixture):
                self.set_fixture("tmux-screen.txt", (FIXTURES / fixture).read_text().replace("+", "", 1).replace("+", "", 1).replace("+", "", 1))
                result = self.run_check()
                self.assertIn("VIOLATION r68 worker: startup prompt reached the human", result.stdout)

    def test_diff_text_is_not_a_prompt_and_holder_and_lead_watcher_are_allowed(self):
        self.set_fixture("tmux-screen.txt", (FIXTURES / "screen-diff-false-positive.txt").read_text())
        self.set_fixture("tmux-panes.txt", "%1\tfleet\tseats\tworker\t✳ worker\n%2\tfleet\tseats\tfleet-holder\tfleet-holder\n%3\tfleet\tseats\t\tzsh\n")
        self.set_fixture("ps-live.txt", "101 agentmail-run --seat worker\n102 mail-watch lead\n")
        result = self.run_check()
        self.assertNotIn("startup prompt reached the human", result.stdout)
        self.assertIn("STRAY-PANE seat='zsh'", result.stdout)
        self.assertNotIn("STRAY-PANE seat='fleet-holder'", result.stdout)
        self.assertNotIn("ORPHAN-WATCH lead", result.stdout)

    def test_main_seat_watcher_without_runner_is_allowed(self):
        self.write_roster({"main-seat": {"role": "main", "model": "model-a", "runtime": "codex-cli"}})
        self.helper_log.write_text("[]")
        self.set_fixture("ps-live.txt", "37093 mail-watch main-seat\n")
        self.set_fixture("tmux-panes.txt", "")
        result = self.run_check(lead=None)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("ORPHAN-WATCH main-seat", result.stdout)

    def test_helper_log_and_stale_running_row(self):
        self.set_fixture("ps-live.txt", "")
        result = self.run_check("--json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertTrue(any(v["what"].startswith("helper log says Running") for v in data["violations"]))

    def test_done_mail_grace_and_closed_live_process(self):
        sent = (self.now - dt.timedelta(minutes=35)).isoformat()
        done = self.mail / "lead" / "cur" / "done.md"
        done.write_text(f'---\nfrom: "worker"\nto: "lead"\ntype: "done"\nsent: "{sent}"\n---\nDone\n')
        result = self.run_check()
        self.assertIn("DONE mail remains live", result.stdout)
        agents = {"worker": {"role": "child", "model": "model-a", "runtime": "codex-cli",
                             "status": "closed", "outcome": "merged", "task_id": "task-x",
                             "branch": "feature/x", "commits": ["not-a-git-commit"], "lead": "lead"}}
        self.write_roster(agents)
        closed_result = self.run_check()
        self.assertIn("seat-close exists but runner, pane, watcher is still alive", closed_result.stdout)

    def test_public_output_has_no_absolute_private_paths(self):
        self.set_fixture("tmux-panes.txt", "%2\tfleet\telsewhere\tworker\tworker\n")
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("seat pane %2 is outside fleet:seats", result.stdout)
        self.assertNotIn(str(self.root), result.stdout)


if __name__ == "__main__":
    unittest.main()
