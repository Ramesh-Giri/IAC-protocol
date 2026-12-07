# Change report: startup guard

The startup guard was updated to classify supported terminal states from a fresh capture, preserve active work, and stop safely on unknown layouts. Boot submission requires a separate successful capture and an exact pending-prompt match before Enter.

The implementation retains the existing launch interfaces and bounded capture loops. The self-check covers captured activity, compacting, idle and unsupported layouts. No live application launch or infrastructure operation is authorized by this report.

Detailed environment-specific evidence is retained only in the ignored local archive `local/IAC-STARTUP-GUARD-1101.site.local.md` and is not part of the public toolkit.
