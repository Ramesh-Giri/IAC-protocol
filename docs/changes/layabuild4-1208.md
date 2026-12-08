# Change report: layabuild4-1208

Repo `.`, branch `feat/laya-phase4-1208`, range `3e57df6..d5b2add`.
7 commits, 0 merges, 10 files, +1634 / -10 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

## What and why

Phase 3 did not reach the strength and host-capability bars on unseen families.
This change prepares a predeclared eight-candidate study that trains the full shared encoder and three binary heads on real briefs, with a fixed low-confidence cascade and unchanged security floor.
The phase-3 frozen router remains a comparison row, and the result stays advisory-only.
All eight candidates were fitted and reloaded for validation. None passed all four validation bars. The declared ranking selected learning rate 1e-5, epoch 3, metadata off; that unchanged result was frozen and mailed to the lead and independent validator before holdout access. The independent holdout verdict remains pending.

## Flow (step by step)

1. The committed declaration fixes the eight learning-rate/epoch/metadata combinations before fitting.
2. `phase4.py prepare` verifies the real train/validation split, original cached checkpoint, source, privacy terms and frozen baseline, then writes the immutable private request.
3. The registered host executor runs four five-epoch full-encoder trajectories with class/family loss weights, saving candidate weights at epochs three and five and bounded optimizer/RNG resume slots.
4. Validation predictions are made after reloading each saved candidate.
5. Blind cascade packets contain only sanitized brief text, bound to the named model, full prompt and contract hash.
6. Learned candidates use the verbatim phase-4 rubric and a fresh validation cache; the comparison baseline keeps its original prompt and separate cache.
7. The builder selects only among all eight learned candidates and reports the baseline, fixed-choice family intervals, nested selection estimates and non-gating sensitivity/attribution diagnostics.
8. `freeze` binds the chosen candidate and the complete selection evidence; the builder sends those hashes before the validator can evaluate the holdout.
9. Evaluation rejects training overlap, pins the validation-prediction device and starts fresh holdout inference for both prompt paths.
10. An unfinished cascade can resume only in its original directory with identical input/freeze/device and saved inference hashes, filling missing cache keys without re-predicting or replacing successes.
11. A completed evaluation refuses a repeated run, and no command activates routing, changes the roster, merges or pushes.

## How it is implemented

`laya_multitask.py` defines the metadata allowlist and independent three-head confidence decisions.
Historical runtime, assigned model, seat identity, outcomes, family IDs and labels are excluded from the prefix.
The prefix uses project and repository/extension tokens extracted from the sanitized brief.
`phase4_train.py` uses the original encoder, masked mean pooling, three linear heads, full float32 AdamW updates and per-head class/family weights.
Security rows have zero weight in the strength loss.
Non-reentrant activation checkpointing preserves RNG state so dropout replays during recompute.
The first uncheckpointed attempt was stopped under reported memory pressure before any completed epoch, candidate checkpoint, validation prediction or cascade call; its evidence is preserved and excluded.
The corrected run uses a fresh request and output directory.
`laya_phase4_cascade.py` hash-locks the verbatim labelling rubric while reusing the existing tool-free transport.
The legacy module's packet, cache identity and command remain unchanged.
The baseline and learned-candidate caches have separate filenames and full-prompt identities.
`phase4.py` implements immutable input checks, complete-grid selection, family-bootstrap and nested estimates, Opus-only/per-target agreement sensitivity, decision-level cascade attribution, freezing and guarded evaluation resume.
Intervals condition on the trained candidates and do not include encoder-refit uncertainty.

## How it was verified

