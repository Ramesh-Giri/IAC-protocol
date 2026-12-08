# Phase 3: two binary judgments and one capability flag

This design is declared before fitting or reading the new train/validation cohort.
The builder must not open the sealed directory.
Only the independent validator evaluates the sealed cohort, once, after the source and selected artifacts are frozen by hash.
Existing roster choices and the site setting (default shadow) remain authoritative.

The security judgment is true exactly for gold security-critical briefs.
The complexity judgment is strong versus cheap (routine, mechanical or host-tools), evaluated and fitted only on non-security gold rows.
Host tools remain an independent boolean on every row, including security and strong briefs.
Final tier is security-critical if the binary judgment or the byte-locked existing security floor fires; otherwise strong or routine.
The unchanged model-tiers.json maps that tier to model suggestions.
No floor patterns are tuned in this phase.

## Declared search: 18 joint combinations at most

Use a shared predictor and shared confidence threshold for both binary judgments.
Predictors are zero-shot Laya, frozen encoder head with class-balanced loss and L2 0.01, and the same head with L2 0.1.
Each predictor is combined with thresholds 0, 0.75 and 0.9, for nine model/threshold choices.
Each of those has host mode rule or learned, yielding the following eighteen combinations:

| Predictor | Threshold | Host modes |
|---|---:|---|
| zero-shot | 0 | rule, learned |
| zero-shot | 0.75 | rule, learned |
| zero-shot | 0.9 | rule, learned |
| head L2 0.01 | 0 | rule, learned |
| head L2 0.01 | 0.75 | rule, learned |
| head L2 0.01 | 0.9 | rule, learned |
| head L2 0.1 | 0 | rule, learned |
| head L2 0.1 | 0.75 | rule, learned |
| head L2 0.1 | 0.9 | rule, learned |

The transparent, source-fixed host rule is mandatory if its validation recall is at least 0.9.
Only if it fails is the learned host head considered: L2 0.1, decision threshold 0.5, no cascade or additional search.
A split lacking positive or negative support for any required judgment cannot qualify; absent-class recall is undefined, never silently perfect.
No synthetic rows enter fitting or selection.
Encoder vectors use the existing frozen checkpoint, mean pooling and 512-token contract.
Features add the two-class log zero-shot probabilities divided by five and an intercept.
Heads use class-balanced full-batch softmax, zero initialization, deterministic Adam (600 steps, rate 0.03), with no penalty on the intercept.
Neither temperature tuning nor model-weight fine-tuning is performed.

For each decision independently, confidence is max(p_yes, p_no).
If confidence is below the declared shared threshold, use the same existing one-brief gpt-6.1-sol/high cascade contract and cache implementation.
One call may serve both decisions, but a high-confidence binary decision is not replaced.
A security-floor hit short-circuits only the security cascade need; it does not erase the host capability flag.
No cascade is called at threshold zero.
Cascade failure leaves the route unqualified and retains the roster model.

Select only among candidates using the mandated host mode.
Prefer candidates meeting all validation bars, then security recall, security precision, complexity balanced accuracy, host recall, host precision, lower cascade fraction and declaration order.
If none meets every bar, rank by the minimum ratio to the four required bars, then the same metrics; explicitly report validation NO-GO.
Bars are security recall >=0.95, security precision >=0.60, complexity balanced accuracy >=0.75, host recall >=0.90.
The sealed evaluation, not validation selection, decides advisory eligibility.

Report all candidates, supports, confusion counts, the floor-on and floor-off results, and raw head/zero-shot comparisons.
Report 2,000 family-bootstrap 95% percentile intervals for the selected validation result, conditioned on the trained models and selected choice.
Also report nested selection: 500 family-bootstrap selection samples, each redoing candidate and rule-versus-learned choice inside the resample and scoring only out-of-bag families.
This nested estimate conditions on the real training cohort; it measures validation-selection optimism, not uncertainty from refitting the encoder/head.
Use seed 20261208, omit undefined metrics from interval quantiles, disclose the number of valid replications, and never describe those intervals as a guarantee.

## Scoring pins agreed before fitting

Complexity balanced accuracy uses non-security GOLD rows and the FINAL tier: any security-critical promotion counts as strong (the expensive side), including a floor promotion of a cheap gold row.
Security precision and recall use the FINAL tier after binary judgment OR the unchanged floor; floor-on drives the verdict and floor-off is reported separately.
The holdout host bar scores the frozen route's emitted host flag even if validation selects the learned head; the transparent rule's recall is always reported separately and the frozen mail names the selected host mode explicitly.

## Fixed family weighting amendment before fitting

The lead explicitly directed family weighting after the data-owner handoff disclosed a large repeated training family.
This is one fixed training rule applied to every existing learned candidate, not another search dimension.
Each binary class has total loss weight 0.5.
Within each class, every represented family receives equal weight, shared equally among that family's rows of that class.
For the complexity head, family counts use only the non-security training subset as before.
All other candidates, thresholds, selection rules, bars and scoring pins remain as declared.
The implementation records class masses and the maximum family mass for every fitted decision.
