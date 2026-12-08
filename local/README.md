<!-- Explains the private site overlay; only this guidance and the generic websec example ship publicly. -->
# Local site configuration

Keep site inventory, instructions, findings and secrets in this ignored directory.
Only this README and `websec.local.example.json` are public examples.
Copy the example to `websec.local.json` and replace its placeholders before running the [web security checker](../agentmail/WEBSEC.md).
Never put real hostnames, mail addresses, credentials or private policy into the example.

Optional launch advice uses `laya_mode` in ignored `model-policy.json`:
`off`, `shadow` (default), or `advisory`. See [Laya launch advice](../agentmail/LAYA.md)
for the pinned private artifacts, timeout behavior and outcome joiner.