The current source passed 282 AgentMail tests and 13 focused phase-4 tests, including actual tiny-torch full-encoder updates, saved-artifact reload and interrupted-epoch recovery.
The activation-checkpointing fixture has dropout enabled and verifies plain versus checkpointed loss and every parameter gradient within rtol 1e-6 and atol 1e-7.
Evaluation fixtures simulate a four-call attempt with one transient failure, then verify exactly one missing retry, byte-identical saved inference, and no repeated prediction or feature extraction.
Mismatched input, tampered inference, wrong device and completed-run retries are rejected.
Attribution tests verify that own-cascade and no-own-cascade confusion partitions sum to the final metric confusion counts.
Initial development exposed a checkpoint reload failure because the installed Torch version value was a non-primitive object; storing its string representation corrected the weights-only reload.
A full-suite invocation initially differed only in interpreter paths because a wrapper resolved another Python from PATH; the suite passed after using one existing interpreter consistently, without changing the test or implementation.
The unchanged Laya library suite passed 36 regression tests.
Offline startup self-check, phase-4 self-check, staged public scan and whitespace checks passed.
The original-checkpoint MPS forward smoke verified all 394,781,696 encoder parameters trainable and three finite binary heads, with no optimizer step or study-row access.
The independent validator reviewed the declaration, metadata exclusions, fit/loss semantics, rubric, cache separation, evaluation recovery and checkpointing parity before the qualified run.
The qualified executor completed all four trajectories and 20 epochs, then all eight reloaded validation predictions on MPS, with wrapper exit 0. Each epoch recorded 135 optimizer updates and nonzero encoder-gradient updates. The builder independently verified every epoch receipt, all eight checkpoint and prediction hashes, source/data identities, checkpointing provenance and both cache contracts. The fresh rubric cache completed 275 of 275 requested classifications with zero failures. The separate original baseline cache covered all 204 baseline requests, requiring no new legacy calls.

Selection used all 339 validation rows in 255 families and the declared ranking. No candidate passed all four bars. The selected learning rate 1e-5, epoch 3, metadata-off candidate had floor-on security recall 94.12% (96/102), security precision 54.24% (96/177), non-security strength balanced accuracy 74.81%, and emitted host recall 73.21% (41/56). All four point-estimate bars failed. Host precision was 85.42%; any-cascade fraction was 40.71%. The unchanged baseline had security recall 99.02%, precision 47.42%, strength balanced accuracy 60.04%, and host recall 57.14%.

The selected floor-off results were security recall 93.14%, precision 65.07%, strength balanced accuracy 78.24%, and host recall 73.21%; this diagnostic also failed the combined bars. Raw binary heads and post-cascade/final confusions are reported separately. The own-decision cascade fractions were security 13.57% of all rows, strength 13.50% of eligible non-security rows, and host 13.27% of all rows. Raw host recall was 60.71%, compared with final 73.21%. Own-cascade host rows contributed 12 true positives and 2 false negatives; rows whose host decision did not use the cascade contributed 29 true positives and 13 false negatives. These groups describe decision provenance, with floor and cross-decision tier promotions retained in the no-own-cascade group.

The 2,000 fixed-choice family-bootstrap 95% intervals were security recall 88.63–98.86%, precision 45.83–62.50%, strength balanced accuracy 68.99–80.81%, and host recall 57.62–90.00%. The 500 nested family in-bag selection/out-of-bag estimates had medians 92.59%, 54.05%, 73.66%, and 70.71%, respectively; all bars passed in 1/500 replicates. The selected candidate won 228/500 in-bag rankings; other candidates won the remainder. These estimates condition on fitted candidates and do not measure encoder-refit uncertainty.

Mandatory non-gating Opus-only floor-on sensitivity gave security recall 94.68%, precision 50.28%, strength balanced accuracy 72.46%, and host recall 71.93%. The per-target Opus/Sol agreed subset gave 94.57%, 55.77%, 74.26%, and 86.96%, respectively. Full confusion counts, floor-off sensitivities, all eight trials and attribution partitions are bound in the frozen selection evidence. No threshold, grid, floor or ranking was changed after these results.

The immutable freeze SHA256 is `459120b1952c02bf087e484019e4d5105048f686815e31d2958aa2e6ca27686e`; the selected checkpoint SHA256 is `0fd6d4f7e6904cf4394a8cfaa1d7f4a41fa061db4e7734c6acbe293def7bab64`; selection SHA256 is `b4cfe89ffaf6156682879b18ccc75aabf2d71e935f7d652c8a958460f4885d39`. Both lead and validator received the choice and complete artifact identities at 2026-12-08 13:34:32 UTC, before any independent holdout evaluation. The builder has not read sealed inputs or old per-row holdout outputs. The independent holdout result is pending and is not represented as a pass.

## Deploy / release impact

None.
All training data, fitted weights, caches and private receipts remain in the ignored local overlay.
The target definitions were sharpened after the phase-3 bar failure, and the reused holdout text is accepted for this phase only under the validator's stated conditions.
The final verdict must disclose that history and separately score the frozen decisions against phase-3 labels.
A later phase requires a fresh unseen-family holdout.
Dataset-brief performance does not establish performance on the live launcher's description-only input.
Live advisory activation and manual launch acceptance remain unperformed.

