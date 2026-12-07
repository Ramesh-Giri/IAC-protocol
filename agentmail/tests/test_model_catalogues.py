"""Codex catalogue readers honor the home configured for each seat."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


BASE = Path(__file__).resolve().parents[1]
BIN = BASE / "bin"
LAUNCH = BIN / "agentmail-launch"


def write_cache(home: Path, *models: str) -> None:
    home.mkdir(parents=True, exist_ok=True)
    (home / "models_cache.json").write_text(json.dumps({
        "fetched_at": "fixture",
        "client_version": "fixture",
        "models": [{"slug": model} for model in models],
    }))


class CodexCatalogueTests(unittest.TestCase):
    def test_codex_models_selects_and_reports_home(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "alt-codex"
            write_cache(home, "gpt-6.2-sol")
            result = subprocess.run([sys.executable, str(BIN / "codex-models"), "--home", str(home)],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"# home {home}", result.stdout)
        self.assertIn("gpt-6.2-sol", result.stdout)

    def test_catalog_check_checks_each_distinct_roster_home(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home_a, home_b = root / "codex-a", root / "codex-b"
            write_cache(home_a, "gpt-6.2-sol")
            write_cache(home_b, "gpt-6.1-terra")
            mail = root / ".agent-mail"
            mail.mkdir()
            (mail / "roster.json").write_text(json.dumps({"agents": {
                "seat-a": {"runtime": "codex-cli", "codex_home": str(home_a), "model": "gpt-6.2-sol"},
                "seat-b": {"runtime": "codex-cli", "codex_home": str(home_b), "model": "gpt-6.1-terra"},
            }}))
            result = subprocess.run([sys.executable, str(BIN / "catalog-check"), "-d", str(mail)],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("home=" + str(home_a.resolve()), result.stdout)
        self.assertIn("home=" + str(home_b.resolve()), result.stdout)
        self.assertIn("mismatches: 0", result.stdout)

    def test_launcher_guard_uses_catalogue_for_each_seat_home(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home_a, home_b = root / "codex-a", root / "codex-b"
            write_cache(home_a, "gpt-6.2-sol")
            write_cache(home_b, "gpt-6.1-terra")
            launch = runpy.run_path(str(LAUNCH))
            launch["_CATALOGUE_CACHE"].clear()
            reports = [launch["guard_report"]({"id": "seat-a", "role": "child", "runtime": "codex-cli",
                                                "model": "gpt-6.2-sol", "codex_home": str(home_a)}),
                       launch["guard_report"]({"id": "seat-b", "role": "child", "runtime": "codex-cli",
                                                "model": "gpt-6.1-terra", "codex_home": str(home_b)})]
        self.assertTrue(all(report["error"] is None for report in reports))
        self.assertTrue(all(not report["mismatch"] for report in reports))
        self.assertEqual(len(launch["_CATALOGUE_CACHE"]), 2)


if __name__ == "__main__":
    unittest.main()
