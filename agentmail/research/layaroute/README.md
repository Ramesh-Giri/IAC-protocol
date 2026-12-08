# Laya routing research

This folder contains portable code for a private, launch-time task-tier experiment.
AgentMail briefs, labels, benchmark answers, learned parameters, checkpoints and receipts belong only in the ignored `local/laya/` overlay.
No command here merges, pushes, deploys or changes the site's activation setting.

`TIERS.md` defines five exclusive tiers and an independent host-tool capability flag.
`laya_contract.py` shares that definition, privacy scrubbing and excerpting between research and inference.
Private identity patterns belong in the overlay's `privacy-terms.txt`, with an optional `LAYA_PRIVACY_TERMS` override.
`laya_safety.py` inspects the original brief before scrubbing and emits category-only security evidence.
The floor is a deterministic lower bound, independently reviewed before the real holdout is opened.

The prepared real examples are grouped by normalized task lineage, explicit references and near-duplicate similarity.
Families are assigned to the real holdout by a fixed hash.
A second hash carves validation families from training.
Synthetic consensus examples enter training only.
Singleton classes can lack independent validation or holdout support; report those limits rather than inventing examples.
Private `family-overrides.json` records explicit cross-project sibling groups that cannot be recovered from task stems or lexical similarity alone.
Correct a lineage leak before training or evaluation; a checkpoint trained on any newly held-out member cannot qualify on that family.

`train_router.py` trains a deterministic, class-balanced softmax head over frozen Laya embeddings and zero-shot probabilities, compares real-only and synthetic-augmented fits, and selects regularization, temperature and ensemble weight using validation only.
`fine_tune.py` uses the installed native Laya training APIs to update the encoder and decision head with inverse-frequency weighted cross-entropy.
It reads separate train/validation exports, selects epoch and learning rate on validation, saves a private checkpoint, and validates that saved artifact after reload.
The GPU runner is separate from the ordinary sandbox when the sandbox lacks Metal access.
Fixed seeds and artifact hashes establish provenance; accelerator retraining is not promised to be bit-identical.

`laya_cascade.py` is the shared collector/runtime transport for one-brief strong classification.
It names its model and effort, retains execpolicy rules, disables tool-bearing features, rejects tool items, validates the final schema, and bounds the call's duration and output.
Cache identities include the complete sanitized prompt, contract, model and effort.
The evaluated seed cache is immutable; new live predictions append only to a separate runtime cache.
`collect_cascade.py` reads only blind inputs, with no gold labels, split flags or Laya predictions.
`laya_policy.py` shares low-confidence promotion and the final security floor between evaluation and serving.

Prepare and select candidates without measuring the holdout:

```sh
python train_router.py --data-dir <private-data> --stage prepare
python train_router.py --data-dir <private-data> --stage features
python train_router.py --data-dir <private-data> --stage fit
python train_router.py --data-dir <private-data> --stage fit-cascade
python train_router.py --data-dir <private-data> --stage freeze-primary
```

Use the task's existing Laya environment for the commands above.
For the predeclared native alternative, export `native-inputs`, run `fine_tune.py --help` on the authorized GPU seat, then collect `fine-features` from its corrected output directory.
Run `fit-cascade --native-alternative` and `compare-native` once under the declared comparison rule; do not refit or replace the frozen primary afterward.
The native alternative becomes primary only if it passes both validation bars and its row-bootstrap lower 95% balanced-accuracy bound exceeds the frozen primary point estimate.
The initial dataset, rechecked gold and model selections must be frozen before reporting.
Evaluate the real holdout once with `train_router.py --data-dir <private-data> --stage report`.
That same committed command reproduces all metrics offline from the pinned private features, decisions and selected parameters.
The report includes raw predictors, floor-only comparisons, the frozen/declared primary and native alternative, the strong selector with Laya removed, per-class support, confusion matrices, family-bootstrap intervals, static/majority baselines and the share decided by Laya alone.
Every holdout result is reported including and excluding any declared previously seen family; the verdict uses the cohort excluding it.
The transfer diagnostics show each fixed predictor's top-choice counts on real training, validation and holdout briefs, alongside synthetic and real cohort metrics for the frozen-feature heads.
Synthetic training fit is marked as in-sample and cannot establish transfer to real tasks.
The comparison and outcome rules are fixed in the private holdout plan before either predictor is scored.
Bootstrap intervals condition on the selected configuration and do not correct validation-search optimism or establish capability for absent or single-example classes.
Do not tune a model, threshold or floor using the report.

