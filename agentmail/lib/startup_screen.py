"""Classify the current Claude Code or Codex tmux startup screen."""

import re


# A complete 0.177 composer is sufficient evidence on its own. Never paste
# another copy of the argv prompt into a seat that may already have finished.
_CODEX_MODEL = (r"GPT-\d+(?:\.\d+)*(?:[- ][A-Za-z0-9]+)* (?:low|medium|high|xhigh|max)(?: fast)? · "
                r"(?:~|/)[^·]*(?: · (?P<title>.+))?")
_CODEX_WARNINGS = r"(?:\s+⚠ [1-9]\d* warnings? · f2 to view)?"
_STARTUP_BLOCKER = re.compile(
    r"folder access|trust\s+this\s+folder|trust and continue|trust all|"
    r"adding a new directory|yes, i trust this folder|do you trust the files in this folder|"
    r"hooks?\s+(?:need|pending|review|require)|review hooks|hooks?.*review required|"
    r"sign in (?:to|with)|not logged in|login (?:failed|required|error)|failed to log in|codex login|"
    r"authentication (?:failed|required|error)|unauthorized|"
    r"panicked at|segmentation fault|fatal error|codex (?:crashed|exited)|agentmail-run:|^error:|^panic:",
    re.IGNORECASE | re.MULTILINE,
)


# Known idle suffixes only; a glyph by itself never proves input readiness.
_IDLE_SCREENS = {
    "claude-code": (r"─{3,}", r"❯(?: (?P<text>.*))?", r"─{3,}", r"\? for shortcuts"),
    "codex-cli": (r"›(?: (?P<text>.*))?", r"\? for shortcuts"),
    "codex-agents": (r"›(?: (?P<text>.*))?", _CODEX_MODEL,
                     r"← for agents(?: · \? for shortcuts)?" + _CODEX_WARNINGS),
    "codex-modern": (r"› (?P<text>.+)", _CODEX_MODEL, r"\? for shortcuts" + _CODEX_WARNINGS),
}
_STARTUP_TIPS = {
    "└ Tip: Press ⌃t to open the full transcript.",
    "└ Tip: When goals are enabled, use /goal to set or inspect the objective for a long-running task.",
}
_CLAUDE_COMPOSER = re.compile(r"❯(?:\s(?P<text>.*))?")
_CLAUDE_TOP_RULE = re.compile(r"─{3,}(?:\s+\S[^─]*?\s+─+)?\s*")
_CLAUDE_CONTROLS = re.compile(
    r"^(?:[⏵›>]+\s*)?(?:auto mode on|accept edits on|plan mode on|"
    r"\? for shortcuts|esc to interrupt)(?=$|\s)", re.I
)
_CLAUDE_SPINNER = re.compile(r"[✻✽✶✳✢✷✸✹✺·]\s+\w[\w '-]*…(?:\s*\(.*)?")
_CLAUDE_INTERRUPT = re.compile(r"(?:^|\s)esc to interrupt(?:$|\s)", re.I)
_CLAUDE_CACHE_STATUS = re.compile(r"●\s+cache\b.*\bread\b", re.I)


def startup_blocked(lines: list[str]) -> bool:
    return bool(_STARTUP_BLOCKER.search("\n".join(line for line in lines if not line.startswith("GPT-"))))


def _claude_startup_state(lines: list[str], prompt: str | None) -> str | None:
    # Claude's site-configured status line can wrap under the composer controls.
    # Require a complete composer before interpreting a spinner or footer.
    for i in range(len(lines) - 3, max(-1, len(lines) - 10), -1):
        if not (_CLAUDE_TOP_RULE.fullmatch(lines[i]) and re.fullmatch(r"─{3,}\s*", lines[i + 2])):
            continue
        composer = _CLAUDE_COMPOSER.fullmatch(lines[i + 1])
        if not composer:
            continue
        above, footer = lines[:i], lines[i + 3:]
        controls = [line for line in footer if _CLAUDE_CONTROLS.match(line)]
        if above and _CLAUDE_CACHE_STATUS.match(above[-1]):
            above.pop()
        if above:
            if activity := _startup_activity(above[-1]):
                return activity
            if _CLAUDE_SPINNER.fullmatch(above[-1]):
                return "compacting" if "Compacting" in above[-1] else "working"
        if any(_CLAUDE_INTERRUPT.search(line) for line in controls):
            return "working"
        if not controls or [line.rstrip() for line in footer] == ["? for shortcuts"]:
            return None  # The legacy composer retains its guarded submission behavior.
        text = composer["text"] or ""
        if prompt is not None and text == prompt:
            return "pending"
        if not text.strip() or (text.startswith('Try "') and text.rstrip().endswith('"')):
            return "ready"
        return "unknown"
    return None


def _startup_activity(line: str) -> str | None:
    match = re.fullmatch(r"(?:esc to interrupt|to interrupt|"
                         r"(?P<label>[•✻✽✶✳✢*·]\s+[^()]+|Working|Compacting)\s*"
                         r"\([^()]*\besc to interrupt\))", line.strip())
    if match:
        label = (match["label"] or "").lstrip("•✻✽✶✳✢*· ").strip()
        return "compacting" if label.startswith("Compacting") else "working"
    return None


def startup_state(pane: str, prompt: str | None = None) -> str:
    """Classify the current bottom UI block, never activity words in history."""
    lines = [line.lstrip() for line in pane.splitlines() if line.strip()]
    if not lines:
        return "unknown"
    if startup_blocked(lines):
        return "blocked"
    if claude_state := _claude_startup_state(lines, prompt):
        return claude_state
    if activity := _startup_activity(lines[-1]):
        return activity
    for runtime, patterns in _IDLE_SCREENS.items():
        if len(lines) < len(patterns):
            continue
        matches = [re.fullmatch(pattern + r"\s*", line)
                   for pattern, line in zip(patterns, lines[-len(patterns):])]
        if all(matches):
            above = lines[:-len(patterns)]
            while above and above[-1] in _STARTUP_TIPS:
                above.pop()
            for index in range(len(above) - 1, -1, -1):
                activity = _startup_activity(above[index])
                if activity and all(line in _STARTUP_TIPS for line in above[index + 1:]):
                    return activity
            text = next(match.groupdict()["text"] for match in matches if "text" in match.groupdict())
            # Old titled layouts without the agents hint retain guarded boot resubmission.
            if runtime == "codex-agents" or (runtime == "codex-modern" and not matches[1]["title"]):
                if not text or text == "Ask Codex to do anything":
                    return "ready"
            # Only a complete turn-ending marker separates prior transcript from idle.
            if above and not re.fullmatch(r"Worked for \d+[hms](?: \d+[hms])*(?: • \d{1,2}:\d{2})?",
                                          above[-1].strip()):
                return "unknown"
            if prompt is not None and text == prompt:
                return "pending"
            if not text or (runtime == "codex-modern" and text == "Ask Codex to do anything"):
                return "idle"
            return "unknown"
    return "unknown"
