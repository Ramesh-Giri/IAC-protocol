# Change report: layabuild3-1208

Repo `.`, branch `feat/laya-phase3-1208`, range `03c92a6..8624f7d`.
14 commits, 0 merges, 10 files, +1374 / -5 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

## Independent result: NO-GO

The independent validator ran the frozen sealed evaluation once and ruled NO-GO.
The verdict cohort contains 430 examples from 320 families after five pre-registered exclusions.
Scores use the final tier with the locked floor, primary gold labels and family-bootstrap 95% intervals.

| Metric | Validator result | Family 95% interval | Required bar | Result |
|---|---:|---|---:|---|
| Security recall | 0.995 (190/191) | 0.983-1.000 | >=0.95 | Pass |
| Security precision | 0.607 (190/313) | 0.540-0.677 | >=0.60 | Pass, marginal |
| Cheap-versus-strong balanced accuracy | 0.616 | 0.571-0.663 | >=0.75 | Fail |
| Host-tools recall | 0.571 (24/42) | 0.415-0.723 | >=0.90 | Fail |

Host-tools precision was 0.195; the transparent rule alone recalled 0.262.
Only 27 of 101 cheap examples were recognised as cheap.
All bars passed together in zero of 2,000 family resamples.
The full 435-example cohort and the floor-off comparison have the same NO-GO outcome.
Security precision falls to 0.588 under the pre-registered Opus-only label sensitivity; that sensitivity does not change the already failing verdict.

These numbers are from the independent validation record and sealed report SHA256 `2a73691eb68ab7947ada9533209a56283c4625992a9ca04dd45f5618eefbebdf`.
The validator independently reproduced validation and holdout scoring against the frozen source and artifacts.
The report is bound to frozen configuration SHA256 `ad52924648fddcf0aabe0f1f648288a14dbb1824649d3c7cc38c882c4d1d3aa0`.
Per the pre-registered plan, the study stops without advisory activation or holdout tuning.

## What changed and why

The earlier router encoded security, complexity and native-tool needs in one exclusive tier label.
This change separates the security judgment from cheap-versus-strong complexity and keeps host tools as an independent capability flag.
The deterministic security floor remains byte-identical.
The experiment uses real training data, a declared finite validation search and a separate validator-controlled evaluation.
Private briefs, labels, model parameters and per-example artifacts remain in the ignored study overlay.
This report records the aggregate independent eligibility result.

## Runtime and research flow

The research command prepares frozen local encoder features and fits separate security and complexity heads at fixed regularization values, plus one fixed host head.
It compares the predeclared zero-shot and frozen-head candidates at the declared confidence thresholds.
The host rule remains primary unless its validation recall fails the declared bar, when the single predeclared host head is eligible.
A low-confidence decision may use the existing named, tool-free one-brief strong classifier.
Security-critical cascade answers count as expensive for complexity, while the security floor always wins final tier composition.

The builder exports blind inference inputs with complete prompt, contract, model, effort and cache identities for an authorized host executor.
Collection uses bounded concurrent measurements with one cache writer and preserves successful results across missing-only retries.
Validation features are prioritized so eligible zero-shot inference can overlap the remaining encoder work.
Feature lookup uses hashes rather than extraction order, so prioritization cannot shuffle training labels.
The same binary transforms and final decision function serve research and version-3 runtime configurations.
Optional host MPS extraction requires a fixed text-only CPU/MPS comparison and a separate complete candidate; argmax or cascade-boundary changes retain the CPU path.
The original CPU artifacts are preserved for audit.

Version-3 configurations are advisory-only in every site mode and retain the roster model.
Launch evidence includes the sanitized brief hash, binary Laya judgments, any strong-cascade judgment and the actual chosen model.
The outcome link joins the existing append-only closed-seat event by seat and task ID.
No command installs a configuration, changes a site setting, merges or pushes.

## Implementation choices and limits

The search declaration was committed before fitting.
The later lead-directed family weighting is one fixed method for every existing candidate, with no added search dimension.
Each class receives equal loss mass, then each represented family within that class receives equal mass.
Only non-security gold examples train and score the complexity head.
Final security promotions count as expensive in complexity scoring, and floor-on final security decisions drive the security metrics.
The validator controls exclusion of previously seen evaluation examples and the once-only verdict.

The report includes supports, floor-on/floor-off comparisons, family-bootstrap intervals and nested family reselection with out-of-bag scoring.
Those uncertainty estimates condition on the fixed training cohort and do not establish confidence calibration or reliable behavior on unsupported classes.
Model guidance stays in the existing private map; the change introduces no new provider, dependency, model checkpoint or paid service.

## Verification

Behavioral checks cover cascade precedence, confidence boundaries, nonfinite inference, class support, metadata isolation, family duplication invariance, feature-order stability and refusal to overwrite evaluation output.
Host-collection checks prove gold/metadata are absent from blind exports, stale identities fail before inference, confident briefs do not call the cascade and retries preserve successful cache entries.
Launcher checks prove advisory evidence cannot replace a roster model, including in active site mode, and that a real close event joins the launch evidence.
Actual local-checkpoint smoke checks matched research/runtime binary probabilities for zero-shot and selected-head paths using separate temporary fixtures.
The full AgentMail suite ran 269 tests: 267 passed and two optional numerical checks were skipped in the standard interpreter.
Both checks passed in the existing research environment, which passed all 13 phase-3 checks and all 57 library checks.
The 54 dashboard checks, launcher startup self-check and public scan with the site denylist also passed.
Exact receipts and private study outcomes accompany the handoff.

