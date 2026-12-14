"""Offline tmux-grid behavior; all tmux calls are captured by a fake runner."""
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


LAUNCH = Path(__file__).resolve().parents[1] / "bin" / "agentmail-launch"


class LaunchGridTests(unittest.TestCase):
    def test_spawn_uses_stable_pane_ids_and_tiled_layout(self):
        launch = runpy.run_path(str(LAUNCH))
        calls = []
        next_pane = iter(("%41", "%42"))

        def fake_run(args, **kwargs):
            calls.append(args)
            command = args[1]
            out, code = "", 0
            if command == "has-session":
                code = 0
            elif command == "list-windows":
                out = "grid\n"
            elif command == "split-window":
                out = next(next_pane) + "\n"
            elif command == "capture-pane":
                out = "• Working (1s • esc to interrupt)\n"
            elif command == "display-message":
                out = "@grid\n"
            elif command == "list-clients":
                out = "@grid\n"
            return subprocess.CompletedProcess(args, code, stdout=out, stderr="")

        with patch.dict("os.environ", {"IAC_GRID_SESSION": "fixture", "IAC_GRID_WINDOW": "grid"}), \
             patch.object(launch["platform"], "system", return_value="Darwin"), \
             patch.object(subprocess, "run", side_effect=fake_run):
            for pane_id, seat in (("%41", "seat-a"), ("%42", "seat-b")):
                ok, detail = launch["spawn"]("tmux", seat, f"cd /tmp/{seat} && cli 'boot prompt'")
                self.assertTrue(ok, detail)
                self.assertIn(pane_id, detail)

        self.assertEqual([c[-1] for c in calls if c[1] == "set-option" and c[-2] == "@seat"],
                         ["seat-a", "seat-b"])
        self.assertEqual(sum(c[1] == "select-layout" and c[-1] == "tiled" for c in calls), 2)
        self.assertTrue(all(c[c.index("-t") + 1] in ("%41", "%42")
                            for c in calls if c[1] == "capture-pane"))
        self.assertEqual(sum(c[1] == "list-clients" for c in calls), 2)
        self.assertFalse(any(c[1] == "new-window" for c in calls))

    def test_regrid_uses_seat_option_or_runner_command_without_killing(self):
        launch = runpy.run_path(str(LAUNCH))
        calls = []

        def fake_run(args, **kwargs):
            calls.append(args)
            command = args[1]
            out, code = "", 0
            if command == "has-session":
                code = 0
            elif command == "list-windows":
                out = "grid\n"
            elif command == "list-panes":
                out = "%1\tseat-a\tbash\n%2\t\tagentmail-run --seat seat-b -d /mail\n%3\t\tbash\n"
            elif command == "display-message":
                out = "other:seat-a\n" if args[args.index("-t") + 1] == "%1" else "other:seat-b\n"
            elif command == "show-option":
                out = "@seat seat-a\n" if args[args.index("-t") + 1] == "%1" else ""
            return subprocess.CompletedProcess(args, code, stdout=out, stderr="")

        with patch.dict("os.environ", {"IAC_GRID_SESSION": "fixture", "IAC_GRID_WINDOW": "grid"}), \
             patch.object(subprocess, "run", side_effect=fake_run):
            self.assertEqual(launch["_regrid_live_seats"](), 2)
        joined = [c[c.index("-s") + 1] for c in calls if c[1] == "join-pane"]
        self.assertEqual(joined, ["%1", "%2"])
        self.assertFalse(any(c[1] in ("kill-pane", "kill-window") for c in calls))
        self.assertTrue(any(c[1] == "select-layout" and c[-1] == "tiled" for c in calls))

    def test_opens_only_one_terminal_when_grid_has_no_client(self):
        launch = runpy.run_path(str(LAUNCH))
        calls = []
        attached = False

        def fake_run(args, **kwargs):
            nonlocal attached
            calls.append(args)
            command = args[1]
            out, code = "", 0
            if args[0] == "osascript":
                attached = True
            elif command == "has-session":
                code = 0
            elif command == "list-windows":
                out = "grid\n"
            elif command == "split-window":
                out = f"%{40 + sum(c[1] == 'split-window' for c in calls)}\n"
            elif command == "capture-pane":
                out = "• Working (1s • esc to interrupt)\n"
            elif command == "display-message":
                out = "@grid\n"
            elif command == "list-clients" and attached:
                out = "@grid\n"
            return subprocess.CompletedProcess(args, code, stdout=out, stderr="")

        with patch.dict("os.environ", {"IAC_GRID_SESSION": "fixture", "IAC_GRID_WINDOW": "grid"}), \
             patch.object(launch["platform"], "system", return_value="Darwin"), \
             patch.object(subprocess, "run", side_effect=fake_run):
            results = [launch["spawn"]("tmux", seat, f"cd /tmp/{seat} && cli 'boot prompt'")
                       for seat in ("seat-a", "seat-b")]
        self.assertTrue(all(ok for ok, _ in results), (results, calls))
        opened = [c for c in calls if c[0] == "osascript"]
        self.assertEqual(len(opened), 1, calls)
        self.assertIn("tmux attach-session", opened[0][-1])

    def test_live_pane_resolution_and_failure_mail_follow_task_dispatch(self):
        launch = runpy.run_path(str(LAUNCH))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_dir = root / "seat-x" / "cur"
            task_dir.mkdir(parents=True)
            (root / "roster.json").write_text(
                '{"roster_owner":"main-seat","agents":{"main-seat":{},"lead-seat":{}}}')
            (task_dir / "task.md").write_text(
                '---\nid: "task-message-id"\nfrom: "lead-seat"\nto: "seat-x"\n'
                'type: "task"\nsent: "2026-12-07T07:00:00Z"\ntask_id: "work-1"\n---\n')
            self.assertEqual(launch["_seat_task_dispatch"](tmp, "seat-x", "work-1"),
                             ("lead-seat", "task-message-id"))
            fake_mail = subprocess.CompletedProcess([], 0, stdout="delivered", stderr="")
            with patch.dict("os.environ", {"AGENTMAIL_SEAT": "main-seat"}), \
                 patch.object(subprocess, "run", return_value=fake_mail) as run:
                self.assertTrue(launch["_mail_startup_failure"](
                    tmp, {"id": "seat-x", "task_id": "work-1"}, "pane %9 startup unknown"))
            args = run.call_args.args[0]
            self.assertEqual(args[args.index("--to") + 1], "lead-seat")
            self.assertEqual(args[args.index("--in-reply-to") + 1], "task-message-id")

        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout="%7\t\tagentmail-run --seat seat-x -d /mail\n")):
            self.assertEqual(launch["_find_live_seat_pane"]("seat-x"),
                             ("%7", "agentmail-run --seat seat-x -d /mail"))

    def test_fleet_start_delegates_to_the_shared_grid_launcher(self):
        script = (LAUNCH.parent / "fleet-start.command").read_text()
        self.assertIn("IAC_GRID_SESSION", script)
        self.assertIn("IAC_GRID_WINDOW", script)
        self.assertIn("--terminal tmux --apply", script)
        self.assertIn("LAUNCH_ARGS+=(--refresh-usage)", script)
        self.assertNotIn("join-pane", script)
        self.assertNotIn("${PROJECT}:${SEAT}", script)


if __name__ == "__main__":
    unittest.main()
