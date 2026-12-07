"""Tool bootstrap behavior, isolated from the actual machine tool stack."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import tool_bootstrap as bootstrap


class BootstrapFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        for mocked in (patch.dict(os.environ, {bootstrap.FLAG: "1"}),
                       patch.object(Path, "home", return_value=self.home)):
            mocked.start()
            self.addCleanup(mocked.stop)


class BootstrapPlan(BootstrapFixture):
    def test_disabled_is_inert_and_requires_exact_opt_in(self):
        with patch.object(bootstrap, "inventory") as inventory:
            for value in (None, "0", "true", ""):
                if value is None:
                    os.environ.pop(bootstrap.FLAG, None)
                else:
                    os.environ[bootstrap.FLAG] = value
                self.assertFalse(bootstrap.report()["enabled"])
            inventory.assert_not_called()

    def test_missing_stack_has_install_steps_without_executing_them(self):
        with patch.object(bootstrap.shutil, "which", return_value=None), \
                patch.object(bootstrap.subprocess, "run") as run:
            rows = {row["tool"]: row for row in bootstrap.report()["tools"]}
        run.assert_not_called()
        self.assertEqual(len(rows), 20)
        self.assertTrue(all(row["status"] == "missing" for row in rows.values()))
        self.assertEqual(rows["gh-axi"]["action"], "npm install -g gh-axi")
        self.assertIn("--skill skill-creator -g -y", rows["skill:skill-creator"]["action"])
        self.assertIn("review ~/.cache/iac-installers/iac-no-mistakes-install.sh", rows["no-mistakes"]["action"])
        self.assertIn('NO_MISTAKES_LINK_DIR="$HOME/.local/bin"', rows["no-mistakes"]["action"])
        self.assertNotIn("firstmate", rows)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_present_stack_is_a_noop_plan(self):
        for name, _ in bootstrap.SKILLS:
            path = self.home / ".agents" / "skills" / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("installed skill")
        with patch.object(bootstrap.shutil, "which", return_value="/tools/tool"), \
                patch.object(bootstrap.subprocess, "run", return_value=
                             subprocess.CompletedProcess([], 0, "v22.1.0\n", "")) as run:
            report = bootstrap.report()
        self.assertTrue(all(row["status"] == "present" and not row["action"]
                            for row in report["tools"]))
        self.assertEqual(run.call_args.args[0], ["node", "--version"])
        self.assertEqual(run.call_count, 1)

    def test_old_or_unreadable_node_is_not_ready(self):
        for result, expected in ((subprocess.CompletedProcess([], 0, "v20.20.2", ""), "incompatible"),
                                 (subprocess.CompletedProcess([], 0, "invalid", ""), "unknown"),
                                 (subprocess.TimeoutExpired("node", 5), "unknown")):
            with self.subTest(expected=expected), \
                    patch.object(bootstrap.shutil, "which", return_value="/tools/tool"), \
                    patch.object(bootstrap.subprocess, "run") as run:
                if isinstance(result, Exception):
                    run.side_effect = result
                else:
                    run.return_value = result
                node = next(row for row in bootstrap.inventory() if row["tool"] == "node")
                self.assertEqual(node["status"], expected)
                self.assertIn("22", node["action"])

    def test_json_cli_and_unknown_flags(self):
        with patch.object(bootstrap, "inventory", return_value=[]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(bootstrap.main(["--json"]), 0)
        self.assertTrue(json.loads(output.getvalue())["enabled"])
        with patch.object(bootstrap, "inventory") as inventory, \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
            bootstrap.main(["--bogus"])
        self.assertEqual(error.exception.code, 2)
        inventory.assert_not_called()

    def test_executable_off_path_from_clean_checkout(self):
        cli = Path(__file__).resolve().parents[1] / "bin" / "agentmail-bootstrap"
        result = subprocess.run([sys.executable, str(cli), "--json"],
                                env={**os.environ, bootstrap.FLAG: "0"},
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["tools"], [])


class BootstrapInstall(BootstrapFixture):
    def ready_rows(self, *missing):
        names = list(bootstrap.PREREQUISITES) + list(bootstrap.PACKAGES)
        names += list(bootstrap.INSTALLERS) + [f"skill:{name}" for name, _ in bootstrap.SKILLS]
        return [{"tool": name, "status": "missing" if name in missing else "present",
                 "action": ""} for name in names]

    def test_install_off_is_inert(self):
        with patch.dict(os.environ, {bootstrap.FLAG: "0"}), \
                patch.object(bootstrap, "inventory") as inventory, \
                patch.object(bootstrap, "install_missing") as install, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(bootstrap.main(["--install", "--json"]), 0)
        self.assertFalse(json.loads(output.getvalue())["enabled"])
        inventory.assert_not_called()
        install.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])

    def test_prerequisites_and_review_are_checked_before_installing_anything(self):
        for rows, directory, expected in (
                (self.ready_rows("node", "gh-axi"), None, "prerequisites first: node"),
                (self.ready_rows("treehouse", "gh-axi"), None, "Download and review"),
                (self.ready_rows("treehouse", "gh-axi"), self.home, "Missing reviewed installer")):
            with self.subTest(expected=expected), \
                    patch.object(bootstrap.subprocess, "run") as run:
                with self.assertRaisesRegex(RuntimeError, expected):
                    bootstrap.install_missing(rows, directory)
                run.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])

    def test_installs_missing_stack_and_rechecks_availability(self):
        for name in bootstrap.INSTALLERS:
            (self.home / f"iac-{name}-install.sh").write_text("# reviewed fixture\n")
        missing = list(bootstrap.PACKAGES) + list(bootstrap.INSTALLERS)
        missing += [f"skill:{name}" for name, _ in bootstrap.SKILLS]
        local_bin = self.home / ".local" / "bin"
        with patch.dict(os.environ, {"PATH": str(local_bin)}), \
                patch.object(bootstrap, "inventory", side_effect=[self.ready_rows(*missing),
                                                                 self.ready_rows()]), \
                patch.object(bootstrap.subprocess, "run", return_value=
                             subprocess.CompletedProcess([], 0)) as run:
            data = bootstrap.report(True, self.home)
        self.assertNotIn("error", data)
        calls = run.call_args_list
        self.assertEqual(len(calls), 10)
        self.assertEqual([call.args[0] for call in calls[:5]],
                         [["npm", "install", "-g", name] for name in bootstrap.PACKAGES])
        self.assertEqual([call.args[0] for call in calls[5:7]],
                         [["sh", str(self.home.resolve() / f"iac-{name}-install.sh")]
                          for name in bootstrap.INSTALLERS])
        self.assertEqual([call.args[0] for call in calls[7:]],
                         [["npx", "-y", "skills", "add", source, "--skill", name, "-g", "-y"]
                          for name, source in bootstrap.SKILLS])
        for call in calls:
            self.assertEqual(call.kwargs["env"]["NO_MISTAKES_LINK_DIR"], str(local_bin))
            self.assertEqual(call.kwargs["stdin"], subprocess.DEVNULL)
            self.assertIs(call.kwargs["stdout"], sys.stderr)
            self.assertFalse(Path(call.kwargs["cwd"]).exists())

    def test_binary_helpers_require_local_bin_on_path(self):
        (self.home / "iac-treehouse-install.sh").write_text("# reviewed fixture\n")
        with patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}), \
                patch.object(bootstrap.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "Add ~/.local/bin to PATH"):
                bootstrap.install_missing(self.ready_rows("treehouse"), self.home)
        run.assert_not_called()

    def test_failure_stops_later_installs_and_cli_returns_structured_error(self):
        rows = self.ready_rows("gh-axi", "gnhf")
        for outcome in (subprocess.CompletedProcess([], 7),
                        subprocess.TimeoutExpired("npm", 600), OSError("cannot launch")):
            with self.subTest(outcome=outcome), \
                    patch.object(bootstrap, "inventory", return_value=rows), \
                    patch.object(bootstrap.subprocess, "run") as run, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                if isinstance(outcome, Exception):
                    run.side_effect = outcome
                else:
                    run.return_value = outcome
                self.assertEqual(bootstrap.main(["--install", "--json"]), 1)
                self.assertEqual(run.call_count, 1)
            self.assertIn("Installation failed for gh-axi", json.loads(output.getvalue())["error"])

    def test_zero_exit_without_installed_tool_is_not_success(self):
        with patch.object(bootstrap, "inventory", return_value=self.ready_rows("gh-axi")), \
                patch.object(bootstrap.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            self.assertIn("still need attention", bootstrap.report(True)["error"])

    def test_review_flag_requires_install_before_probing(self):
        with patch.object(bootstrap, "inventory") as inventory, \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
            bootstrap.main(["--reviewed-installers", str(self.home)])
        self.assertEqual(error.exception.code, 2)
        inventory.assert_not_called()

    def test_real_cli_installs_once_and_keeps_json_clean(self):
        tool_bin = self.home / "tools"
        tool_bin.mkdir()
        for name in bootstrap.PREREQUISITES + bootstrap.PACKAGES + tuple(bootstrap.INSTALLERS):
            if name not in ("gh-axi", "node", "npm"):
                (tool_bin / name).symlink_to(sys.executable)
        (tool_bin / "node").write_text("#!/bin/sh\necho v22.1.0\n")
        (tool_bin / "node").chmod(0o755)
        (tool_bin / "npm").write_text(
            '#!/bin/sh\necho "$*" >> "$HOME/calls"\necho installer-output\n'
            '/bin/cp "$HOME/tools/node" "$HOME/tools/gh-axi"\n')
        (tool_bin / "npm").chmod(0o755)
        for name, _ in bootstrap.SKILLS:
            path = self.home / ".agents" / "skills" / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("fixture")
        cli = Path(__file__).resolve().parents[1] / "bin" / "agentmail-bootstrap"
        env = {**os.environ, "HOME": str(self.home), "PATH": str(tool_bin)}
        for iteration in range(2):
            result = subprocess.run([sys.executable, str(cli), "--install", "--json"],
                                    env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            data = json.loads(result.stdout)
            self.assertTrue(all(row["status"] == "present" for row in data["tools"]))
            self.assertEqual("installer-output" in result.stderr, iteration == 0)
        self.assertEqual((self.home / "calls").read_text(), "install -g gh-axi\n")


if __name__ == "__main__":
    unittest.main()
