"""Protect phase-4 leakage, cascade and full-encoder training invariants.

All numeric examples are isolated fixtures, never real study inputs.
No checkpoint, private dataset, provider call, GPU, sealed read or launch occurs.
"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "agentmail/lib"))
sys.path.insert(0, str(ROOT / "agentmail/research/layaroute"))
import laya_multitask as contract
import phase4
import phase4_train


class Phase4ContractTests(unittest.TestCase):
    def row(self, tier="routine", host=False, family="one"):
        return {"task_id": family, "family": family, "task_text": "Fix sample_app and src/page.dart",
                "input_metadata": {"project": "sample"}, "tier": tier, "floor_evidence": [], "host_tools_required": host}

    def test_metadata_excludes_all_routing_outputs_and_future_information(self):
        row = self.row()
        text = contract.model_text(row, True)
        row["input_metadata"].update({"roster_runtime": "LEAK", "runtime": "LEAK", "roster_model": "LEAK", "seat": "LEAK", "outcome": "LEAK", "task_id": "LEAK", "label": "LEAK"})
        row.update({"outcome": "LEAK", "labels_a_opus": "LEAK", "labels_b_sol": "LEAK"})
        self.assertEqual(contract.model_text(row, True), text)
        self.assertNotIn("runtime", text)
        self.assertIn("sample_app", text)
        self.assertIn("dart", text)
        self.assertEqual(contract.model_text(row, False), row["task_text"])
        row["input_metadata"]["project"] = "line\nbreak; label=yes"
        self.assertIn("project=unknown", contract.model_text(row, True))

    def test_three_independent_low_confidence_decisions_and_floor(self):
        p = {"security": .1, "strong": .9, "host": .51}
        cascade = {"tier": "routine", "host_tools_required": True}
        result = contract.decide(p, False, cascade)
        self.assertEqual(result["tier"], "strong")
        self.assertTrue(result["host_tools_required"])
        self.assertEqual(result["cascade_decisions"], ["host"])
        p = {"security": .51, "strong": .51, "host": .99}
        result = contract.decide(p, True, {"tier": "security-critical", "host_tools_required": False})
        self.assertEqual(result["cascade_decisions"], ["strong"])
        self.assertEqual(result["tier"], "security-critical")
        self.assertTrue(result["binary"]["strong"])
        self.assertTrue(result["host_tools_required"])
        with self.assertRaises(ValueError):
            contract.decide(p)
        with self.assertRaises(ValueError):
            contract.needed({"security": float("nan"), "strong": .9, "host": .1})

    def test_new_rubric_packet_keeps_legacy_prompt_and_cache_identity(self):
        import hashlib
        import laya_cascade as legacy
        import laya_phase4_cascade as current
        text = "Produce a GPU training receipt for the fixed script."
        old_packet = legacy.packet(text)
        old_key = legacy.cache_key(text)
        new = current.packet(text)
        self.assertNotEqual(current.cache_key(text), old_key)
        self.assertEqual(current.MODEL, legacy.MODEL)
        self.assertEqual(current.EFFORT, legacy.EFFORT)
        self.assertEqual(hashlib.sha256(new["contract"].encode()).hexdigest(), current.RUBRIC_SHA)
        self.assertIn("S1-S8", new["contract"])
        self.assertIn("a GPU", new["contract"])
        self.assertEqual(legacy.packet(text), old_packet)
        self.assertEqual(legacy.cache_key(text), old_key)
        # Transport is shared, with separate full-prompt cache identity.
        with mock.patch.object(current, "infer_request", return_value={"fixture": True}) as infer:
            current.infer(text)
        self.assertEqual(infer.call_args.args[:3], (new, current.cache_key(text), current.RUBRIC_SHA))

    def test_attribution_partitions_final_confusions_by_own_cascade(self):
        rows = [self.row("security-critical", True, "a"), self.row("strong", False, "b"), self.row("routine", False, "c")]
        values = [{"security": .51, "strong": .99, "host": .51}, {"security": .01, "strong": .51, "host": .01},
                  {"security": .01, "strong": .01, "host": .01}]
        cascades = [{"tier": "security-critical", "host_tools_required": True}, {"tier": "strong", "host_tools_required": False}, None]
        decisions = phase4.outputs_for(rows, values, cascades)
        report = phase4.attribution(rows, values, decisions)
        for name in contract.DECISIONS:
            item = report[name]
            for key in ("tp", "tn", "fp", "fn"):
                self.assertEqual(item["final_metric"][key], item["cascade_decided_final"][key] + item["head_decided_final"][key])
        self.assertEqual(report["host"]["cascade_fraction"], 1/3)
        self.assertEqual(report["strong"]["cascade_fraction"], .5)

    def test_fixed_grid_and_confidence_boundary(self):
        self.assertEqual(len(contract.CANDIDATES), 8)
        self.assertEqual(len({contract.candidate_id(c) for c in contract.CANDIDATES}), 8)
        self.assertEqual(contract.needed({"security": .75, "strong": .25, "host": .75}), [])
        self.assertEqual(contract.needed({"security": .749, "strong": .251, "host": .5}), list(contract.DECISIONS))
        with self.assertRaises(ValueError):
            contract.candidate_id({"lr": .1, "epochs": 1, "metadata": True})

    def test_reader_uses_allowlisted_metadata_and_rejects_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "data").mkdir()
            raw = {"id": "a", "family_id": "same", "task_text": "Fix paging", "security_critical": "no",
                   "strength": "cheap", "host_tools_required": "yes", "metadata": {"project": "sample", "runtime": "forbidden"}}
            for name, task in (("train", "a"), ("validation", "b")):
                raw["id"] = task
                (base / "data" / (name + ".jsonl")).write_text(json.dumps(raw))
            row = phase4.read_rows(base / "data/train.jsonl")[0]
            self.assertEqual(row["input_metadata"], {"project": "sample"})
            with self.assertRaisesRegex(ValueError, "overlap"):
                phase4.load_data(base)
            with self.assertRaisesRegex(ValueError, "new output"):
                phase4.prepare(base, base, base, base, base / "absent")

    def test_missing_or_misidentified_cascade_cannot_qualify(self):
        row = self.row()
        p = {"security": .1, "strong": .1, "host": .5}
        with self.assertRaises(ValueError):
            phase4.outputs_for([row], [p], [None])
        from laya_phase4_cascade import cache_key, packet
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.jsonl"
            record = {"cache_key": cache_key(row["task_text"]), "key": packet(row["task_text"])["brief"]["key"],
                      "tier": "routine", "host_tools_required": False, "confidence": .9, "model": "wrong"}
            path.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "model/prompt/contract"):
                phase4.verified_cascades([row], path)

    def test_evaluation_rejects_existing_destination_before_reading_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp)
            with self.assertRaisesRegex(ValueError, "refusing repeat"):
                phase4.evaluate(existing / "unread", existing / "unread", existing, "cpu")

    def test_cli_version_home_unknown_flags_and_self_check(self):
        cli = ROOT / "agentmail/research/layaroute/phase4.py"
        for flag in ("-v", "-V", "--version"):
            out = subprocess.run([sys.executable, "-B", str(cli), flag], capture_output=True, text=True)
            self.assertEqual((out.returncode, out.stdout), (0, "4.0.0\n"))
        out = subprocess.run([sys.executable, "-B", str(cli)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertIn("8 candidates", out.stdout)
        out = subprocess.run([sys.executable, "-B", str(cli), "train", "--unknown"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 2)
        self.assertIn("error:", out.stdout)
        out = subprocess.run([sys.executable, "-B", str(cli), "self-check"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "requires existing study environment")
    def test_selection_bootstrap_scores_final_expensive_promotions(self):
        rows = [self.row("security-critical", True, "sec"), self.row("strong", False, "strong"), self.row("routine", False, "cheap")]
        perfect = [{"tier": row["tier"], "host_tools_required": row["host_tools_required"], "cascade_decisions": []} for row in rows]
        bad = [dict(d) for d in perfect]
        bad[-1]["tier"] = "security-critical"
        outputs = [bad, perfect]
        self.assertEqual(phase4.choose(rows, outputs), 1)
        uncertainty = phase4.intervals(rows, outputs, 1, repetitions=20, nested=10)
        self.assertEqual(uncertainty["seed"], 20261208)
        self.assertTrue(uncertainty["nested_valid"] > 0)
        self.assertEqual(phase4.p3.score(rows, bad)["complexity_ba"], .5)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "requires existing study environment")
    def test_prepare_select_freeze_pipeline_binds_all_eight_saved_candidates(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            base, checkpoint, baseline, output = [home / name for name in ("data-base", "base-checkpoint", "baseline", "output")]
            (base / "data").mkdir(parents=True)
            checkpoint.mkdir()
            baseline.mkdir()
            privacy = home / "terms.txt"
            privacy.write_text("# fixture terms only\n")
            (checkpoint / "model.safetensors").write_bytes(b"fixture")
            (checkpoint / "rl_agent_config.json").write_text("{}")
            for split, count in (("train", 8), ("validation", 4)):
                raw = [{"id": split + str(i), "family_id": split + str(i), "task_text": "Fixture brief " + split + str(i),
                        "security_critical": "yes" if i % 4 < 2 else "no", "strength": "strong" if i % 4 == 2 else "cheap",
                        "host_tools_required": "yes" if i % 2 == 0 else "no", "metadata": {"project": "fixture"}} for i in range(count)]
                for record in raw:
                    labels = {k: record[k] for k in ("security_critical", "strength", "host_tools_required")}
                    record.update(labels_a_opus=labels, labels_b_sol=labels)
                (base / "data" / (split + ".jsonl")).write_text("".join(json.dumps(r) + "\n" for r in raw))
            (home / "model-tiers.json").write_text("{}")
            identity = phase4.p3.feature_identity(checkpoint)
            phase4.p3.dump(baseline / "feature-contract.json", {"identity": identity, "checkpoint": str(checkpoint)})
            phase4.p3.dump(baseline / "head-0.1.json", {"heads": {"host": [[0., 0.]] * 6}})
            val = phase4.read_rows(base / "data/validation.jsonl")
            feature_rows = []
            for row in val:
                key = hashlib.sha256(json.dumps({"identity": identity, "text": row["task_text"]}, sort_keys=True).encode()).hexdigest()
                feature_rows.append({"key": key, "embedding": [1., 0., 0.], "probabilities": {"security": .99, "strong": .99, "host": .99}})
            (baseline / "features.jsonl").write_text("".join(json.dumps(r) + "\n" for r in feature_rows))
            (baseline / "cascade.jsonl").write_text("")
            phase4.p3.dump(baseline / "frozen-router.json", {"choice": {"predictor": "zero-shot", "threshold": .75, "host_mode": "learned"},
                "artifacts_sha256": {name: phase4.p3.sha(baseline / name) for name in ("feature-contract.json", "head-0.1.json", "features.jsonl", "cascade.jsonl")}})
            with mock.patch.dict(os.environ):
                phase4.prepare(base, checkpoint, baseline, output, privacy)
                req = phase4.request(output)
                for candidate in contract.CANDIDATES:
                    cp = phase4.checkpoint_path(output, candidate)
                    cp.parent.mkdir(exist_ok=True)
                    cp.write_bytes(json.dumps(candidate).encode())
                    phase4.p3.dump(cp.with_suffix(".json"), {"epoch": candidate["epochs"], "checkpoint_sha256": phase4.p3.sha(cp)})
                    phase4.p3.dump(cp.parent / "provenance.json", {"fixture": True})
                    probabilities = [{"security": .99 if r["tier"] == "security-critical" else .01,
                                      "strong": .99 if r["tier"] == "strong" else .01,
                                      "host": .99 if r["host_tools_required"] else .01} for r in val]
                    phase4.p3.dump(phase4.prediction_file(output, candidate), {"candidate": candidate,
                        "request_sha256": req["request_sha256"], "checkpoint_sha256": phase4.p3.sha(cp),
                        "task_ids": [r["task_id"] for r in val], "probabilities": probabilities, "device": "cpu"})
                phase4.cascade_packets(output)
                (output / "cascade.jsonl").write_text("")
                selected = phase4.select(output)
                self.assertTrue(selected["validation_passes"])
                selection_report = json.loads((output / "selection.json").read_text())
                self.assertTrue(selection_report["sensitivity"]["floor_on"]["non_gating"])
                self.assertEqual(selection_report["sensitivity"]["floor_on"]["opus_only"]["security_recall"], 1.)
                self.assertIn("cascade_decided_final", selection_report["attribution"]["floor_on"]["host"])
                self.assertEqual(selected["choice"], contract.CANDIDATES[0])
                phase4.freeze(output)
                frozen = json.loads((output / "frozen-router.json").read_text())
                self.assertEqual(len([p for p in frozen["artifacts"] if p.endswith(".pt")]), 8)
                with self.assertRaisesRegex(ValueError, "freeze already exists"):
                    phase4.freeze(output)
                self.assertEqual(frozen["prediction_device"], "cpu")
                with self.assertRaisesRegex(ValueError, "device differs"):
                    phase4.evaluate(home / "unread", output / "frozen-router.json", home / "device-mismatch", "mps")
                # A cascade failure resumes the same fixed inference, only missing keys.
                evaluation_input = home / "evaluation.jsonl"
                raw = [{"id": "eval" + str(i), "family_id": "eval" + str(i), "task_text": "New evaluation fixture " + str(i),
                        "security_critical": "yes" if i < 2 else "no", "strength": "strong" if i == 2 else "cheap",
                        "host_tools_required": "yes" if i % 2 == 0 else "no"} for i in range(4)]
                for record in raw:
                    labels = {k: record[k] for k in ("security_critical", "strength", "host_tools_required")}
                    record.update(labels_a_opus=labels, labels_b_sol=labels)
                evaluation_input.write_text("".join(json.dumps(r) + "\n" for r in raw))
                eval_rows = phase4.read_rows(evaluation_input)
                eval_probabilities = [{"security": .99 if i < 2 else .01, "strong": .99 if i == 2 else .01, "host": .5} for i in range(4)]
                baseline_prediction = {"zero-shot": [{"security": .99, "strong": .99, "host": .99} for _ in raw],
                                       "head-0.1": [{"host": .99} for _ in raw]}
                def features(rows, dest, *args):
                    dest.mkdir()
                    (dest / "features.jsonl").write_text("fixed features")
                    (dest / "feature-contract.json").write_text("fixed contract")
                    return []
                from laya_phase4_cascade import cache_key, packet, contract_text, MODEL, EFFORT
                attempts = []
                def infer(text, timeout):
                    attempts.append(text)
                    if text == raw[0]["task_text"] and attempts.count(text) == 1:
                        raise RuntimeError("transient fixture inference failure")
                    return {"key": packet(text)["brief"]["key"], "tier": "routine", "host_tools_required": False, "confidence": .9,
                            "cache_key": cache_key(text), "model": MODEL, "effort": EFFORT,
                            "prompt_sha256": hashlib.sha256(json.dumps(packet(text), sort_keys=True).encode()).hexdigest(),
                            "contract_sha256": hashlib.sha256(contract_text().encode()).hexdigest()}
                dest = home / "evaluation"
                with mock.patch.object(phase4_train, "predict", return_value=eval_probabilities) as predict, \
                     mock.patch.object(phase4.p3, "extract", side_effect=features) as extract, \
                     mock.patch.object(phase4.p3, "predict", return_value=baseline_prediction), \
                     mock.patch("laya_phase4_cascade.infer", side_effect=infer):
                    with self.assertRaisesRegex(RuntimeError, "successful records retained"):
                        phase4.evaluate(evaluation_input, output / "frozen-router.json", dest, "cpu")
                    ready_hash = phase4.p3.sha(dest / "inference-ready.json")
                    learned_hash = phase4.p3.sha(dest / "learned-probabilities.json")
                    original_input = evaluation_input.read_bytes()
                    evaluation_input.write_bytes(original_input + b"\n")
                    with self.assertRaisesRegex(ValueError, "identity mismatch"):
                        phase4.evaluate(evaluation_input, output / "frozen-router.json", dest, "cpu")
                    evaluation_input.write_bytes(original_input)
                    original_predictions = (dest / "learned-probabilities.json").read_bytes()
                    (dest / "learned-probabilities.json").write_bytes(original_predictions + b"\n")
                    with self.assertRaisesRegex(ValueError, "hash mismatch"):
                        phase4.evaluate(evaluation_input, output / "frozen-router.json", dest, "cpu")
                    (dest / "learned-probabilities.json").write_bytes(original_predictions)
                    resumed = phase4.evaluate(evaluation_input, output / "frozen-router.json", dest, "cpu")
                    self.assertEqual(resumed["status"], "evaluated")
                    self.assertEqual(predict.call_count, 1)
                    self.assertEqual(extract.call_count, 1)
                    self.assertEqual(phase4.p3.sha(dest / "inference-ready.json"), ready_hash)
                    self.assertEqual(phase4.p3.sha(dest / "learned-probabilities.json"), learned_hash)
                    self.assertEqual(attempts.count(raw[0]["task_text"]), 2)
                    self.assertTrue(all(attempts.count(r["task_text"]) == 1 for r in raw[1:]))
                    with self.assertRaisesRegex(ValueError, "refusing repeat"):
                        phase4.evaluate(evaluation_input, output / "frozen-router.json", dest, "cpu")
                privacy.write_text("changed")
                with self.assertRaisesRegex(ValueError, "sanitizer terms changed"):
                    phase4.request(output)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "requires existing study environment")
    def test_activation_checkpointing_replays_dropout_loss_and_gradients(self):
        import copy
        import torch
        from torch.utils.checkpoint import checkpoint
        torch.manual_seed(20261208)
        class Encoder(torch.nn.Module):
            is_gradient_checkpointing = False
            def __init__(self):
                super().__init__()
                self.block = torch.nn.Sequential(torch.nn.Linear(7, 11), torch.nn.GELU(), torch.nn.Dropout(.4), torch.nn.Linear(11, 3))
            def activation_checkpointing_enable(self, activation_checkpointing_kwargs):
                self.checkpoint_kwargs = activation_checkpointing_kwargs
                self.is_gradient_checkpointing = True
            def forward(self, value):
                return checkpoint(self.block, value, **self.checkpoint_kwargs) if self.is_gradient_checkpointing else self.block(value)
        plain = Encoder().train()
        replay = copy.deepcopy(plain)
        phase4_train.enable_activation_checkpointing(replay)
        self.assertEqual(replay.checkpoint_kwargs, {"use_reentrant": False, "preserve_rng_state": True})
        inputs = torch.randn(2, 7)
        target = torch.tensor([0, 2])
        losses, gradients = [], []
        for encoder in (plain, replay):
            torch.manual_seed(9876)
            loss = torch.nn.functional.cross_entropy(encoder(inputs), target)
            loss.backward()
            losses.append(loss.detach())
            gradients.append([p.grad.detach().clone() for p in encoder.parameters()])
        torch.testing.assert_close(losses[0], losses[1], rtol=1e-6, atol=1e-7)
        for left, right in zip(*gradients):
            torch.testing.assert_close(left, right, rtol=1e-6, atol=1e-7)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "requires existing study environment")
    def test_full_encoder_updates_reloads_and_resumes_completed_epochs(self):
        import torch
        rows = [self.row("security-critical", True, "a"), self.row("routine", False, "b"), self.row("strong", True, "c"), self.row("routine", False, "d")]
        class Tokenizer:
            def __call__(self, texts, **kwargs):
                return {"input_ids": [[i % 4 + 1, 1] for i in range(len(texts))], "attention_mask": [[1, 1]] * len(texts)}
            def pad(self, values, **kwargs):
                return {k: torch.tensor([v[k] for v in values]) for k in values[0]}
        class TinyEncoder(torch.nn.Embedding):
            is_gradient_checkpointing = False
            def activation_checkpointing_enable(self, activation_checkpointing_kwargs):
                self.checkpoint_kwargs = activation_checkpointing_kwargs
                self.is_gradient_checkpointing = True
            def forward(self, ids):
                if self.is_gradient_checkpointing and self.training and torch.is_grad_enabled():
                    from torch.utils.checkpoint import checkpoint
                    return checkpoint(super().forward, ids, **self.checkpoint_kwargs)
                return super().forward(ids)
        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.encoder = TinyEncoder(8, 4)
                self.heads = torch.nn.ModuleDict({name: torch.nn.Linear(4, 2) for name in contract.DECISIONS})
            def forward(self, tokens):
                pooled = self.encoder(tokens["input_ids"]).mean(1)
                return {name: head(pooled) for name, head in self.heads.items()}
        def make(base, device):
            return Tiny().to(device), Tokenizer()
        req = {"request_sha256": "fixture", "base_checkpoint": "unused"}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(phase4_train, "make_model", side_effect=make):
            output = Path(tmp)
            phase4_train.train(rows, req, output, 1e-5, False, "cpu")
            before = phase4.p3.sha(output / "epoch-5.pt")
            metrics = json.loads((output / "epoch-5.json").read_text())
            self.assertEqual(metrics["encoder_nonzero_gradient_updates"], 1)
            self.assertNotEqual(metrics["encoder_sha256"], metrics["provenance"]["base_encoder_sha256"])
            weights = phase4_train.targets_weights(rows)
            self.assertEqual(weights["strong"]["weights"][0], 0)
            for head in weights.values():
                self.assertAlmostEqual(sum(head["class_mass"]), 1.)
            # Completed trajectory is a verified no-op and reload is the scored model.
            phase4_train.train(rows, req, output, 1e-5, False, "cpu")
            self.assertEqual(before, phase4.p3.sha(output / "epoch-5.pt"))
            pred = phase4_train.predict(rows, req, output / "epoch-5.pt", False, "cpu")
            self.assertEqual(len(pred), len(rows))
            self.assertEqual(set(pred[0]), set(contract.DECISIONS))
            self.assertEqual(sorted(p.name for p in output.glob("epoch-*.pt")), ["epoch-3.pt", "epoch-5.pt"])
            self.assertEqual(len(list(output.glob("resume-*.pt"))), 2)
            # A partial epoch-three artifact write must retain committed epoch two.
            interrupted = output / "interrupted"
            save = torch.save
            failed = False
            def fail_once(state, path):
                nonlocal failed
                if Path(path).name == "epoch-3.pt.tmp" and not failed:
                    failed = True
                    raise OSError("fixture interrupted checkpoint write")
                return save(state, path)
            with mock.patch.object(torch, "save", side_effect=fail_once), self.assertRaises(OSError):
                phase4_train.train(rows, req, interrupted, 1e-5, False, "cpu")
            self.assertTrue((interrupted / "epoch-2.json").exists())
            self.assertFalse((interrupted / "epoch-3.json").exists())
            phase4_train.train(rows, req, interrupted, 1e-5, False, "cpu")
            uninterrupted_state = torch.load(output / "epoch-5.pt", weights_only=True)
            resumed_state = torch.load(interrupted / "epoch-5.pt", weights_only=True)
            for key, value in uninterrupted_state["model"].items():
                self.assertTrue(torch.equal(value, resumed_state["model"][key]))
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                phase4_train.predict(rows, req, output / "epoch-5.pt", True, "cpu")


if __name__ == "__main__":
    unittest.main()
