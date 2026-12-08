# Change report: layaadv-1208

Repo `.`, branch `main`, range `a316e4b..946ed7c`.
27 commits, 1 merges, 56 files, +8218 / -60 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

## What and why
Laya, the experimental model-tier router, passed its security-critical check on a sealed test of unseen tasks (recall 0.950, precision 0.655) but failed its other decisions. This change ships only the part that passed, as advice: at seat launch, a security-critical prediction prints a one-line suggestion to consider the strongest model. Every launch also records private evidence so later training can learn from real outcomes. Laya never changes a model, runtime or launch decision.

## Flow (step by step)
1. `agentmail-launch` reads `laya_mode` (off, shadow or advisory; default shadow) from the ignored site policy.
2. For each seat it runs the frozen router in an isolated worker with a hard 20 second budget; any error, timeout or missing file records 'laya unavailable' and the launch continues.
3. In advisory mode, a security-critical result prints the advice line and adds it to the threaded startup mail; shadow prints nothing.
4. `log_launch` appends a private record (brief hash only, the three decisions with confidences, cascade answer, floor hit, mode, latency) under LAYA_DATA_DIR.
5. After seats close, `agentmail/bin/laya-outcomes` joins close events to those records by seat and task.

## How it is implemented
`agentmail/lib/laya_launch.py` holds the worker, advice and logging; `_laya_active_choice` in agentmail-launch is a compatibility boundary that always returns the roster model, and Laya output never reaches model_guard. The worker verifies the frozen router, checkpoint, sanitizer and locked security floor hashes before inferring. The earlier research code for the router stays under agentmail/research. Rejected: letting Laya select models, since only the security decision met its bar.

## How it was verified
Full AgentMail suite 299 tests OK with no skips; library 57 and dashboard 54 OK; 18 focused launch, advice and outcome tests including real process-group timeout cleanup and sender-bound mail; launcher self-check passed; public-scan clean. Not run: live advisory on this host's Apple GPU from the authoring sandbox (it degraded to 'laya unavailable' there as designed).

## Deploy / release impact
None for the public toolkit; the default is shadow. A site opts in by setting laya_mode to advisory in its private model policy and pointing LAYA_DATA_DIR at its private model files.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `cf21293` 2026-12-07 23:21 IAC: Add private Laya routing experiment with frozen evaluation and guarded launch
- `9609506` 2026-12-07 23:25 IAC: Document failed frozen routing evaluation and regenerate project map
- `03c92a6` 2026-12-07 23:25 IAC: Record routing change report and stop recommendation
- `53a0b37` 2026-12-08 08:51 IAC: Declare phase3 binary routing search before fitting
- `d425dc1` 2026-12-08 09:00 IAC: Build shared binary advisory router and bounded phase3 study
- `3043ecb` 2026-12-08 09:01 IAC: Treat security cascade answers as expensive for complexity
- `c87ffeb` 2026-12-08 09:04 IAC: Document binary study and exercise private-data isolation
- `dec4585` 2026-12-08 09:05 IAC: Keep study CLI discovery explicit and data-free
- `07064a5` 2026-12-08 09:24 IAC: Balance training families within each binary class before fitting
- `cb7cd5a` 2026-12-08 09:24 IAC: Compare family duplication invariance at the predictive function
- `a536bb3` 2026-12-08 09:30 IAC: Keep cohort measurements in the private study overlay
- `f60d283` 2026-12-08 09:36 IAC: Export blind cascade inputs for bounded host inference
- `74aa7bf` 2026-12-08 09:37 IAC: Prioritize validation features and export eligible blind requests early
- `7b6f7b5` 2026-12-08 09:38 IAC: Memoize the fixed host rule during family resampling
- `8e7ffeb` 2026-12-08 09:50 IAC: Gate optional host MPS extraction on a fixed CPU parity sample
- `2988020` 2026-12-08 09:54 IAC: Document the optional host device parity gate
- `8624f7d` 2026-12-08 10:17 IAC: Pin compute provenance and retain sanitized cascade failure evidence
- `3e57df6` 2026-12-08 10:49 IAC: Record phase3 validator NO-GO and final aggregate evidence
- `a22cf3a` 2026-12-08 11:03 IAC: Declare phase4 full-encoder eight-candidate search before fitting
- `432731a` 2026-12-08 11:06 IAC: Exclude historical routing runtime before phase4 fitting
- `1077165` 2026-12-08 11:12 IAC: Bound phase4 checkpoint storage without changing the search
- `eb06b40` 2026-12-08 11:14 IAC: Implement full-encoder multitask study with frozen provenance
- `1a3fa17` 2026-12-08 11:18 IAC: Resume only missing evaluation cascades and pin inference device
- `e9f3753` 2026-12-08 11:27 IAC: Bind phase4 cascade to fixed rubric and separate baseline evidence
- `d5b2add` 2026-12-08 11:48 IAC: Checkpoint encoder activations while preserving the declared fit
- `71507cd` 2026-12-08 19:21 IAC: docs: record phase4 validation failure and frozen handoff
- `946ed7c` 2026-12-08 20:43 IAC: Add frozen security-only Laya launch advice and outcome evidence
- merge `053a121`: Merge remote-tracking branch 'origin/main' into feat/laya-advisory-1208

