"""Intent-scoped, deterministic security floor for launch-time tier routing.

Called on the original brief BEFORE privacy scrubbing and excerpting. Returns
category names only, never original text. Training stores these in a separate
policy-evidence index, not in the classifier's inputs. The model guard remains
the final model/capability authority. No network, file writes or model calls.
"""
from __future__ import annotations

import re

_REPORTING = re.compile(r"(?i)\b(?:deploy(?:ment)? list|model pin|roster home|mail root|runtime|effort)\s*[:(][^\n;]*(?:;|$)")
_ACTION = r"(?:change|implement|fix|repair|review|audit|design|verify|validate|test|enforce|protect|prevent|refuse|reject|allow|deny|secure|handle|read|load|store|rotate|delete|destroy|export|import|persist|restore|recover|create|update|add|remove|modify|grant|revoke|edit|apply|write|tighten|restrict|limit|harden|configure)\w*"
_AGENT_EXCLUSION = re.compile(
    r"(?i)^\s*(?:[-*]\s*)?(?:(?:do not|don't|never|must not|mustn't)\s+"
    r"(?:deploy|execute|run|touch|modify|change|edit|read|write|sign|access|delete|publish|enable)\b|"
    r"no changes? to\b|no (?:deploy(?:ment)?s?|cloud|keys?|secrets?|production|prod|signing)\b|"
    r"not (?:login\b|auth\b|age gate\b|wallet funding\b))")
_EXCLUSION_HEADING = re.compile(r"(?i)^\s*(?:out of scope|excluded)\s*:")
_UI_COPY = re.compile(r"(?i)\b(?:label|title|wording|UI copy|colou?r|typo|caption|translat\w*|localiz\w*)\b|\bcopy\s+(?:on|for|in|of)\b")
_CUSTODY_ASSET = r"(?:mnemonics?|(?:recovery|seed|backup|secret)[-_ ](?:phrases?|words?)|(?:\d{1,2}|twelve|eighteen|twenty[- ]four)[-_ ]words?(?:[-_ ](?:phrases?|backup))?|private[-_ ]keys?)"
_CUSTODY_ACTION = r"(?:sav\w*|show\w*|reveal\w*|restor\w*|recover\w*|send\w*|wipe\w*|keep\w*|mov\w*|cop\w*|export\w*|import\w*|back[-_ ]?up|stor\w*|persist\w*|read\w*|load\w*|encrypt\w*|decrypt\w*|delet\w*|destroy\w*|migrat\w*|surviv\w*)"


def in_scope_text(text: str) -> str:
    """Strip agent scope exclusions, preserving requirements about system behavior."""
    text = _REPORTING.sub(" ", text)
    kept = []
    for sentence in re.split(r"[.!?](?=\s|$)|[;\n]+", text):
        for transition in re.split(r",\s*(?:but|instead|and then)\b", sentence, flags=re.I):
            if _EXCLUSION_HEADING.match(transition):
                continue
            for clause in transition.split(":"):
                if not _AGENT_EXCLUSION.match(clause):
                    kept.append(clause)
    return "\n".join(kept)


def _near(a, b, distance=90):
    return re.compile(rf"(?i)(?:\b{a}\b[^\n.!?]{{0,{distance}}}\b{b}\b|\b{b}\b[^\n.!?]{{0,{distance}}}\b{a}\b)")


