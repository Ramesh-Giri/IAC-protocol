# Change report: layaroute-1207

Repo `.`, branch `feat/laya-route-1207`, range `88023a7..9609506`.
2 commits, 0 merges, 38 files, +4613 / -110 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

## What and why
Launch-time routing needs reproducible evidence before changing the model assigned to a task.
This change adds a private Laya experiment, a strong-classifier cascade, an independently reviewed security floor, an inspect-only CLI and guarded launcher integration.
The once-only real holdout failed the preregistered acceptance rule for every declared candidate.
The experiment stops with existing roster selection and shadow defaults; no router configuration is published.
Detailed private metrics, confidence intervals, frozen hashes and the synthetic-to-real transfer finding are preserved in the ignored evaluation report.

## Flow (step by step)
1. Research code sanitizes historical first briefs, groups related tasks into families and assigns train, validation and holdout by deterministic hashes.
2. Real training and independently cross-checked synthetic briefs fit frozen-feature heads; validation selects calibration and the Laya-first cascade threshold.
3. A separately authorized native GPU driver updates the encoder and decision head using training only, then reloads the saved checkpoint for validation.
4. The primary is frozen before the native comparison; a fixed validation rule determines whether the single declared native alternative replaces it.
5. One offline report evaluates the held cohort, including and excluding the declared previously seen family, without changing any model or threshold.
6. Runtime routing inspects the original brief for security evidence, sanitizes it for inference, uses the selected classifier/cascade, applies the shared rails and submits model guidance to the existing final model guard.
7. Shadow mode preserves the roster model; explicit activation additionally requires qualified artifacts and a verified account-specific catalogue.

## How it is implemented
`laya_contract.py` shares tier definitions, private attribution scrubbing and the excerpt boundary.
`laya_safety.py` implements the approved deterministic lower bound over original text before scrubbing; known vocabulary gaps remain and it cannot establish security recall alone.
`laya_classifier.py`, `calibrate.py` and `train_router.py` share train-only fitting, exact feature identities, private artifact hashes and the frozen evaluation plan.
`fine_tune.py` trains the native model with inverse-frequency weighted cross-entropy and records actual completed epochs and saved-artifact metrics.
`laya_cascade.py` collects one brief per pinned strong-model call through a tool-free bounded transport; the evaluated seed cache is immutable and new runtime predictions use a separate cache.
`laya_policy.py` shares the existing floor and low-confidence promotion with evaluation.
`laya_route.py` and `agentmail-launch` verify qualification, retain pinned roles and use the existing final model guard.
The hard model benchmark verifies exact answer-hash grade joins and derives advisory tier choices from scores and measured costs; token proxies are not dollar prices, and source-only answers do not establish host-tool ability.
`change-report` supports omitting private author names from generated public reports; `project-map` recognizes extensionless Python CLIs and header documentation after shebangs.
Private briefs, labels, model weights, logs, receipts and experiment metrics stay in the ignored overlay.

## How it was verified
The full AgentMail suite passed 254 tests and the library suite passed 49 tests in the Laya environment; the launcher self-check passed.
Tests exercise raw-text floor preservation, custody/system prohibition classes, family splits, no held rows in native training exports, held-gold independence of fitting, immutable inference caches, tool-output rejection, qualification gates, the seen-family verdict and the fixed post-test outcome rule.
Actual CLI dry-runs inspect a custody brief and a pinned parent seat without launching either.
The local site-policy overlay is absent, and a verified catalogue was unavailable in this worktree; these checks establish shadow inspection and refusal to select an unverified model, not successful activation.
The independent validator approved the floor as a lower bound with known misses and cleared the pre-holdout process.
Both the full tracked-file privacy scan and the added-lines/commit-message privacy scan passed after consolidating the private experimental history.
The original unpushed history is archived privately; consolidation preserved the approved floor and training source bytes.
No active routing, cloud operation, deployment or live launch is part of these checks.
Accelerator training is seeded and hash-recorded but is not promised to reproduce bit for bit.
Bootstrap intervals condition on the selected configuration; few families, absent classes and a one-example class limit confidence, and validation search can inflate apparent performance.

## Deploy / release impact
No deployment, merge, push or site-policy activation is performed by this change.
The default remains shadow and pinned roles keep their roster models.
Native weights and all experiment artifacts remain private and are required to reproduce the corresponding metrics.
A passing predeclared selector would require independent review and the lead's activation decision; a failing result stops the experiment without holdout tuning.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `cf21293` 2026-12-07 23:21: Add private Laya routing experiment with frozen evaluation and guarded launch
- `9609506` 2026-12-07 23:25: Document failed frozen routing evaluation and regenerate project map