No product flow was activated or changed, so there is no user-visible workbook case to update. Project-map regeneration remains a merge-time requirement; this branch is not merged or pushed.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `a22cf3a` 2026-12-08 11:03: Declare phase4 full-encoder eight-candidate search before fitting
- `432731a` 2026-12-08 11:06: Exclude historical routing runtime before phase4 fitting
- `1077165` 2026-12-08 11:12: Bound phase4 checkpoint storage without changing the search
- `eb06b40` 2026-12-08 11:14: Implement full-encoder multitask study with frozen provenance
- `1a3fa17` 2026-12-08 11:18: Resume only missing evaluation cascades and pin inference device
- `e9f3753` 2026-12-08 11:27: Bind phase4 cascade to fixed rubric and separate baseline evidence
- `d5b2add` 2026-12-08 11:48: Checkpoint encoder activations while preserving the declared fit

## Source files (6)

### `agentmail/lib/laya_cascade.py` (modified, +10/-4)
- Added: `infer_request()`
- Changed: `infer()`

### `agentmail/lib/laya_multitask.py` (added, +65/-0)
- Added: `candidate_id()`, `decide()`, `metadata_prefix()`, `model_text()`, `needed()`, `safe_token()`

### `agentmail/lib/laya_phase4_cascade.py` (added, +47/-0)
- Added: `cache_key()`, `contract_text()`, `infer()`, `packet()`

### `agentmail/research/layaroute/phase3.py` (modified, +14/-6)
- Changed: `blind_packets()`, `collect_requests()`

### `agentmail/research/layaroute/phase4.py` (added, +607/-0)
- Added: `atomic_dump()`, `attribution()`, `baseline_predictions()`, `cascade_packets()`, `check_device()`, `checked()`, `checkpoint_path()`, `choose()`, `class Parser`, `error()`, `evaluate()`, `evaluate_run()`, `evaluation_lock()`, `freeze()`, `intervals()`, `load_data()`, `main()`, `outputs_for()`, `predict_validation()`, `prediction_file()`, `predictions()`, `prepare()`, `read_rows()`, `request()`, `select()`, `sensitivity()`, `source_hashes()`, `summary()`, `train()`, `trajectory_dir()`, `verified_cascades()`

### `agentmail/research/layaroute/phase4_train.py` (added, +232/-0)
- Added: `__init__()`, `batch_tokens()`, `class MultiTask`, `enable_activation_checkpointing()`, `forward()`, `imports()`, `make_model()`, `parameter_sha()`, `predict()`, `targets_weights()`, `tokens_for()`, `train()`

## Test files (1)

### `agentmail/tests/test_laya_phase4.py` (added, +400/-0)
- Added: `__call__()`, `__init__()`, `activation_checkpointing_enable()`, `class Encoder`, `class Phase4ContractTests`, `class Tiny`, `class TinyEncoder`, `class Tokenizer`, `fail_once()`, `features()`, `forward()`, `infer()`, `make()`, `pad()`, `row()`, `test_activation_checkpointing_replays_dropout_loss_and_gradients()`, `test_attribution_partitions_final_confusions_by_own_cascade()`, `test_cli_version_home_unknown_flags_and_self_check()`, `test_evaluation_rejects_existing_destination_before_reading_freeze()`, `test_fixed_grid_and_confidence_boundary()`, `test_full_encoder_updates_reloads_and_resumes_completed_epochs()`, `test_metadata_excludes_all_routing_outputs_and_future_information()`, `test_missing_or_misidentified_cascade_cannot_qualify()`, `test_new_rubric_packet_keeps_legacy_prompt_and_cache_identity()`, `test_prepare_select_freeze_pipeline_binds_all_eight_saved_candidates()`, `test_reader_uses_allowlisted_metadata_and_rejects_overlap()`, `test_selection_bootstrap_scores_final_expensive_promotions()`, `test_three_independent_low_confidence_decisions_and_floor()`

## Docs and context files (3)

### `agentmail/research/layaroute/PHASE4-RUBRIC.md` (added, +86/-0)

### `agentmail/research/layaroute/PHASE4.md` (added, +127/-0)

### `agentmail/research/layaroute/README.md` (modified, +46/-0)