Under the predeclared outcome rule, a passing primary proceeds to independent review.
If the primary fails but the strong selector with the existing rails passes, the prepared selector uses strong classification and keeps Laya in shadow logging.
If both fail, stop without holdout retuning.
`publish` prepares a private runtime configuration only for a selector that qualifies under that rule.
It verifies input and source hashes and does not enable active routing.
These are historical research qualification rules, not authorization for live model selection.
The launcher now supports only `off`, `shadow` (default), and `advisory`; every mode retains the roster model and runtime.
Only the validated phase-4 security decision can produce launch advice. Strength and host predictions are logged only.
See [launch advice and private outcome evidence](../../LAYA.md) for the current integration contract.

Inspect a seat or brief without launching:

```sh
agentmail/bin/laya-route --data-dir <private-data> --brief 'Fix pagination against the supplied examples' --dry-run
agentmail/bin/laya-route --data-dir <private-data> --seat <seat-id> -d <mail-root> --dry-run --json
```

The hard model benchmark is separate from classifier training and the real holdout.
`rebuild_benchmark.py --bench-dir <private-data>/bench` verifies answer-hash/grade joins, rebuilds the summary and derives model guidance.
The map chooses the lowest measured cost within 0.2 score points of the best per provider/tier, subject to the declared security floor.
Codex cost remains an uncached-input-plus-output token proxy, not a dollar price.
Source-only answers do not establish host-tool capability, and one answer per question does not establish reliable minimum model capability.

## Binary phase 3

`PHASE3.md` declares the separate security and complexity judgments, the independent host capability flag, the eighteen-combination maximum and the exact scoring rules before fitting.
`phase3.py` reads only the real training and validation files for model selection.
Metadata, outcomes and assigned models are stripped from inference inputs.
Frozen encoder heads and zero-shot probabilities use the same `laya_binary.py` transforms and decision composition as the advisory runtime.
The existing deterministic security floor is unchanged.

Use the existing local Laya environment and explicit private paths:

```sh
python phase3.py --base <private-data>/phase3 --stage features
python phase3.py --base <private-data>/phase3 --stage fit
python phase3.py --base <private-data>/phase3 --stage cascade-packets
# The authorized host executor runs this blind-input command where needed:
python phase3.py --stage collect --input <private-data>/phase3/build/cascade-inputs.jsonl --output <private-data>/phase3/build
python phase3.py --base <private-data>/phase3 --stage select
python phase3.py --base <private-data>/phase3 --stage freeze
```

The builder sends the frozen choice and all hashes to the independent validator before evaluation.
Only that validator runs the following, once, using a new output directory:

```sh
python phase3.py --stage evaluate --input <validator-input.jsonl> --freeze <private-data>/phase3/build/frozen-router.json --output <new-evaluation-dir>
```

Evaluation verifies source/artifact/data identities and rejects any train/validation family.
The data owner and validator separately exclude previously evaluated families.
An existing evaluation destination causes a refusal rather than an overwrite or silent repeat.
The report shows final-tier floor-on/floor-off metrics, supports and family-bootstrap intervals.
Nested validation estimates repeat selection on resampled families and evaluate out-of-bag families, conditioning on the fixed real training cohort.
Binary confidence has no empirical calibration guarantee on this new population.
No data or result belongs in the public repository.

A version-3 private router config produces advisory evidence in every site mode and never replaces the roster model.
No command here installs that configuration or changes site settings.
The launch log retains the sanitized brief hash, binary Laya judgments, any low-confidence strong-cascade judgment and the actual chosen model.
The offline cascade collector bounds concurrent one-brief inference calls and appends successful records from one writer.
Failures preserve successes for a missing-only retry; gold labels and metadata are never passed to inference.
Its outcome link joins the existing append-only `events.jsonl` closed event by seat and task ID; an unfinished seat remains explicitly pending.
A missing cascade is recorded as unavailable and cannot qualify a model override.