## Source files (33)

### `agentmail/bin/agentmail-launch` (modified, +76/-20)
- Added: `_laya_active_choice()`, `_laya_shadow_suggestion()`, `_mail_security_advice()`
- Changed: `_log_launch_decision()`, `_mail_startup_failure()`, `build_command()`, `guard_report()`

### `agentmail/bin/change-report` (modified, +5/-1)
- Changed: `build()`

### `agentmail/bin/laya-outcomes` (added, +65/-0)
- Added: `class Parser`, `error()`, `main()`, `records()`

### `agentmail/bin/laya-route` (added, +148/-0)
- Added: `_use_local_venv()`, `chosen_model()`, `class Parser`, `emit()`, `error()`, `main()`

### `agentmail/bin/project-map` (modified, +23/-5)
- Added: `source_extension()`
- Changed: `build()`, `header_doc()`, `render()`

### `agentmail/lib/laya_binary.py` (added, +148/-0)
- Added: `decide()`, `design()`, `family_class_weights()`, `fit_head()`, `host_rule()`, `needs_cascade()`, `predict_head()`, `probabilities()`, `softmax()`

### `agentmail/lib/laya_cascade.py` (added, +134/-0)
- Added: `cache_key()`, `cached_infer()`, `command()`, `contract_text()`, `infer()`, `infer_request()`, `packet()`, `validate()`

### `agentmail/lib/laya_classifier.py` (added, +64/-0)
- Added: `design()`, `fit_head()`, `predict_head()`, `save_head()`, `softmax()`

### `agentmail/lib/laya_contract.py` (added, +80/-0)
- Added: `_load_tiers()`, `sanitize_full_text()`, `sanitize_text()`, `truncate_text()`

### `agentmail/lib/laya_launch.py` (added, +261/-0)
- Added: `_python()`, `_run_worker()`, `advice()`, `clean_heads()`, `compute()`, `data_directory()`, `digest()`, `infer()`, `join_outcomes()`, `log_launch()`, `mode()`, `safe_result()`, `unavailable()`

### `agentmail/lib/laya_multitask.py` (added, +65/-0)
- Added: `candidate_id()`, `decide()`, `metadata_prefix()`, `model_text()`, `needed()`, `safe_token()`

### `agentmail/lib/laya_phase3.py` (added, +93/-0)
- Added: `digest()`, `route_phase3()`

### `agentmail/lib/laya_phase4_cascade.py` (added, +47/-0)
- Added: `cache_key()`, `contract_text()`, `infer()`, `packet()`

### `agentmail/lib/laya_policy.py` (added, +47/-0)
- Added: `apply()`, `strong_only()`, `stronger()`

### `agentmail/lib/laya_route.py` (added, +328/-0)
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

