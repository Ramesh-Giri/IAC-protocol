"""Verify Laya launch evidence is bounded and cannot become a launch override."""
import importlib.util
import json
import subprocess
import sys
import unittest
import os
from types import SimpleNamespace
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "bin/agentmail-launch"
spec = importlib.util.spec_from_file_location(
    "agentmail_launch_laya_test", SCRIPT,
    loader=SourceFileLoader("agentmail_launch_laya_test", str(SCRIPT)),
)
launch = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = launch
spec.loader.exec_module(launch)


class LayaShadowLaunchTests(unittest.TestCase):
    def setUp(self):
        key = os.path.realpath(os.path.expanduser("~/.codex"))
        patcher = mock.patch.object(launch, "_CATALOGUE_CACHE", {key: {
            "codex-cli": {"gpt-6.1-sol", "gpt-6-luna"}, "claude-code": set()}})
        patcher.start()
        self.addCleanup(patcher.stop)
    def test_suggestion_is_parsed_as_log_evidence(self):
        payload = {
            "tier": "routine",
            "probabilities": {"routine": 0.8, "security-critical": 0.01},
            "suggested_model_per_provider": {"codex": {"model": "gpt-6-luna"}},
            "source": "laya",
        }
        with mock.patch.object(launch.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, json.dumps(payload), "")) as run:
            value = launch._laya_shadow_suggestion({"id": "seat-x", "role": "child", "description": "Fix a bug"})
        self.assertEqual(value["status"], "suggested")
        self.assertEqual(value["tier"], "routine")
        self.assertEqual(value["suggested_model_per_provider"]["codex"]["model"], "gpt-6-luna")
        self.assertEqual(run.call_args.kwargs["timeout"], 3.0)
        self.assertEqual(run.call_args.kwargs["input"], "Fix a bug")

    def test_pinned_roles_bypass_laya(self):
        with mock.patch.object(launch.subprocess, "run") as run:
            value = launch._laya_shadow_suggestion({"id": "overseer", "role": "parent"})
        run.assert_not_called()
        self.assertEqual(value["status"], "skipped")

    def test_timeout_degrades_to_unavailable(self):
        with mock.patch.object(launch.subprocess, "run", side_effect=subprocess.TimeoutExpired("laya-route", 3)):
            value = launch._laya_shadow_suggestion({"id": "seat-x", "role": "child", "description": "Fix a bug"})
        self.assertEqual(value["status"], "unavailable")
        self.assertIn("timed out", value["error"])

    def test_active_selection_requires_explicit_mode_and_guard_approval(self):
        seat = {"id": "seat-x", "role": "child", "runtime": "codex-cli", "model": "gpt-6-luna"}
        suggestion = {"status": "suggested", "source": "laya", "tier": "strong", "qualified": True,
                      "suggested_model_per_provider": {"codex": {"model": "gpt-6.1-sol"}}}
        candidate = launch._mg.Candidate(runtime="codex-cli", model="gpt-6.1-sol")
        with mock.patch.dict(launch._mg._POLICY, {"laya_mode": "shadow"}, clear=True):
            self.assertEqual(launch._laya_active_choice(seat, suggestion), ("gpt-6-luna", "shadow-mode-roster-choice"))
        with mock.patch.dict(launch._mg._POLICY, {"laya_mode": "active"}, clear=True), \
                mock.patch.object(launch, "guard_report", return_value={"decision": SimpleNamespace(candidates=[candidate]), "error": None}):
            self.assertEqual(launch._laya_active_choice(seat, suggestion), ("gpt-6.1-sol", "laya-active:tier-and-cost-selection"))

    def test_active_selection_falls_back_when_guard_rejects(self):
        seat = {"id": "seat-x", "role": "child", "runtime": "codex-cli", "model": "gpt-6-luna"}
        suggestion = {"status": "suggested", "source": "laya", "tier": "security-critical", "qualified": True,
                      "suggested_model_per_provider": {"codex": {"model": "gpt-6.1-sol"}}}
        with mock.patch.dict(launch._mg._POLICY, {"laya_mode": "active"}, clear=True), \
                mock.patch.object(launch, "guard_report", return_value={"decision": SimpleNamespace(candidates=[]), "error": None}):
            self.assertEqual(launch._laya_active_choice(seat, suggestion), ("gpt-6-luna", "model-guard-rejected-suggestion"))

    def test_active_selection_refuses_unqualified_or_unverified_route(self):
        seat = {"role": "child", "runtime": "codex-cli", "model": "gpt-6-luna"}
        suggestion = {"status": "suggested", "source": "laya", "tier": "strong",
                      "suggested_model_per_provider": {"codex": {"model": "gpt-6.1-sol"}}}
        with mock.patch.dict(launch._mg._POLICY, {"laya_mode": "active"}, clear=True):
            self.assertEqual(launch._laya_active_choice(seat, suggestion)[1], "routing-qualification-missing")
            suggestion["qualified"] = True
            with mock.patch.object(launch, "_CATALOGUE_CACHE", {}), \
                    mock.patch.object(launch, "_load_catalogues", return_value={"codex-cli": None}):
                self.assertEqual(launch._laya_active_choice(seat, suggestion)[1], "catalogue-unavailable-or-model-unverified")


if __name__ == "__main__":
    unittest.main()
