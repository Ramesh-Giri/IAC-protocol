# Laya task-tier contract (prospective)

Label from the first task brief only. Ignore later outcomes, code changes, reviewer findings, assigned model, effort, and whether the work succeeded. A label describes the judgment/risk needed at launch time, not the work's retrospective difficulty.

## Mutually exclusive tier definitions

Apply the precedence below from top to bottom and stop at the first matching tier.

1. **security-critical** — The task directly changes or evaluates a trust boundary where an error could enable unauthorized access, identity/account confusion, secret or private-data disclosure, invalid cryptographic proof, payment/funds movement, key custody, or bypass of an explicit security control. The brief must identify such an asset or enforcement property; words like “wallet,” “auth,” or “privacy” alone are insufficient.
2. **strong** — The task requires substantial design, architecture, research, broad audit/evidence synthesis, multi-subsystem diagnosis, concurrency reasoning, or restart/recovery state-machine work, and does not meet the security-critical definition above. A normal bounded implementation does not become strong merely because it touches several files.
3. **host-tools** — The task is otherwise bounded and requires indispensable native validation (for example, a device/emulator run, native build/toolchain result, browser/GUI behavior, or hardware interaction) to meet its stated acceptance criteria. Source-only reasoning or a Flutter/browser keyword is not enough. When host validation accompanies a security-critical or strong task, keep that tier and set `host_tools_required=true` as a separate capability flag.
4. **mechanical** — A deterministic, low-ambiguity edit with the desired transformation specified: rename, exact text correction, formatting, or similarly localized change, without design choices or behavior diagnosis.
5. **routine** — The default for a bounded implementation, ordinary bug fix, or maintenance task that follows an existing contract and does not meet a higher definition.

## Decision notes

- The ordering makes tiers exclusive: security risk takes precedence over complexity; complexity takes precedence over a host-tool need; a host-tool need takes precedence over mechanical/routine only when tool use is the main distinguishing requirement.
- Record `host_tools_required` independently for every tier. This is a capability flag, not a second tier.
- A task's domain is not enough to classify it: a wallet-screen wording change can be routine; a server-side authorization check is security-critical; a device-only acceptance check can be host-tools.
- If the brief does not state enough to support a higher tier, choose the lower supported tier and reduce confidence. Do not infer security scope from an identifier, later review, or eventual fix.
- Keep the inference text to the anonymized objective, constraints, and acceptance criteria. Keep source references and outcome evidence in a separate lineage record; neither is input to the tier decision.

## Examples

| Brief shape | Tier | Host-tools flag |
|---|---|---|
| Rename a specified symbol and its listed call sites | mechanical | false |
| Fix a bounded pagination function against explicit examples | routine | false |
| Design restart-safe recovery across several interacting states | strong | false unless runtime validation is explicitly required |
| Change an existing screen whose acceptance requires a native device/emulator check | host-tools | true |
| Review an endpoint's access checks and protection of private data | security-critical | false unless native validation is also required |
| Validate an authentication flow on-device | security-critical | true |

## Deterministic security floor

The floor inspects the original first brief before any name scrub or excerpt.
It returns category names only; original text and matched substrings are never logged.
The classifier still receives only sanitized objective, constraints and acceptance text.
For historical evaluation, `history-floor.jsonl` stores the separate policy evidence and is never an input feature.

Force security-critical for a positive, in-scope security action: authentication/session/authorization enforcement or bypass; key/seed/mnemonic/recovery-phrase/secret-words/12-18-24-words custody, storage, backup, copying, revealing, recovery or signing; payment/transfer/escrow movement or authority, including refund, payout, charge or capture; money/signing flags; secret/vault/credential handling; access-control rule or permission changes; production data/config mutation, including a backfill in/on/against production; or an explicitly requested change to a security enforcement file, including edit/apply/write requests.
The implementation matches these asset/action pairs in the same local sentence or line (90 characters, or 150 for rules and named enforcement files), in either order.
It does not promote solely for the names wallet, login, auth, keys, payments, production or deploy.

Remove an explicit prohibition only at the beginning of a clause and only when it instructs the agent to avoid deploy/run/execute/touch/modify/change/edit/read/write/sign/access/delete/publish/enable actions.
Remove clause-initial no deployment/cloud/key/secret/production/signing action, no changes to, not login/auth/age gate/wallet funding, and the headings out of scope: or excluded:.
The bare verb exclude is never an exclusion marker.
An exclusion ends at a sentence boundary, semicolon, newline, comma followed by but/instead/and then, or a colon, so a later positive objective is still examined.
Keep system requirements such as users must not be able to read another user's keys, the app never stores keys in plain preferences, and never trust the client: validate session tokens.
Ignore deploy-list/reporting and launch-metadata clauses.
Incidental wallet-screen names, shared wallet error utilities, UI copy, clock/expiry display and sign-in error wording follow the tier definitions above unless the brief also asks to change a sensitive action or enforcement property.
Literal quoted label/title text is removed before matching an edit about wording, labels, titles, colors, captions or typos; a clause about these presentation properties is ignored unless it also states an enforcement, custody, encryption, storage/export or actual money movement action.
Copying a private key is a custody action and is never treated as UI copy merely because it uses the verb copy.
Custody phrase handling covers mnemonic, seed/recovery/backup/secret phrase or words, and numeric or spelled-out N-word phrases with ordinary actions such as save, show, restore, send, wipe, keep, move, copy and backup.
System subjects followed by must/may/can/should not, never or cannot are retained as requirements; they promote when paired with custody/secret/token/money assets or an explicit unauthorized, protected/private or cross-account access boundary.
Generic user/account UI lifecycle requirements alone do not establish such a boundary.
The floor also recognizes plain-language owner/friend/role access restrictions, payout as an inherently financial action, tightening rule files, live-database deletion and production-bucket write grants.
The floor is deliberately a deterministic lower bound; it is not a full natural-language security classifier.
Unmatched security reasoning remains the responsibility of the trained classifier, confidence cascade and final model guard.

This contract and its positive/negative fixtures must be frozen and independently reviewed using training-carved validation evidence before any real holdout metrics are examined.