## Source files (25)

### `agentmail/bin/agentmail-launch` (modified, +116/-19)
- Added: `_laya_active_choice()`, `_laya_shadow_suggestion()`
- Changed: `_log_launch_decision()`, `build_command()`, `guard_report()`

### `agentmail/bin/change-report` (modified, +5/-1)
- Changed: `build()`

### `agentmail/bin/laya-route` (added, +148/-0)
- Added: `_use_local_venv()`, `chosen_model()`, `class Parser`, `emit()`, `error()`, `main()`

### `agentmail/bin/project-map` (modified, +23/-5)
- Added: `source_extension()`
- Changed: `build()`, `header_doc()`, `render()`

### `agentmail/lib/laya_cascade.py` (added, +128/-0)
- Added: `cache_key()`, `cached_infer()`, `command()`, `contract_text()`, `infer()`, `packet()`, `validate()`

### `agentmail/lib/laya_classifier.py` (added, +64/-0)
- Added: `design()`, `fit_head()`, `predict_head()`, `save_head()`, `softmax()`

### `agentmail/lib/laya_contract.py` (added, +80/-0)
- Added: `_load_tiers()`, `sanitize_full_text()`, `sanitize_text()`, `truncate_text()`

### `agentmail/lib/laya_policy.py` (added, +47/-0)
- Added: `apply()`, `strong_only()`, `stronger()`

### `agentmail/lib/laya_route.py` (added, +324/-0)
- Added: `_apply_calibration()`, `_cached_model_path()`, `_load_json()`, `_local_router()`, `_native_router()`, `_predict_local()`, `_predict_native()`, `_predict_remote()`, `_predict_trained()`, `_qualified()`, `_stronger_tier()`, `_weights_hash()`, `class NoRedirect`, `data_directory()`, `redirect_request()`, `repository_root()`, `route_task()`, `sanitize_brief()`, `static_tier()`

### `agentmail/lib/laya_safety.py` (added, +97/-0)
- Added: `_near()`, `in_scope_text()`, `security_floor_evidence()`

### `agentmail/lib/model_guard.py` (modified, +14/-5)
- Changed: `_load_policy()`, `to_log_dict()`, `write_decision_log()`

### `agentmail/research/layaroute/build_history.py` (added, +119/-0)
- Added: `brief_text()`, `main()`, `parse_mail()`, `sanitize()`

### `agentmail/research/layaroute/build_model_map.py` (added, +78/-0)
- Added: `main()`

### `agentmail/research/layaroute/calibrate.py` (added, +340/-0)
- Added: `adjust()`, `artifact_hash()`, `bootstrap_ci()`, `brier()`, `family_groups()`, `file_sha256()`, `find()`, `fit_confidence_threshold()`, `main()`, `metric_rows()`, `pred()`, `probs()`, `task_stem()`, `tokens()`, `union()`

### `agentmail/research/layaroute/collect_cascade.py` (added, +41/-0)
- Added: `main()`

### `agentmail/research/layaroute/fine_tune.py` (added, +188/-0)
- Added: `digest()`, `epoch_end()`, `expired()`, `main()`, `read()`, `score()`, `weighted_loss()`

### `agentmail/research/layaroute/generate_synthetic.py` (added, +172/-0)
- Added: `_parse_json()`, `_prompt()`, `_run_claude()`, `_run_codex()`, `main()`

### `agentmail/research/layaroute/grade_benchmark.py` (added, +100/-0)
- Added: `digest()`, `main()`, `run_claude()`, `run_codex()`

### `agentmail/research/layaroute/label_synthetic.py` (added, +138/-0)
- Added: `_claude()`, `_codex()`, `main()`

### `agentmail/research/layaroute/overfit_audit.py` (added, +115/-0)
- Added: `bootstrap()`, `compare()`, `main()`, `shingles()`

### `agentmail/research/layaroute/rebuild_benchmark.py` (added, +121/-0)
- Added: `key()`, `load()`, `main()`, `sha()`

### `agentmail/research/layaroute/run_benchmark.py` (added, +148/-0)
- Added: `claude()`, `codex()`, `main()`, `make_prompt()`

### `agentmail/research/layaroute/summarize_benchmark.py` (added, +57/-0)
- Added: `main()`, `sha()`