### `agentmail/research/layaroute/phase3.py` (added, +631/-0)
- Added: `binary_score()`, `blind_packets()`, `cached_features()`, `cascade_packets()`, `cascades()`, `choose()`, `class Parser`, `collect()`, `collect_requests()`, `compare_device_features()`, `decisions()`, `device_parity()`, `dump()`, `emit()`, `error()`, `evaluate()`, `extract()`, `feature_identity()`, `fit()`, `freeze()`, `intervals()`, `jsonl()`, `load_data()`, `main()`, `predict()`, `rank()`, `rows()`, `score()`, `select()`, `sha()`, `summarize()`, `target()`

### `agentmail/research/layaroute/phase4.py` (added, +607/-0)
- Added: `atomic_dump()`, `attribution()`, `baseline_predictions()`, `cascade_packets()`, `check_device()`, `checked()`, `checkpoint_path()`, `choose()`, `class Parser`, `error()`, `evaluate()`, `evaluate_run()`, `evaluation_lock()`, `freeze()`, `intervals()`, `load_data()`, `main()`, `outputs_for()`, `predict_validation()`, `prediction_file()`, `predictions()`, `prepare()`, `read_rows()`, `request()`, `select()`, `sensitivity()`, `source_hashes()`, `summary()`, `train()`, `trajectory_dir()`, `verified_cascades()`

### `agentmail/research/layaroute/phase4_train.py` (added, +232/-0)
- Added: `__init__()`, `batch_tokens()`, `class MultiTask`, `enable_activation_checkpointing()`, `forward()`, `imports()`, `make_model()`, `parameter_sha()`, `predict()`, `targets_weights()`, `tokens_for()`, `train()`

### `agentmail/research/layaroute/rebuild_benchmark.py` (added, +121/-0)
- Added: `key()`, `load()`, `main()`, `sha()`

### `agentmail/research/layaroute/run_benchmark.py` (added, +148/-0)
- Added: `claude()`, `codex()`, `main()`, `make_prompt()`

### `agentmail/research/layaroute/summarize_benchmark.py` (added, +57/-0)
- Added: `main()`, `sha()`

### `agentmail/research/layaroute/train_router.py` (added, +775/-0)
- Added: `apply_recheck()`, `bootstrap_metrics()`, `cascade_packets()`, `categorical_metrics()`, `compare_native()`, `counts()`, `fallback_labels()`, `feature_key()`, `features()`, `fine_features()`, `fit()`, `fit_cascade()`, `floor_validation()`, `freeze_primary()`, `guarded_prediction()`, `hashed()`, `interval()`, `load_features()`, `main()`, `metrics()`, `model_map_hash()`, `native_inputs()`, `native_probabilities()`, `outcome_rule()`, `passes_bar()`, `predictions()`, `prepare()`, `publish()`, `read()`, `report()`, `sha()`, `transfer_diagnostics()`, `validation_decisions()`, `write()`

## Test files (12)

### `agentmail/lib/test_laya_binary.py` (added, +96/-0)
- Added: `class BinaryRoutingTests`, `test_binary_head_learns_both_classes_and_checks_shapes()`, `test_cascade_replaces_only_low_confidence_decisions()`, `test_cascade_security_answer_is_expensive_for_strong_decision()`, `test_duplicate_family_rows_cannot_dominate_training()`, `test_fallback_threshold_is_strict_and_zero_never_calls()`, `test_host_rule_requires_behavior_and_respects_exclusions()`, `test_nonfinite_probability_cannot_become_valid_route()`, `test_security_floor_overrides_both_heads_and_keeps_host()`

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

### `agentmail/tests/test_launch_laya_shadow.py` (added, +304/-0)
- Added: `class LaunchAdviceTests`, `digest()`, `frozen_infer()`, `prediction()`, `run_launch()`, `setUp()`, `start()`, `test_advice_only_for_positive_available_advisory()`, `test_advisory_mail_is_threaded_to_task_lead()`, `test_dry_run_does_not_compute_log_or_mail()`, `test_errors_and_timeouts_still_launch_the_roster_command()`, `test_join_real_seat_close_and_no_cross_task_matches()`, `test_joiner_version_help_unknown_flags_and_empty_state()`, `test_launch_print_mail_and_model_boundaries()`, `test_log_contains_required_evidence_and_no_brief_text()`, `test_missing_and_wrong_freeze_never_infer_or_advise()`, `test_missing_provider_retains_heads_without_advice()`, `test_no_mode_or_payload_can_select_another_model()`, `test_off_never_starts_worker_and_default_is_shadow()`, `test_pinned_security_uses_head_floor_and_only_uncertain_cascade()`, `test_predictions_do_not_enter_any_guard_inputs()`, `test_private_policy_accepts_only_the_three_advisory_modes()`, `test_process_group_timeout_kills_descendant()`, `test_startup_advice_delivers_under_launcher_sender_binding()`, `test_worker_payload_allowlist_drops_prose_and_rejects_invalid_probabilities()`

