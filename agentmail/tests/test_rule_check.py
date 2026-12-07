"""Offline behavior tests for the read-only live fleet auditor."""
import datetime as dt
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
from importlib.machinery import SourceFileLoader
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "bin" / "rule-check"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "rule_check"
SPEC = importlib.util.spec_from_loader("rule_check", SourceFileLoader("rule_check", str(SCRIPT)))
rule_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rule_check)


class RuleCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rule-check-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.mail = self.root / ".agent-mail"
        self.mail.mkdir()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.write_fixtures()
        self.agent = self.mail / "worker"
        for box in ("new", "cur"):
            (self.agent / box).mkdir(parents=True)
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "codex-cli",
                                       "task_id": "task-x", "branch": "feature/x", "lead": "lead"}})
        (self.repo / "local").mkdir()
        (self.root / "local").mkdir()
        self.helper_log = self.root / "helpers.json"
        (self.root / "local" / "fleet.json").write_text(json.dumps({"helper_log": str(self.helper_log)}))
        (self.repo / "local" / "fleet.json").write_text(json.dumps({"helper_log": str(self.root / "wrong-helpers.json")}))
        self.helper_log.write_text(json.dumps([{"seat": "worker", "lead": "lead", "state": "Running"}]))
        self.now = dt.datetime.now(dt.timezone.utc)
        stamp = self.now.astimezone().isoformat()
        self.codex = self.root / "models.json"
        self.codex.write_text(json.dumps({"fetched_at": stamp, "models": [{"slug": "model-a"}]}))
        self.env = {"RULE_CHECK_REPO": str(self.repo),
                    "RULE_CHECK_PS_FILE": str(self.fixture_dir / "ps-live.txt"),
                    "RULE_CHECK_TMUX_FIXTURE_DIR": str(self.fixture_dir),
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

    def write_roster(self, agents):
        owner = self.mail / "lead"
        (owner / "cur").mkdir(parents=True, exist_ok=True)
        (owner / "new").mkdir(exist_ok=True)
        (self.mail / "roster.json").write_text(json.dumps({"roster_owner": "lead", "agents": agents}))

    def set_fixture(self, name, text):
        (self.fixture_dir / name).write_text(text)

    def run_check(self, *args, lead="lead"):
        command = ["-d", str(self.mail)]
        if lead:
            command.extend(("--lead", lead))
        command.extend(args)
        stdout, stderr = io.StringIO(), io.StringIO()
        original_run = rule_check.run
        def fake_run(*argv, **kwargs):
            # Merged-document fixtures do not need to shell out to a real Git repo.
            if argv and argv[0] == "git":
                return ""
            return original_run(*argv, **kwargs)
        with patch.dict(os.environ, self.env, clear=True), patch.object(rule_check, "run", side_effect=fake_run), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            code = rule_check.main(command)
        return SimpleNamespace(returncode=code, stdout=stdout.getvalue(), stderr=stderr.getvalue())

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

    def test_helper_log_markdown_seat_suffix_and_lead_watcher(self):
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "codex-cli"},
                           "main-seat": {"role": "child", "model": "model-b", "runtime": "claude-code"}})
        self.helper_log.write_text((FIXTURES / "helpers-markdown.md").read_text())
        self.set_fixture("ps-live.txt", "101 agentmail-run --seat worker\n102 mail-watch main-seat\n")
        result = self.run_check(lead=None)
        self.assertNotIn("live helper has no Running row", result.stdout)
        self.assertNotIn("ORPHAN-WATCH main-seat", result.stdout)
        rows = rule_check.helper_rows(self.helper_log)
        self.assertEqual(rows[0]["seat"], "worker")

    def test_roster_parent_of_child_watcher_is_not_orphan(self):
        self.write_roster({"worker": {"role": "child"},
                           "main-seat": {"role": "child", "children": ["worker"]}})
        self.helper_log.write_text("[]")
        self.set_fixture("ps-live.txt", "37093 mail-watch main-seat\n")
        self.set_fixture("tmux-panes.txt", "")
        result = self.run_check(lead=None)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_closed_child_watcher_remains_an_orphan_finding(self):
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "codex-cli",
                                       "status": "closed", "outcome": "not_integrated"}})
        self.helper_log.write_text("[]")
        self.set_fixture("ps-live.txt", "37093 mail-watch worker\n")
        self.set_fixture("tmux-panes.txt", "")
        result = self.run_check(lead=None)
        self.assertIn("VIOLATION r30 worker: ORPHAN-WATCH", result.stdout)
        self.assertIn("seat-close exists but watcher is still alive", result.stdout)

    def test_empty_claude_catalogue_is_still_a_violation(self):
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "claude-code", "lead": "lead"}})
        cache = self.root / "claude-catalog.json"
        cache.write_text(json.dumps({"fetchedAt": self.now.isoformat(),
                                     "catalog": {"config": {"models": []}}}))
        self.env["CLAUDE_MODEL_CATALOG_GLOB"] = str(cache)
        result = self.run_check()
        self.assertIn("VIOLATION r19/46 claude-code: today's local model catalogue returned 0 model ids", result.stdout)

    def test_parse_time_accepts_epoch_seconds_and_milliseconds(self):
        expected = dt.datetime(2026, 12, 7, 7, 34, 25, 293000, tzinfo=dt.timezone.utc)
        self.assertEqual(rule_check.parse_time(1796628865.293), expected)
        self.assertEqual(rule_check.parse_time(1796628865293), expected)
        self.assertEqual(rule_check.parse_time("1796628865293"), expected)

    def test_claude_catalogue_uses_fresh_stale_at_across_calendar_day(self):
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "claude-code", "lead": "lead"}})
        cache_data = json.loads((FIXTURES / "claude-model-catalog.json").read_text())
        # fetchedAt predates this simulated local day. A future staleAt remains
        # authoritative, matching Claude's own cache freshness contract.
        self.env["RULE_CHECK_NOW"] = "2026-12-08T00:30:00+00:00"
        cache_data["staleAt"] = int(dt.datetime(2026, 12, 8, 1, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
        cache = self.root / "claude-catalog.json"
        cache.write_text(json.dumps(cache_data))
        self.env["CLAUDE_MODEL_CATALOG_GLOB"] = str(cache)
        result = self.run_check()
        self.assertNotIn("local claude-code catalogue is missing or not from today", result.stdout)
        self.assertNotIn("today's local model catalogue returned 0 model ids", result.stdout)

    def test_claude_catalogue_stale_at_expiry_is_a_violation(self):
        self.write_roster({"worker": {"role": "child", "model": "model-a", "runtime": "claude-code", "lead": "lead"}})
        cache_data = json.loads((FIXTURES / "claude-model-catalog.json").read_text())
        cache_data["staleAt"] = int(self.now.timestamp() * 1000) - 1
        cache = self.root / "claude-catalog.json"
        cache.write_text(json.dumps(cache_data))
        self.env["CLAUDE_MODEL_CATALOG_GLOB"] = str(cache)
        result = self.run_check()
        self.assertIn("VIOLATION r19/46 worker: local claude-code catalogue is missing or not from today", result.stdout)

    def test_site_mail_root_overlay_wins_over_worktree_overlay(self):
        path = rule_check.find_helper_log(self.mail, self.repo)
        self.assertEqual(path, self.helper_log)
        rows = rule_check.helper_rows(path)
        self.assertEqual(rows[0]["seat"], "worker")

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