### `agentmail/research/layaroute/train_router.py` (added, +775/-0)
- Added: `apply_recheck()`, `bootstrap_metrics()`, `cascade_packets()`, `categorical_metrics()`, `compare_native()`, `counts()`, `fallback_labels()`, `feature_key()`, `features()`, `fine_features()`, `fit()`, `fit_cascade()`, `floor_validation()`, `freeze_primary()`, `guarded_prediction()`, `hashed()`, `interval()`, `load_features()`, `main()`, `metrics()`, `model_map_hash()`, `native_inputs()`, `native_probabilities()`, `outcome_rule()`, `passes_bar()`, `predictions()`, `prepare()`, `publish()`, `read()`, `report()`, `sha()`, `transfer_diagnostics()`, `validation_decisions()`, `write()`

### `docs/map/graph.json` (modified, +292/-16)

## Test files (9)

### `agentmail/lib/test_laya_cascade.py` (added, +78/-0)
- Added: `class CascadeBoundaryTests`, `test_command_preserves_rules_and_disables_tool_features()`, `test_inference_rejects_tool_events_before_returning_a_label()`, `test_live_inference_never_mutates_the_frozen_evaluation_seed()`, `test_result_rejects_stale_identity_and_nonfinite_confidence()`, `test_shared_low_confidence_promotion_and_floor()`, `test_strong_only_order_preserves_the_predeclared_rails()`

### `agentmail/lib/test_laya_lineage.py` (added, +50/-0)
- Added: `class LayaLineageTests`, `test_explicit_task_reference_connects_different_stems()`, `test_named_lineage_variants_share_families()`, `test_private_sibling_override_connects_cross_project_briefs()`

### `agentmail/lib/test_laya_route.py` (added, +121/-0)
- Added: `class LayaRouteHelpers`, `test_brief_sanitizer_removes_credentials_identity_and_paths()`, `test_calibration_probabilities_stay_normalized()`, `test_external_remote_endpoint_is_rejected_before_network()`, `test_low_confidence_promotes_one_step()`, `test_nonfinite_model_output_is_an_unqualified_fallback()`, `test_scrubber_preserves_ordinary_words_and_paragraphs()`, `test_scrubbing_cannot_erase_security_floor_evidence()`, `test_security_intent_floor_overrides_model_prediction()`, `test_shared_sanitizer_keeps_tail_under_runtime_limit()`, `test_static_tiers_cover_five_classes()`, `test_strong_only_selector_works_when_laya_shadow_is_unavailable()`

### `agentmail/lib/test_laya_safety.py` (added, +100/-0)
- Added: `class SecurityIntentFloorTests`, `test_negative_incidental_names_exclusions_and_reporting()`, `test_positive_sensitive_actions()`

### `agentmail/lib/test_laya_training.py` (added, +173/-0)
- Added: `class TrainingIndependenceTests`, `score()`, `test_changing_holdout_gold_cannot_change_fitted_parameters_or_selection()`, `test_native_exports_exclude_holdout_and_preserve_choice_order()`, `test_outcome_rule_uses_only_predeclared_primary_and_strong_selector()`, `test_report_refuses_to_open_holdout_before_native_choice_is_frozen()`, `test_report_verdict_uses_unseen_cohort_and_does_not_choose_native_after_test()`, `test_transfer_distribution_counts_real_training_rows_only()`

### `agentmail/lib/test_model_guard.py` (modified, +5/-1)
- Changed: `test_log_schema_has_every_field_the_overseer_specified()`

### `agentmail/tests/test_change_report.py` (modified, +5/-0)
- Changed: `class A`

### `agentmail/tests/test_launch_laya_shadow.py` (added, +90/-0)
- Added: `class LayaShadowLaunchTests`, `setUp()`, `test_active_selection_falls_back_when_guard_rejects()`, `test_active_selection_refuses_unqualified_or_unverified_route()`, `test_active_selection_requires_explicit_mode_and_guard_approval()`, `test_pinned_roles_bypass_laya()`, `test_suggestion_is_parsed_as_log_evidence()`, `test_timeout_degrades_to_unavailable()`

### `agentmail/tests/test_project_map.py` (modified, +13/-2)
- Added: `test_extensionless_python_entrypoint_has_a_documented_purpose()`
- Changed: `test_map()`

## Docs and context files (4)

### `agentmail/OPERATIONAL_RULES.md` (modified, +2/-0)

### `agentmail/research/layaroute/README.md` (modified, +79/-26)

### `agentmail/research/layaroute/TIERS.md` (added, +61/-0)

### `docs/map/PROJECT_MAP.md` (modified, +106/-35)
