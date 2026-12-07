# Lessons: can a classifier pick the model for a task?

Generic method lessons from an offline study of zero-shot task-kind classification for model routing.
Measurements, datasets, labels and scripts are private and stay in ignored `local/laya/`.
This is context only: it does not authorize routing, and the roster and the [model-policy guard](../modelpick/DESIGN.md) still decide.

## Before training anything

- Compare against the constant "always the most common model", and against a perfect kind classifier with the best fixed policy.
  If those two are close, a better classifier cannot help.
- Score end to end (predicted kind, then policy, then model) leave-one-out, with an uncertainty interval.
  Kind accuracy alone can look good while the routing gain is zero.
- A historical model choice is not a correct answer.
  It can mostly reflect the budget available that day, so split by time and record headroom.
  Prefer outcome labels: rework, stall, prompt block, cost, time to done.
- Check leakage: task descriptions can name the runtime that was chosen.
- Labels made with keyword rules are keyword-solvable, so agreement with them is not accuracy.

## If a classifier is used

- Predict the kind or tier of work, not a model ID; model line-ups change faster than checkpoints.
- Capability needs (host tools), author/reviewer separation and headroom are policy inputs, not things to infer from task text.
- A classifier may add a restriction, never remove one; deterministic patterns stay primary for security work.
- Test choice order: reversing the options can move results materially.
- On low confidence, error or timeout, keep the roster value.
- Start in shadow mode and log the suggestion beside the actual choice.
