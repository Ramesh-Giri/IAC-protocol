# Phase 4: full encoder and three binary heads

This entire search is registered before fitting or reading phase-4 labels.
Only the data owner's DONE authorizes train/validation use.
The builder never reads any sealed directory.
The independent validator opens its frozen unseen-family cohort once.
No script activates routing, edits the roster, merges or pushes.

## Fixed search

Exactly eight learned candidates: encoder learning rate {0.00001, 0.00002} x completed training epochs {3, 5} x metadata {on, off}, in that order.
For each learning-rate/metadata pair one five-epoch trajectory supplies its epoch-three and epoch-five checkpoints, with no intermediate checkpoint eligible for selection.
A ninth, comparison-only baseline is the phase-3 frozen zero-shot router: base Laya security/strength questions, confidence 0.75 cascade, existing learned host head, unchanged floor.
That baseline is never eligible to win selection and adds no tuned hyperparameters.
No partial epoch, early stopping, threshold tuning, extra restart, optimizer variation or temperature fitting is eligible.
Interrupted runs resume only from a saved complete epoch with optimizer and RNG state, never select partial results.
An incomplete grid cannot qualify or silently become a smaller search.

Load only the original cached base Laya encoder, never prior fitted checkpoints.
Discard its original decision module for learned candidates and attach three independently initialized linear two-logit heads to the attention-masked mean-pooled shared encoder representation.
Update all encoder parameters and all three heads with AdamW, encoder learning rate as above, head learning rate 0.0003, weight decay 0.01, gradient norm cap 1, seed 20261208, float32, 512 tokens, microbatch 2, accumulation 8, and no scheduler.
No encoder layers are frozen and no dropout setting is changed.
Initialize each learning-rate/metadata trajectory independently from the same base and seed.
Save float32 encoder/head weights for candidate epochs three and five.
Use two alternating full optimizer/RNG resume slots per trajectory, keeping the last complete epoch safe while writing the next.
Keep a hash receipt for each completed epoch; older resume-slot hashes are historical once that slot is reused.
This bounded storage replaces retaining twenty full optimizer snapshots, which exceeds available disk, without changing any fitted candidate.
Report the actual encoder parameter change and gradient/update evidence.
Predictions used for selection must come from the saved artifact after reload.
MPS is executed only by the registered host executor; no sandbox workaround.

Train security and host heads on every real training row.
Train strength only on non-security gold rows, with strong versus cheap labels.
For each head, each class has total loss weight 0.5, divided equally among represented families within that class, then rows in the family/class cell.
The minibatch loss is the sum of three weighted losses, normalized using the fixed whole-training-cohort weights, not each minibatch's class proportions.
There is no synthetic data or training on validation labels.

## Inputs and cascade

Text uses the existing privacy sanitizer and first-brief contract.
Metadata-on prepends a compact prefix with only project, repository basenames and file extensions explicitly mentioned in the brief.
Only the allowlisted project field is read from metadata; seat names, runtime, assigned models, outcomes, family/task IDs, labels, labeller rationales and future evidence are forbidden inputs.
Repo names and extensions are extracted from sanitized brief text, not filesystem inspection.
Values are bounded and privacy-sanitized, with absent values represented as unknown.
The prefix uses at most 320 characters and brief text follows it under the same 512-token truncation.
Metadata-off uses text only, with no hidden metadata channel.
Report this input contract's difference from the description-only live launcher; no live capability is established.

Each binary probability has decision threshold 0.5.
The fixed shared confidence threshold is 0.75 for all three learned heads, with no threshold search.
A decision with max(p, 1-p) below 0.75 uses the existing one-brief gpt-6.1-sol/high cascade output: tier for security and strength, independent host_tools_required for host.
Only uncertain decisions are replaced; one call can serve multiple decisions.
A cascade security-critical tier counts as strong for strength.
The floor short-circuits the security cascade need only.
The cascade sees sanitized text only, never metadata, gold, learned probabilities or family IDs.
Missing/failed required cascade output makes the run unqualified.
The baseline follows its own frozen phase-3 semantics, including no host cascade.
The floor source SHA-256 a9c1f6d3 must match in full against the predecessor; no floor patterns or model map are modified.

## Selection, uncertainty and frozen evaluation

Final tier is security-critical if the security head/cascade OR the unchanged floor fires, otherwise strong if the strength head/cascade fires, otherwise routine.
Host is always independent and scored on the emitted flag.
The transparent phase-3 host rule is reported separately and cannot override the learned flag.
Security recall >=0.95 and precision >=0.60, non-security-gold cheap-versus-strong balanced accuracy >=0.75, emitted host recall >=0.90 are all required.
Security-critical false promotions count as expensive for strength balanced accuracy.
Both classes must have support for each judgment; undefined scores cannot qualify.