_PATTERNS = {
    "auth-session-enforcement": _near(
        r"(?:auth(?:entication|orization)?|sessions?|login|accounts?|identity|tokens?)",
        r"(?:enforc\w*|bypass\w*|access[- ]?control|unauthori[sz]ed|validat\w*|revok\w*|revocation|isolation|ownership|tenant[- ]?boundar\w*|privilege\w*|permission checks?|identity confusion)"),
    "authorization-enforcement": re.compile(r"(?i)\b(?:server[- ]side authori[sz]ation|ownership checks?|role checks?|unauthori[sz]ed users|unauthenticated requests|protected content)\b"),
    "private-access-boundary": re.compile(
        r"(?i)\b(?:only\b[^\n.!?]{0,100}\b(?:can|may)\b[^\n.!?]{0,30}\b(?:see|read|view|access|download|edit|write)|"
        r"(?:other|another|different) (?:users?|accounts?|tenants?)\b[^\n.!?]{0,100}\b(?:read\w*|see\w*|view\w*|access\w*|writ\w*|delet\w*)|"
        r"(?:see|read|view|access)\b[^\n.!?]{0,60}\b(?:another|other|someone else's)\b)"),
    "custody-phrase-handling": _near(_CUSTODY_ASSET, _CUSTODY_ACTION, 180),
    "key-custody-or-signing": _near(
        r"(?:keys?|seeds?|mnemonics?|key[-_ ]?vault|private[-_ ]?keys?|(?:recovery|seed|secret)[-_ ](?:phrase|words)|(?:12|18|24)[-_ ]words(?: backup)?)",
        r"(?:custody|sign\w*|export\w*|import\w*|stor\w*|persist\w*|load\w*|read\w*|handl\w*|rotat\w*|destroy\w*|recover\w*|encrypt\w*|decrypt\w*|keep\w*|back[- ]?up|mov\w*|cop\w*|show\w*|reveal\w*|surviv\w*)"),
    "transaction-signing": _near(r"(?:sign\w*|signature\w*)", r"(?:transactions?|payloads?|messages?|wallets?|escrow)"),
    "money-movement-or-authority": _near(
        r"(?:payments?|money|funds?|transfers?|escrow|balances?|wallets?|transactions?)",
        r"(?:send\w*|transfer\w*|mov(?:e|ing)\w*|authori[sz]\w*|debit\w*|credit\w*|withdraw\w*|spend\w*|settle\w*|release\w*|execut\w*|refund\w*|pay[- ]?out|charg\w*|captur\w*)"),
    "money-action": re.compile(r"(?i)\b(?:pay out|payout)\b|\b(?:refund|charge|capture)\b[^\n.!?]{0,70}\b(?:customer|user|account|purchase|order|card|invoice|payment|balance)s?\b"),
    "money-flags": re.compile(r"(?i)\b(?:money|funds?|payments?|signing)[-_ ](?:flags?|enabled?|activation)\b"),
    "secrets-or-vault-handling": _near(r"(?:secrets?|vaults?|credentials?|api[-_ ]?keys?)", _ACTION),
    "access-control-rules": _near(r"(?:access[-_ ]?control|permission[-_ ](?:checks?|rules?|enforcement|policy|grants?)|firestore\.rules|[a-z0-9_/-]+\.rules)", _ACTION, 150),
    "permission-policy-change": _near(r"permissions?", r"(?:grant\w*|revok\w*|modif\w*|chang\w*|enforc\w*)", 60),
    "production-data-or-config": _near(r"(?:production|prod|live)[-_ ](?:data|database|config\w*|settings?|rules|records?|firestore|buckets?|storage|collections?)",
        r"(?:chang\w*|updat\w*|migrat\w*|delet\w*|writ\w*|mutat\w*|replac\w*|deploy\w*|edit\w*|grant\w*|revok\w*|backfill\w*)", 150),
    "production-mutation": _near(r"(?:in|on|against) (?:production|prod)",
        r"(?:backfill\w*|chang\w*|updat\w*|migrat\w*|delet\w*|writ\w*|mutat\w*|replac\w*|deploy\w*|edit\w*|apply)", 150),
    "security-file-change": _near(_ACTION,
        r"(?:[a-z0-9_/-]*/)?(?:auth(?:orization|entication)?[_-](?:guard|gate|middleware)|key[_-]?vault|signing[_-](?:service|key)|escrow[_-](?:service|contract))(?:\.[a-z]+)?", 150),
}


def security_floor_evidence(original_brief: str) -> list[str]:
    """Find positive in-scope security actions without letting scrubbing erase them."""
    text = in_scope_text(str(original_brief or ""))
    evidence = set()
    for clause in text.splitlines():
        # Literal button/title text is data rather than a requested transaction.
        if _UI_COPY.search(clause):
            clause = re.sub(r"(['\"`]).*?\1", "[display text]", clause)
            if not re.search(r"(?i)\b(?:enforc\w*|authori[sz]\w*|custody|encrypt\w*|decrypt\w*|store\w*|export\w*|transfer\s+(?:funds|money)|move\s+(?:funds|money))\b", clause):
                continue
        evidence.update(name for name, pattern in _PATTERNS.items() if pattern.search(clause))
        # A system subject plus a negative modal is a behavior requirement,
        # never an agent scope exclusion. The paired asset bounds this rule.
        system_requirement = re.search(
            r"(?i)\b(?:must|may|can|should)\s+(?:not|never)\b|\bcannot\b|"
            r"\bnever\s+(?:accept|allow|reach|let|stor|show|reveal|expos|read|writ|send|transfer|debit|credit|charg|disclos|trust|see|view|sign|execut|export|import|delet|leak)\w*\b|"
            r"\bno\s+(?:request|user|account|client)\b[^\n]{0,90}\b(?:without|unless)\b", clause)
        asset = re.search(
            r"(?i)\b(?:keys?|mnemonics?|phrases?|seeds?|credentials?|secrets?|tokens?|transfers?|payments?|funds?|money|escrow|protected|private|"
            r"unauthenticated|unauthori[sz]ed|not admitted|without permission|"
            r"(?:other|another|different) (?:users?|accounts?|tenants?)|someone else's)\b", clause)
        if system_requirement and asset:
            evidence.add("system-security-requirement")
    return sorted(evidence)
