"""Optional catalog and installer tests, isolated from the user's home."""
import contextlib
import copy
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


class OptionalPlugins(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.home_patch = patch.object(Path, "home", return_value=self.home)
        self.home_patch.start()
        self.addCleanup(self.home_patch.stop)

    def test_catalog_schema_and_invalid_entries(self):
        catalog = bootstrap.load_plugins()
        self.assertEqual(set(catalog), {"hallmark", "unslop", "hairline", "21st"})
        for mutate in (lambda x: x.update(commit="abc"),
                       lambda x: x.update(skills=["../outside"]),
                       lambda x: x.update(needs_account="no")):
            entries = list(copy.deepcopy(catalog).values())
            mutate(entries[0])
            manifest = self.home / "manifest.json"
            manifest.write_text(json.dumps(entries))
            with patch.object(bootstrap, "PLUGIN_MANIFEST", manifest), self.assertRaises(ValueError):
                bootstrap.load_plugins()

    def test_plan_is_inert(self):
        with patch.object(bootstrap.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(bootstrap.main(["--plugins", "plan", "hallmark", "21st"]), 0)
        run.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertIn("--scope user 21st https://21st.dev/api/mcp", out.getvalue())

    def test_existing_in_either_namespace_skips_fetch(self):
        existing = self.home / ".claude" / "skills" / "hallmark"
        existing.mkdir(parents=True)
        (existing / "SKILL.md").write_text("existing")
        with patch.object(bootstrap.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            bootstrap.install_plugins(bootstrap.plugin_rows(["hallmark"]))
        run.assert_not_called()
        self.assertEqual((existing / "SKILL.md").read_text(), "existing")
        self.assertFalse((self.home / ".agents").exists())

    def test_mismatch_refused_before_copy(self):
        item = bootstrap.plugin_rows(["hallmark"])[0]
        def fake_run(command, **kwargs):
            output = "0" * 40 if "rev-parse" in command else ""
            return subprocess.CompletedProcess(command, 0, output, "")
        with patch.object(bootstrap.subprocess, "run", side_effect=fake_run):
            with self.assertRaisesRegex(RuntimeError, "pin mismatch"):
                bootstrap.install_plugins([item])
        self.assertFalse((self.home / ".agents").exists())

    def test_mcp_requires_yes_and_never_includes_key(self):
        entries = bootstrap.plugin_rows(["21st"])
        with patch.object(bootstrap.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as out:
            bootstrap.plugin_plan(entries)
            bootstrap.install_plugins(entries)
            run.assert_not_called()
            bootstrap.install_plugins(entries, yes=True)
        command = run.call_args.args[0]
        self.assertEqual(command, ["claude", "mcp", "add", "--transport", "http", "--scope", "user", "21st", "https://21st.dev/api/mcp"])
        self.assertNotIn("key", " ".join(command).lower())
        self.assertNotIn("key", out.getvalue().lower())

    def test_install_verified_local_fixture_preserves_license_and_credit(self):
        repo = self.home / "fixture"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "fixture@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Fixture"], check=True)
        skill = repo / "skills" / "unslop"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("upstream credit")
        (repo / "LICENSE").write_text("fixture license")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-qm", "fixture"], check=True)
        commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        item = dict(bootstrap.plugin_rows(["unslop"])[0], upstream=str(repo), commit=commit)
        with contextlib.redirect_stdout(io.StringIO()):
            bootstrap.install_plugins([item])
        dest = self.home / ".agents" / "skills" / "unslop"
        self.assertEqual((dest / "SKILL.md").read_text(), "upstream credit")
        self.assertEqual((dest / "UPSTREAM-LICENSE").read_text(), "fixture license")
        self.assertIn("heydamir", (dest / "UPSTREAM-ATTRIBUTION.txt").read_text())


if __name__ == "__main__":
    unittest.main()
