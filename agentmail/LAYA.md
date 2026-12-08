# Launch advice and outcome evidence

Laya provides optional security advice at launch. Every seat keeps its approved
roster model, runtime, permissions and launch gates in every mode. Strength and
host predictions are recorded for research and do not enter launch decisions or
the model guard.

Set `laya_mode` in the existing ignored `local/model-policy.json`, preserving any
other site policy keys. `IAC_MODEL_POLICY` can select another private policy file.

```json
{"laya_mode": "advisory"}
```

- `off`: skip inference and record a disabled launch entry.
- `shadow` (default): compute and record evidence silently.
- `advisory`: also print and mail the task lead one line when an available frozen
  security decision is true:

```text
Laya: likely security-critical - consider the strongest model (advice only)
```

The startup mail follows the incoming task thread when available and requires no
reply. A startup failure mail includes the same advice when applicable. There is
no active routing mode. A legacy `active` policy setting is invalid; update that
private setting to `shadow`, `advisory`, or `off`.

Inference runs only for actual launch attempts, after the existing launch gates.
Dry runs do not compute, log or send advice. The disposable inference process
group has a 20 second budget per seat, including cold loading and any provider
call. On timeout the launcher kills the group, records `laya unavailable`, and
continues with the roster command. Missing files, invalid identities, unavailable
devices, failed providers and malformed responses also leave launches unchanged.
Logging and advisory mail delivery are best effort.

## Private artifacts

`LAYA_DATA_DIR` selects the private Laya directory; the default is ignored
`local/laya`. This directory holds the model environment, frozen artifacts and
launch evidence. The worker first tries `.venv/bin/python` there, then
`local/.venv/bin/python`, then the launcher's Python. No dependencies or model
files are downloaded at launch.

The worker requires the validated phase-4 freeze at
`phase4/build-checkpointed-1208/frozen-router.json`, with SHA256
`459120b1952c02bf087e484019e4d5105048f686815e31d2958aa2e6ca27686e`.
It verifies the selected epoch-3, metadata-off checkpoint, the base checkpoint,
runtime source identities and private sanitizer terms. Prediction uses the frozen
MPS device. The deterministic security floor remains locked to SHA256
`a9c1f6d3c8ff8ce7c8b38dae0fa100d91f100df01c76377f5f5c5c8cb803ac58`.
Only runtime dependencies and the chosen checkpoint are needed; inference does
not open training, validation or holdout rows, or use a model-tier mapping.

All three heads retain the fixed 0.75 confidence rule. Uncertain decisions use
the same hash-locked phase-4 rubric and tool-free `gpt-6.1-sol` cascade at high
effort. The provider CLI must already be available. Missing or failed cascade
calls record unavailability, retaining any computed heads for observation and
emitting no advice. No heuristic substitute becomes an available decision.

## Outcome snapshots

`launches.jsonl` in the private Laya directory contains one entry per attempted
launch, including off and unavailable entries: UTC timestamp, launch ID, seat,
task ID, SHA256 of the original brief, roster model/runtime, head answers and
probabilities/confidences, cascade answer if available, floor hit, mode, status,
reason code and latency. The brief and provider diagnostics are never written.
New logs are created with mode 0600. No Laya output is written to tracked files.

After seats close, create or refresh the private outcome snapshot:

```sh
agentmail/bin/laya-outcomes -d <mail-root> --data-dir <private-laya-directory>
```

The joiner writes `outcomes.jsonl`, matching `events.jsonl` close records by both
seat and task ID. Every launch remains in the snapshot, with null outcomes for
pending or legacy launches. Repeated launches for the same task share its eventual
close outcome. The source logs and roster are never modified.

| Seat-close outcome | Training outcome |
| --- | --- |
| `merged` | `integrated` |
| `merged_then_reworked` | `rework` |
| `failed` | `failed` |
| `not_integrated`, `abandoned`, `superseded` | `not_integrated` |

The original close outcome and event ID remain attached so this mapping is
auditable. The joiner is an explicit local operation; it schedules no training or
activation.
