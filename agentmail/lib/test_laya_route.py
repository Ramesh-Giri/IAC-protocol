"""Offline checks for the shadow tier suggestion helpers."""
import sys
import unittest
import json
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import laya_route as route  # noqa: E402


class LayaRouteHelpers(unittest.TestCase):
    def test_static_tiers_cover_five_classes(self):
        fixtures = {
            "mechanical": "Rename a function and update its call sites",
            "routine": "Fix an off-by-one bug and make the test pass",
            "host-tools": "Run Flutter UI in an emulator",
            "strong": "Design and analyze the architecture",
            "security-critical": "Review the SSRF vulnerability and fix auth",
        }
        for tier, text in fixtures.items():
            with self.subTest(tier=tier):
                self.assertEqual(route.static_tier(text), tier)

    def test_brief_sanitizer_removes_credentials_identity_and_paths(self):
        fake_path = str(Path("/").joinpath("Users", "fixture", "project"))
        text = "Bearer abcdef123456 token sk-abcdefghijklmnopqrstuvwxyz me@example.com " + fake_path + " " + "a" * 40
        cleaned = route.sanitize_brief(text)
        self.assertNotIn("abcdef123456", cleaned)
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz", cleaned)
        self.assertNotIn("me@example.com", cleaned)
        self.assertNotIn(fake_path, cleaned)
        self.assertNotIn("a" * 40, cleaned)

    def test_shared_sanitizer_keeps_tail_under_runtime_limit(self):
        text = "objective " + ("x " * 2600) + "acceptance FINAL-CHECK"
        cleaned = route.sanitize_brief(text)
        self.assertLessEqual(len(cleaned), 4000)
        self.assertIn("FINAL-CHECK", cleaned)
        self.assertNotIn("Sample Person", route.sanitize_brief("Requested by Sample Person to review this"))

    def test_security_intent_floor_overrides_model_prediction(self):
        raw = {tier: (0.96 if tier == "routine" else 0.01) for tier in route.TIERS}
        with mock.patch.object(route, "_predict_local", return_value=raw), \
                mock.patch.object(route, "_load_json", side_effect=[{"confidence_threshold": 0.5}, {"tiers": {}}]):
            value = route.route_task("Change the wallet signing service to protect private key custody")
        self.assertEqual(value["tier_before_overrides"], "routine")
        self.assertEqual(value["tier"], "security-critical")
        self.assertIn("security-intent-floor", value["override_reason"])
        self.assertEqual(len(value["brief_hash"]), 64)

    def test_scrubbing_cannot_erase_security_floor_evidence(self):
        raw = {tier: (0.96 if tier == "routine" else 0.01) for tier in route.TIERS}
        # The capitalized phrase is intentionally removed by name scrubbing.
        brief = "Read tokens from Wallet Keys and verify."
        self.assertNotIn("Wallet Keys", route.sanitize_brief(brief))
        with mock.patch.object(route, "_predict_local", return_value=raw), \
                mock.patch.object(route, "_load_json", side_effect=[{"confidence_threshold": 0.5}, {"tiers": {}}]):
            value = route.route_task(brief)
        self.assertEqual(value["tier"], "security-critical")
        self.assertIn("key-custody-or-signing", value["security_floor_evidence"])

    def test_scrubber_preserves_ordinary_words_and_paragraphs(self):
        for text in ("Read tokens from wallet keys and verify.",
                     "Keep records by owner account and check errors.",
                     "Read from private keys after validation."):
            self.assertEqual(route.sanitize_brief(text), text)
        self.assertEqual(route.sanitize_brief("Keep line one.\n\nLine two."), "Keep line one.\n\nLine two.")

    def test_low_confidence_promotes_one_step(self):
        raw = {tier: 0.15 for tier in route.TIERS}
        raw["mechanical"] = 0.4
        with mock.patch.object(route, "_predict_local", return_value=raw), \
                mock.patch.object(route, "_load_json", side_effect=[{"confidence_threshold": 0.8}, {"tiers": {}}]):
            value = route.route_task("A bounded edit")
        self.assertEqual(value["tier_before_overrides"], "mechanical")
        self.assertEqual(value["tier"], "routine")

    def test_external_remote_endpoint_is_rejected_before_network(self):
        with self.assertRaisesRegex(RuntimeError, "loopback"):
            route._predict_remote("brief", "https://example.com/infer")

    def test_nonfinite_model_output_is_an_unqualified_fallback(self):
        raw = {tier: float("inf") for tier in route.TIERS}
        with mock.patch.object(route, "_predict_local", return_value=raw), \
                mock.patch.object(route, "_load_json", side_effect=[{}, {"tiers": {}}]):
            value = route.route_task("Fix pagination against the supplied examples")
        self.assertEqual(value["source"], "static-fallback")
        self.assertFalse(value["qualified"])

    def test_strong_only_selector_works_when_laya_shadow_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "router-config.json").write_text(json.dumps({"selector": "strong-only",
                "chosen_predictor": "trained_synthetic", "confidence_threshold": .4}))
            strong = {"tier": "routine", "confidence": .95, "host_tools_required": False}
            with mock.patch.object(route, "data_directory", return_value=root), \
                    mock.patch.object(route, "_load_json", side_effect=[{}, {"tiers": {}}]), \
                    mock.patch.object(route, "_predict_local", side_effect=RuntimeError("unavailable")), \
                    mock.patch("laya_cascade.cached_infer", return_value=strong), \
                    mock.patch.object(route, "_qualified", return_value=True):
                result = route.route_task("Fix pagination against the supplied examples")
            self.assertEqual(result["tier"], "routine")
            self.assertEqual(result["source"], "strong-cascade")
            self.assertIsNone(result["laya_shadow_tier"])
            self.assertIsNone(result["error"])

    def test_calibration_probabilities_stay_normalized(self):
        raw = {tier: 0.2 for tier in route.TIERS}
        calibrated = route._apply_calibration(raw, {
            "temperature": 1.5,
            "prior_weight": 0.5,
            "priors": {tier: (0.5 if tier == "routine" else 0.125) for tier in route.TIERS},
        })
        self.assertAlmostEqual(sum(calibrated.values()), 1.0)
        self.assertEqual(max(calibrated, key=calibrated.get), "routine")


if __name__ == "__main__":
    unittest.main()
