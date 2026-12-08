"""Verify Laya launch evidence, advisory boundaries and eventual outcome joins.

The real launcher/log writer is exercised with isolated spools and fake inference;
no seat is launched, provider contacted or live roster edited.
"""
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


    def test_phase3_advisory_cannot_override_even_in_active_mode(self):
        seat = {"model": "gpt-6-luna", "runtime": "codex-cli", "role": "child"}
        suggestion = {"advisory_only": True, "qualified": True, "tier": "strong"}
        with mock.patch.dict(launch._mg._POLICY, {"laya_mode": "active"}, clear=True):
            self.assertEqual(launch._laya_active_choice(seat, suggestion),
                             ("gpt-6-luna", "phase3-advisory-roster-choice"))

    def test_phase3_logs_picks_and_joins_real_close_outcome(self):
        import tempfile
        import fleet_events
        payload = {"tier": "routine", "source": "laya", "advisory_only": True,
                   "brief_hash": "b" * 64, "laya_picks": {"security": False, "strong": False},
                   "gpt_pick": {"tier": "strong", "confidence": .8}}
        seat = {"id": "seat-x", "task_id": "task-x", "role": "child", "model": "gpt-6-luna"}
        with mock.patch.object(launch.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, json.dumps(payload), "")), mock.patch.dict(launch._mg._POLICY, {}, clear=True):
            suggestion = launch._laya_shadow_suggestion(seat)
        self.assertEqual(suggestion["laya_picks"], payload["laya_picks"])
        self.assertEqual(suggestion["gpt_pick"], payload["gpt_pick"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "roster.json").write_text(json.dumps({"agents": {"seat-x": seat}}))
            decision = launch._mg.Decision(candidates=[], candidates_in=[], reasons=[],
                locked_audit=False, locks_fired=[], brief_hash="b" * 64)
            with mock.patch.object(launch, "guard_report", return_value={"decision": decision, "error": None}):
                launch._log_launch_decision(seat, str(root), suggestion)
            record = json.loads((root / "model-decisions.jsonl").read_text())
            logged = record["laya_suggestion"]
            self.assertEqual(logged["chosen_model"], "gpt-6-luna")
            self.assertEqual(logged["brief_hash"], "b" * 64)
            link = logged["outcome_link"]
            self.assertEqual(link["state"], "pending")
            fleet_events.close_seat(root, "seat-x", "not_integrated", "report delivered", actor="parent")
            closed = json.loads((root / link["source"]).read_text())
            self.assertEqual(closed["seat_id"], link["seat_id"])
            self.assertEqual(closed["task_id"], link["task_id"])
            self.assertEqual(closed["event_type"], link["event_type"])
            self.assertEqual(closed["outcome"], "not_integrated")

if __name__ == "__main__":
    unittest.main()