Select among the eight learned candidates only.
Rank passing candidates first, then security recall, security precision, strength balanced accuracy, host recall, host precision, lower cascade fraction, declaration order.
If none pass, first rank by the minimum ratio to the four bars, then the same tie-break; report validation NO-GO.
Report every candidate and the frozen baseline, supports/confusions, raw heads, floor-on and floor-off.
Report selected fixed-choice family-bootstrap 95% percentile intervals (2000 samples, seed 20261208).
Report nested selection (500 family-bootstrap selection samples, select again in-bag and score out-of-bag), conditioning on the trained candidates and fixed training data, without claiming refit uncertainty.
Report valid replication counts and selection frequencies.

Before holdout, commit source and mail lead and validator the exact selected candidate, source/data/checkpoint/cache/baseline hashes and exact evaluation command.
Evaluation verifies those identities, refuses a completed or unrelated output directory, rejects overlap with train/validation families and IDs, and only the validator runs it once.
The validator controls prior-seen-family and near-copy exclusions and sensitivity cohorts without weakening bars.
No result allows holdout tuning or advisory activation by the builder.

## Pre-fit audit amendments

The lead accepted V4-1 before fitting: runtime is excluded because it may encode historical routing output.
The search remains exactly eight candidates.
V4-2 confirms the host bar scores the emitted post-cascade flag; raw host head and rule remain reported.
V4-3 requires fresh holdout cascade calls inside the validator's new output directory, without reading any phase-3 holdout outputs.
Only blind validation caches may be reused by full model/prompt/contract identity.
The validator reports non-sol-labeller sensitivity without changing the bars.

## Pre-fit evaluator audit corrections

P4-A permits resuming only an unfinished evaluation in its original destination, with identical input/freeze/device identity.
Persist and hash learned probabilities, baseline features and baseline probabilities before cascade collection.
A resumed cascade fills missing keys only and never re-predicts or replaces a successful answer.
A completed report cannot be repeated, and no new destination is a retry.
P4-B freezes the validation-prediction device and refuses a different evaluation device.
No alternate-device parity exception is implemented in this phase.
These changes preserve the one fixed cohort and search and are committed before fitting.

## Fixed rubric-bound cascade amendment before fitting

The lead requires the phase-4 cascade prompt to include the verbatim phase-4 labelling rubric, without any labelled validation or holdout example.
Tracked PHASE4-RUBRIC.md is byte-identical to that rubric, SHA-256 52757a4b1eafaba4f120af7d2027f6e01afd5a9a1be0f8f7a48f931b5d48c37a.
The model remains gpt-6.1-sol/high, one brief per call, tools disabled and the confidence threshold stays 0.75.
Learned candidates use fresh validation calls with the new full-prompt identity.
The frozen phase-3 baseline keeps its original prompt and separate validation cache.
Both holdout prompt paths collect fresh answers, in separate files within the same single evaluation run.
The search stays exactly eight learned candidates.

Non-sol sensitivity uses labels_a_opus for all three targets on the whole cohort, with Opus security determining Opus-only strength eligibility.
The agreed subset is per-target agreement between labels_a_opus and labels_b_sol; agreed-strength uses the primary non-security gold eligibility.
Do not filter by label_source or use sensitivity results to select a candidate.
Report floor-on and floor-off raw-head versus post-cascade scores, the final metric confusions split by each decision's own cascade membership, and per-decision cascade fractions.
The independent validator also recomputes these holdout diagnostics with its own scorer.
All sensitivity and attribution diagnostics are non-gating.

## Fixed activation-checkpointing amendment before the qualified run

The first uncheckpointed attempt used private output phase4/build-fit-1208 with request SHA-256 28ca6489a55222579ec8bfe4b327dd6900db1a3b52f9f9abf794224f06705cfc.
It was stopped under severe memory paging on the sixteen-GiB host before its first twenty-five-update log and before any completed epoch, checkpoint, validation prediction or cascade call.
Preserve its request, provenance and logs; never resume, score or select any output from it.
The lead approved one compute-only correction: encoder activation checkpointing with use_reentrant=False and preserve_rng_state=True, preserving dropout replay.
All eight candidates, float32, microbatch two, accumulation eight, seeds, sample order, optimizer, weights, source/data/floor/scoring contracts stay fixed.
A tiny encoder test with dropout enabled must show matching losses and gradients within float tolerance, and the independent validator reviews before the fresh run.
Use a fresh output and request for the checkpointed trajectories; only their epoch-three/five artifacts may enter the frozen grid.
No AMP, optimizer replacement or further memory change is authorized by this amendment.