### `agentmail/tests/test_laya_phase3.py` (added, +220/-0)
- Added: `class Phase3ScoringTests`, `infer()`, `read()`, `row()`, `test_blind_cascade_export_drops_all_gold_and_metadata()`, `test_cascade_collection_uses_only_uncertain_briefs_and_resumes_failures()`, `test_cli_nested_choice_uses_indented_structured_output()`, `test_device_gate_rejects_argmax_and_cascade_boundary_changes()`, `test_evaluation_never_overwrites_or_repeats_output()`, `test_exactly_eighteen_declared_joint_candidates()`, `test_false_security_promotion_counts_as_expensive_for_complexity()`, `test_feature_cache_order_cannot_shuffle_training_labels()`, `test_missing_class_is_undefined_and_cannot_qualify()`, `test_real_binary_schema_metadata_is_not_a_feature()`, `test_real_only_fit_select_roundtrip_ignores_unlisted_files()`, `test_runtime_dispatch_preserves_raw_floor_input()`, `test_train_validation_overlap_is_rejected()`

### `agentmail/tests/test_laya_phase4.py` (added, +400/-0)
- Added: `__call__()`, `__init__()`, `activation_checkpointing_enable()`, `class Encoder`, `class Phase4ContractTests`, `class Tiny`, `class TinyEncoder`, `class Tokenizer`, `fail_once()`, `features()`, `forward()`, `infer()`, `make()`, `pad()`, `row()`, `test_activation_checkpointing_replays_dropout_loss_and_gradients()`, `test_attribution_partitions_final_confusions_by_own_cascade()`, `test_cli_version_home_unknown_flags_and_self_check()`, `test_evaluation_rejects_existing_destination_before_reading_freeze()`, `test_fixed_grid_and_confidence_boundary()`, `test_full_encoder_updates_reloads_and_resumes_completed_epochs()`, `test_metadata_excludes_all_routing_outputs_and_future_information()`, `test_missing_or_misidentified_cascade_cannot_qualify()`, `test_new_rubric_packet_keeps_legacy_prompt_and_cache_identity()`, `test_prepare_select_freeze_pipeline_binds_all_eight_saved_candidates()`, `test_reader_uses_allowlisted_metadata_and_rejects_overlap()`, `test_selection_bootstrap_scores_final_expensive_promotions()`, `test_three_independent_low_confidence_decisions_and_floor()`

### `agentmail/tests/test_project_map.py` (modified, +13/-2)
- Added: `test_extensionless_python_entrypoint_has_a_documented_purpose()`
- Changed: `test_map()`

## Docs and context files (11)

### `agentmail/LAYA.md` (added, +90/-0)

### `agentmail/OPERATIONAL_RULES.md` (modified, +2/-0)

### `agentmail/research/layaroute/PHASE3.md` (added, +76/-0)

### `agentmail/research/layaroute/PHASE4-RUBRIC.md` (added, +86/-0)

### `agentmail/research/layaroute/PHASE4.md` (added, +127/-0)

### `agentmail/research/layaroute/README.md` (modified, +183/-26)

### `agentmail/research/layaroute/TIERS.md` (added, +61/-0)

### `docs/changes/layabuild3-1208.md` (added, +152/-0)

### `docs/changes/layabuild4-1208.md` (added, +132/-0)

### `docs/changes/layaroute-1207.md` (added, +183/-0)

### `local/README.md` (modified, +4/-0)
