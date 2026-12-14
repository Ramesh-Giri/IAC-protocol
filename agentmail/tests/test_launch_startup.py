"""Replay tmux captures offline through the launch and verification path."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch


LAUNCH = Path(__file__).resolve().parents[1] / "bin" / "agentmail-launch"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "launch"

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

    def unread_task(self, *, task_id="assigned", kind="task", to="fixture"):
        (self.mail / "new/task.md").write_text(
            f'---\ntype: "{kind}"\nto: "{to}"\ntask_id: "{task_id}"\n---\nFixture task.\n',
            encoding="utf-8",
        )

    def replay(self, screen, move_at=None, dead=False, runtime="claude-code", launch_actor=None):
        captures = 0
        pickup_markers = []
        actor_markers = []

        def tmux(args, **kwargs):
            nonlocal captures
            self.assertEqual(args[0], "tmux")
            self.assertNotEqual(args[1], "send-keys")
            self.assertNotIn(args[1], ("kill-pane", "kill-window", "kill-session"))
            out = {"list-windows": "seats", "split-window": "%42", "display-message": "@1",
                   "list-clients": "@1", "capture-pane": screen}.get(args[1], "")
            if args[1] == "display-message" and args[-1].startswith("#{pane_dead}"):
                out = "1|4242||" if dead else "0|4242||"
            if args[1] == "set-option" and args[-2] == "@iac-startup-pickup":
                pickup_markers.append(args[-1])
            if args[1] == "set-option" and args[-2] == "@iac-startup-actor":
                self.assertIn("-F", args)
                actor_markers.append(args[-1])
            if args[1] == "capture-pane":
                captures += 1
            if (args[1] == "split-window" and move_at == 0 or
                    args[1] == "capture-pane" and move_at == captures):
                (self.mail / "new/task.md").rename(self.mail / "cur/task.md")
            return subprocess.CompletedProcess(args, 0, out, "")

        with patch.dict("os.environ", IAC_GRID_WINDOW="seats"), patch("time.sleep"), \
                patch("subprocess.run", side_effect=tmux), contextlib.redirect_stderr(io.StringIO()) as errors:
            ok, detail = self.launch["spawn"]("tmux", "fixture", "cd /tmp/fixture && cli 'boot prompt'",
                                               mail_root=str(self.root), task_id="assigned", runtime=runtime,
                                               launch_actor=launch_actor)
        if ok:
            self.assertNotIn("WARNING:", errors.getvalue(), detail)
        self.assertEqual(pickup_markers, ["4242"] if ok and move_at is not None else [])
        self.assertEqual(actor_markers, [f"#{{pane_pid}} {launch_actor}"] if launch_actor else [])
        return ok

    def test_ready_composers_need_no_input(self):
        for pane in (TITLED, WARNING, TITLELESS, TITLED.rstrip() + "      ⚠ 2 warnings · f2 to view",
                     WARNING.replace("← for agents", "? for shortcuts"),
                     TITLED.replace("GPT-6.1-Sol medium", "GPT-6.1 Terra low"),
                     "• Working (2s • esc to interrupt)\n" + WARNING):
            with self.subTest(pane=pane):
                self.assertTrue(self.replay(pane))

    def test_claude_status_rows_and_labeled_divider(self):
        ready = (FIXTURES / "claude-ready.txt").read_text(encoding="utf-8")
        working = (FIXTURES / "claude-working.txt").read_text(encoding="utf-8")
        # In a long turn the footer can omit the interrupt hint.
        for pane, state in ((ready, "ready"), (ready.replace("❯\n", "❯\u00a0\n"), "ready"),
                            (working, "working"),
                            (working.replace(" · esc to interrupt", ""), "working")):
            with self.subTest(state=state):
                self.assertEqual(self.launch["_startup_state"](pane), state)
                self.assertTrue(self.replay(pane))
        self.assertFalse(self.replay(ready.replace("❯\n", "❯ unsent text\n")))
        self.assertFalse(self.replay(ready[ready.index("❯"):]))
        self.assertFalse(self.replay("Adding a new directory\n› Yes, add it\n" + ready))

    def test_failures_override_footer_and_mail(self):
        for pane in (TRUST, HOOKS, LOGIN, CRASH, "Trust this folder?\n/tmp/fixture\nTrust and continue"):
            for suffix in ("", WARNING):
                with self.subTest(pane=pane, suffix=suffix):
                    self.unread_task()
                    self.assertFalse(self.replay(pane + "\n" + suffix, move_at=1))
                    (self.mail / "cur/task.md").unlink()

    def test_only_fresh_move_confirms_an_unrecognized_layout(self):
        unknown = "New Codex layout"
        (self.mail / "cur/old.md").touch()
        self.unread_task()
        self.assertFalse(self.replay(unknown))
        self.assertTrue(self.replay(unknown, move_at=15))
        self.assertFalse(self.replay(unknown))
        (self.mail / "cur/task.md").unlink()
        self.unread_task()
        self.assertTrue(self.replay(unknown, move_at=0))

    def test_mail_can_verify_a_blank_live_pane_but_never_a_dead_pane(self):
        self.unread_task()
        self.assertTrue(self.replay("", move_at=2))
        (self.mail / "cur/task.md").unlink()
        self.unread_task()
        self.assertFalse(self.replay("New Codex layout", move_at=1, dead=True))
        self.assertFalse(self.replay(TITLED, dead=True))

    def test_pickup_of_other_mail_does_not_verify_startup(self):
        for fields in ({"kind": "info"}, {"task_id": "old-assignment"}, {"to": "other-seat"}):
            with self.subTest(fields=fields):
                self.unread_task(**fields)
                self.assertFalse(self.replay("Unknown layout", move_at=2))
                (self.mail / "cur/task.md").unlink()

    def test_custom_runtime_observes_mail_even_with_an_idle_composer(self):
        self.unread_task()
        self.assertTrue(self.replay("›\n? for shortcuts", move_at=14, runtime="custom",
                                    launch_actor="bridge-fixture"))

    def test_resume_skips_startup_alert_for_live_pickup_marker(self):
        (self.root / "roster.json").write_text(json.dumps({"sites": {"fixture-site": {}}, "agents": {
            "fixture": {"home": str(self.root), "role": "child", "task_id": "assigned"},
        }}))
        main = self.launch["main"]
        with patch.dict(main.__globals__, _find_live_seat_pane=lambda _: ("%42", "")), \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, "0|4242|4242|", "")) as run, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["-d", str(self.root), "--site", "fixture-site",
                                   "--apply", "--resume-startup", "fixture"]), 0)
        run.assert_called_once()
        self.assertIn("startup already verified by task pickup", output.getvalue())

    def test_bridge_defers_failure_only_when_it_launched_and_sent_the_task(self):
        bridge, overseer = "bridge-fixture", "overseer-fixture"
        seat = {"id": "fixture", "task_id": "assigned", "startup_owner": bridge,
                "home": str(self.root), "role": "child", "runtime": "custom"}
        (self.root / "roster.json").write_text(json.dumps({
            "roster_owner": overseer, "sites": {"fixture-site": {}},
            "agents": {"fixture": seat, bridge: {}, overseer: {}},
        }))
        main = self.launch["main"]
        for launcher, sender, actor_pid, defer in (
                (bridge, bridge, "4242", True), (overseer, bridge, "4242", False),
                (bridge, overseer, "4242", False), (bridge, bridge, "3333", False)):
            with self.subTest(launcher=launcher, sender=sender, actor_pid=actor_pid):
                (self.mail / "new/task.md").write_text(
                    f'---\ntype: "task"\nto: "fixture"\ntask_id: "assigned"\n'
                    f'from: "{sender}"\nid: "fixture-dispatch"\n---\n', encoding="utf-8",
                )
                failed = subprocess.CompletedProcess([], 0, "", "")
                with patch.dict("os.environ", AGENTMAIL_SEAT=launcher), \
                        patch("subprocess.run", return_value=failed) as run, \
                        contextlib.redirect_stderr(io.StringIO()):
                    sent = self.launch["_mail_startup_failure"](str(self.root), seat, "test failure",
                                                               launch_actor=launcher)
                self.assertEqual(sent, launcher != bridge or sender != bridge)
                self.assertEqual(run.call_count, int(sent))

                mail = []

                def process(args, **kwargs):
                    if args[:2] == ["tmux", "display-message"]:
                        return subprocess.CompletedProcess(args, 0, f"0|4242||{actor_pid} {launcher}", "")
                    self.assertEqual(Path(args[0]).name, "mail-send")
                    mail.append(args)
                    return failed

                with patch.dict(main.__globals__, _find_live_seat_pane=lambda _: ("%42", ""),
                                _resend_boot_if_idle=lambda *a, **kw: False), \
                        patch.dict("os.environ", AGENTMAIL_SEAT=overseer), \
                        patch("subprocess.run", side_effect=process), \
                        contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(main(["-d", str(self.root), "--site", "fixture-site",
                                           "--apply", "--resume-startup", "fixture"]), 1)
                self.assertEqual(len(mail), int(not defer))
                if mail:
                    self.assertIn("BLOCKED startup: fixture", mail[0])
                    self.assertIn("fixture-dispatch", mail[0])

    def test_usage_probe_requires_a_fresh_composer_before_each_submission(self):
        probe = runpy.run_path(str(LAUNCH.with_name("fleet-usage")))["probe"]
        ready = (FIXTURES / "claude-ready.txt").read_text(encoding="utf-8")
        usage = "Current week (all models)\n33% used"
        pending = ready.replace("❯\n", "❯ /usage\n")

        def replay(*screens):
            captures = iter(screens)
            keys = []

            def tmux(*args):
                out = ""
                if args[0] == "new-window":
                    out = "@42"
                else:
                    self.assertEqual(args[args.index("-t") + 1], "@42")
                    if args[0] == "capture-pane":
                        out = next(captures)
                    elif args[0] == "send-keys":
                        keys.append(args[-1])
                return subprocess.CompletedProcess(args, 0, stdout=out)

            with patch.dict(probe.__globals__, tmux=tmux), patch("time.sleep"):
                return probe("fixture", "claude", "/usage", 0, 0), keys

        self.assertEqual(replay(ready, pending, usage), (usage, ["claude", "Enter", "/usage", "Enter"]))
        self.assertEqual(replay(TRUST), ("", ["claude", "Enter"]))
        self.assertEqual(replay(ready, HOOKS), ("", ["claude", "Enter", "/usage"]))

    def test_partial_screens_and_unrelated_text_are_not_ready(self):
        for pane in (WARNING.split("\n", 2)[-1], WARNING.replace("f2 to view", "f2 to vie"),
                     TITLED.replace("Ask Codex to do anything", "unsent text")):
            self.assertFalse(self.replay(pane))