Optional host MPS extraction is a compute optimization for the same frozen checkpoint.
It requires a fixed, label-blind fifty-row input and fresh CPU/MPS extraction into separate directories:

```sh
python phase3.py --stage device-parity --input <fixed-text-only-sample.jsonl> --output <new-parity-dir>
python phase3.py --stage features --base <private-data>/phase3 --output <new-mps-feature-dir> --device mps
```

The second command is allowed only after the comparison passes and its report is independently verified.
The comparison reports maximum probability/embedding deltas and rejects any zero-shot argmax or declared cascade-threshold change.
MPS unavailability or CPU fallback retains the original CPU path.
No checkpoint, tokenizer, pooling method, precision conversion, candidate or validation threshold changes.
The CPU run continues until the complete separate candidate is verified; MPS never appends to the CPU cache.

## Full encoder phase 4

`PHASE4.md` declares eight full-encoder candidates before fitting.
`laya_multitask.py` shares metadata allowlisting and three-head cascade composition.
`phase4_train.py` runs only on the authorized host executor, preserving float32 candidate weights and bounded optimizer/RNG resume slots.
`phase4.py` pins source, original cached checkpoint, privacy terms, phase-3 frozen baseline and train/validation hashes before execution.
No runtime, assigned model, seat identity, outcome, family ID or gold enters the metadata prefix.
All private paths below must be supplied explicitly.

```sh
python phase4.py prepare --base <phase4-data-base> --checkpoint <original-base-checkpoint> --baseline <phase3-build> --privacy-terms <private-terms-file> --output <new-phase4-build>
python phase4.py train --output <phase4-build> --lr 1e-5 --metadata on --device mps
python phase4.py train --output <phase4-build> --lr 1e-5 --metadata off --device mps
python phase4.py train --output <phase4-build> --lr 2e-5 --metadata on --device mps
python phase4.py train --output <phase4-build> --lr 2e-5 --metadata off --device mps
python phase4.py predict --output <phase4-build> --device mps
python phase4.py packets --output <phase4-build>
python phase4.py collect --output <phase4-build>
python phase4.py select --output <phase4-build>
python phase4.py freeze --output <phase4-build>
```

The builder hands GPU training and tool-free strong-model collection to the registered host executor with the request hash and exact commands.
The complete grid is required; incomplete trajectories cannot qualify.
Only epochs three and five are eligible, and predictions are made after reloading those saved artifacts.
The frozen phase-3 zero-shot router is a comparison row, never an extra selection candidate.
Selected-result intervals and nested family-selection estimates condition on the trained candidates.
After source and artifacts freeze, only the independent validator runs:

```sh
python phase4.py evaluate --input <validator-cohort> --freeze <phase4-build>/frozen-router.json --destination <new-validator-output> --device mps
```

That call verifies frozen identities and the validation-prediction device, rejects training/validation overlap and completed or unrelated output, and collects fresh holdout cascade answers in the new directory.
It never reads prior holdout reports or caches.
A failed cascade can resume in that same destination with matching input/freeze hashes, reusing byte-identical saved probabilities/features and filling only missing cascade keys.
A completed evaluation cannot repeat.
No command changes the roster or enables advisory routing.

Phase-4 learned-candidate cascades use `laya_phase4_cascade.py` and the verbatim, hash-locked `PHASE4-RUBRIC.md`.
The shared transport still uses one named tool-free gpt-6.1-sol/high call per brief.
Learned-candidate validation starts a fresh `cascade.jsonl` with the new prompt identity.
The comparison baseline keeps its phase-3 prompt and a separate `baseline-cascade.jsonl`; validation may reuse that frozen validation cache.
Holdout calls for both prompt paths are fresh and stored separately inside the same resumable evaluation directory.
Reports include non-gating Opus-only and per-target agreement sensitivity, raw-versus-cascade scores, and final metric confusions partitioned by each decision's own cascade membership.