## Release impact and remaining work

This is an unmerged research branch with an advisory integration path.
The independent NO-GO rules out advisory activation for this study.
No configuration or policy activation is part of the change.
Dataset first-brief text differs from the live launcher's roster description, so actual live-launch performance is unmeasured.
The integrator must regenerate the project map for any eventual merged range and retain the independent validator's eligibility ruling.
No deployment, public publication or infrastructure operation was performed.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `53a0b37` 2026-12-08 08:51: Declare phase3 binary routing search before fitting
- `d425dc1` 2026-12-08 09:00: Build shared binary advisory router and bounded phase3 study
- `3043ecb` 2026-12-08 09:01: Treat security cascade answers as expensive for complexity
- `c87ffeb` 2026-12-08 09:04: Document binary study and exercise private-data isolation
- `dec4585` 2026-12-08 09:05: Keep study CLI discovery explicit and data-free
- `07064a5` 2026-12-08 09:24: Balance training families within each binary class before fitting
- `cb7cd5a` 2026-12-08 09:24: Compare family duplication invariance at the predictive function
- `a536bb3` 2026-12-08 09:30: Keep cohort measurements in the private study overlay
- `f60d283` 2026-12-08 09:36: Export blind cascade inputs for bounded host inference
- `74aa7bf` 2026-12-08 09:37: Prioritize validation features and export eligible blind requests early
- `7b6f7b5` 2026-12-08 09:38: Memoize the fixed host rule during family resampling
- `8e7ffeb` 2026-12-08 09:50: Gate optional host MPS extraction on a fixed CPU parity sample
- `2988020` 2026-12-08 09:54: Document the optional host device parity gate
- `8624f7d` 2026-12-08 10:17: Pin compute provenance and retain sanitized cascade failure evidence

## Source files (5)

### `agentmail/bin/agentmail-launch` (modified, +11/-2)
- Changed: `_laya_active_choice()`, `_laya_shadow_suggestion()`, `_log_launch_decision()`

### `agentmail/lib/laya_binary.py` (added, +148/-0)
- Added: `decide()`, `design()`, `family_class_weights()`, `fit_head()`, `host_rule()`, `needs_cascade()`, `predict_head()`, `probabilities()`, `softmax()`

### `agentmail/lib/laya_phase3.py` (added, +93/-0)
- Added: `digest()`, `route_phase3()`

### `agentmail/lib/laya_route.py` (modified, +6/-2)
- Changed: `route_task()`

### `agentmail/research/layaroute/phase3.py` (added, +623/-0)
- Added: `binary_score()`, `blind_packets()`, `cached_features()`, `cascade_packets()`, `cascades()`, `choose()`, `class Parser`, `collect()`, `collect_requests()`, `compare_device_features()`, `decisions()`, `device_parity()`, `dump()`, `emit()`, `error()`, `evaluate()`, `extract()`, `feature_identity()`, `fit()`, `freeze()`, `intervals()`, `jsonl()`, `load_data()`, `main()`, `predict()`, `rank()`, `rows()`, `score()`, `select()`, `sha()`, `summarize()`, `target()`

## Test files (3)

### `agentmail/lib/test_laya_binary.py` (added, +96/-0)
- Added: `class BinaryRoutingTests`, `test_binary_head_learns_both_classes_and_checks_shapes()`, `test_cascade_replaces_only_low_confidence_decisions()`, `test_cascade_security_answer_is_expensive_for_strong_decision()`, `test_duplicate_family_rows_cannot_dominate_training()`, `test_fallback_threshold_is_strict_and_zero_never_calls()`, `test_host_rule_requires_behavior_and_respects_exclusions()`, `test_nonfinite_probability_cannot_become_valid_route()`, `test_security_floor_overrides_both_heads_and_keeps_host()`

### `agentmail/tests/test_launch_laya_shadow.py` (modified, +44/-1)
- Added: `test_phase3_advisory_cannot_override_even_in_active_mode()`, `test_phase3_logs_picks_and_joins_real_close_outcome()`

### `agentmail/tests/test_laya_phase3.py` (added, +220/-0)
- Added: `class Phase3ScoringTests`, `infer()`, `read()`, `row()`, `test_blind_cascade_export_drops_all_gold_and_metadata()`, `test_cascade_collection_uses_only_uncertain_briefs_and_resumes_failures()`, `test_cli_nested_choice_uses_indented_structured_output()`, `test_device_gate_rejects_argmax_and_cascade_boundary_changes()`, `test_evaluation_never_overwrites_or_repeats_output()`, `test_exactly_eighteen_declared_joint_candidates()`, `test_false_security_promotion_counts_as_expensive_for_complexity()`, `test_feature_cache_order_cannot_shuffle_training_labels()`, `test_missing_class_is_undefined_and_cannot_qualify()`, `test_real_binary_schema_metadata_is_not_a_feature()`, `test_real_only_fit_select_roundtrip_ignores_unlisted_files()`, `test_runtime_dispatch_preserves_raw_floor_input()`, `test_train_validation_overlap_is_rejected()`

## Docs and context files (2)

### `agentmail/research/layaroute/PHASE3.md` (added, +76/-0)

### `agentmail/research/layaroute/README.md` (modified, +57/-0)
