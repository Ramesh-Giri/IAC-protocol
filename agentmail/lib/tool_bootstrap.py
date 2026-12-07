"""Opt-in inventory and installer for the machine-global tools in templates/agent-tooling.md.

Default off (IAC_BOOTSTRAP_ENABLED=1), plan-only unless --install, never pipes a URL into a shell.
Not bin/iac-bootstrap, which clones the project checkouts.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


FLAG = "IAC_BOOTSTRAP_ENABLED"
PREREQUISITES = ("git", "gh", "node", "npm", "npx", "curl", "tar", "sh", "jq", "tmux")
PACKAGES = ("gh-axi", "gnhf", "tasks-axi", "quota-axi", "lavish-axi")
SKILLS = (("skill-creator", "anthropics/skills"),
          ("axi", "kunchenguid/axi"),
          ("no-mistakes", "kunchenguid/no-mistakes"))
INSTALLERS = {
    "no-mistakes": "https://raw.githubusercontent.com/kunchenguid/no-mistakes/main/docs/install.sh",
    "treehouse": "https://kunchenguid.github.io/treehouse/install.sh",
}


def inventory():
    """Inspect availability without network access, writes, or launching helpers.

    Only Node is executed, to check the documented lavish-axi prerequisite.
    PATH availability is not a claim about authentication or tool correctness.
    """
    rows = []
    for name in PREREQUISITES:
        available = shutil.which(name) is not None
        status = "present" if available else "missing"
        action = "" if available else "Install prerequisite with your system package manager"
        if name == "node" and available:
            try:
                result = subprocess.run(["node", "--version"], stdin=subprocess.DEVNULL,
                                        capture_output=True, text=True, timeout=5)
                major = int(result.stdout.strip().removeprefix("v").split(".")[0])
                if result.returncode or major < 22:
                    status, action = "incompatible", "Install Node >=22 (required by lavish-axi)"
            except (OSError, ValueError, subprocess.TimeoutExpired):
                status, action = "unknown", "Check node --version; Node >=22 is required"
        rows.append({"tool": name, "status": status, "action": action})
    for name in PACKAGES:
        available = shutil.which(name) is not None
        rows.append({"tool": name, "status": "present" if available else "missing",
                     "action": "" if available else f"npm install -g {name}"})
    for name, url in INSTALLERS.items():
        available = shutil.which(name) is not None
        # A user-owned folder: in shared /tmp another account could swap the reviewed file.
        script = f"~/.cache/iac-installers/iac-{name}-install.sh"
        command = (f'NO_MISTAKES_LINK_DIR="$HOME/.local/bin" sh {script}'
                   if name == "no-mistakes" else f"sh {script}")
        rows.append({"tool": name, "status": "present" if available else "missing",
                     "action": "" if available else
                     f"curl --create-dirs -fsSL {url} -o {script}; review {script}, then {command}"})
    for name, source in SKILLS:
        available = (Path.home() / ".agents" / "skills" / name / "SKILL.md").is_file()
        rows.append({"tool": f"skill:{name}", "status": "present" if available else "missing",
                     "action": "" if available else
                     f"npx -y skills add {source} --skill {name} -g -y"})
    return rows


def install_missing(rows, reviewed_installers=None):
    """Install missing helpers after checking prerequisites and reviewed scripts."""
    pending = {row["tool"] for row in rows if row["status"] != "present"}
    prerequisites = pending.intersection(PREREQUISITES)
    if prerequisites:
        raise RuntimeError("Install or repair prerequisites first: " + ", ".join(sorted(prerequisites)))

    scripts = {}
    for name in INSTALLERS:
        if name not in pending:
            continue
        if reviewed_installers is None:
            raise RuntimeError("Download and review the binary installers from the plan, then "
                               "pass --reviewed-installers DIR with --install")
        script = Path(reviewed_installers).expanduser().resolve() / f"iac-{name}-install.sh"
        if not script.is_file():
            raise RuntimeError(f"Missing reviewed installer: {script}")
        scripts[name] = script

    local_bin = Path.home() / ".local" / "bin"
    if scripts:
        path_dirs = [Path(p).resolve() for p in os.get_exec_path() if p]
        if local_bin.resolve() not in path_dirs:
            raise RuntimeError("Add ~/.local/bin to PATH before installing binary helpers")
        local_bin.mkdir(parents=True, exist_ok=True)

    commands = [(name, ["npm", "install", "-g", name])
                for name in PACKAGES if name in pending]
    commands.extend((name, ["sh", str(script)]) for name, script in scripts.items())
    commands.extend((f"skill:{name}", ["npx", "-y", "skills", "add", source,
                                     "--skill", name, "-g", "-y"])
                    for name, source in SKILLS if f"skill:{name}" in pending)
    if not commands:
        return
    env = {**os.environ, "NO_MISTAKES_LINK_DIR": str(local_bin), "CI": "1"}
    # Run outside the checkout, with dependency output kept out of structured stdout.
    with tempfile.TemporaryDirectory(prefix="iac-bootstrap-") as directory:
        for name, command in commands:
            print(f"Installing {name}...", file=sys.stderr)
            try:
                result = subprocess.run(command, cwd=directory, env=env,
                                        stdin=subprocess.DEVNULL, stdout=sys.stderr,
                                        stderr=sys.stderr, timeout=600)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise RuntimeError(f"Installation failed for {name}: {exc}") from exc
            if result.returncode:
                raise RuntimeError(f"Installation failed for {name} (exit {result.returncode})")


def report(install=False, reviewed_installers=None):
    # Keep the off path free of inventory probes, filesystem writes and subprocesses.
    if os.environ.get(FLAG) != "1":
        return {"enabled": False, "tools": [],
                "help": f"Run {FLAG}=1 agentmail-bootstrap to inspect the installation plan"}
    rows = inventory()
    error = None
    if install:
        try:
            install_missing(rows, reviewed_installers)
        except (OSError, RuntimeError) as exc:
            error = str(exc)
        rows = inventory()
    pending = sum(row["status"] != "present" for row in rows)
    if install and pending and error is None:
        error = f"Installation finished but {pending} tools still need attention"
    if error:
        return {"enabled": True, "tools": rows, "error": error,
                "help": "Resolve the reported problem, then rerun agentmail-bootstrap --install "
                        "with any required --reviewed-installers DIR; present tools are skipped."}
    return {"enabled": True, "tools": rows,
            "help": (f"{pending} tools need attention. This command only plans; "
                     "install prerequisites, review binary installers, then use --install "
                     "with --reviewed-installers DIR."
                     if pending else "All tools detected; authentication and runtime behavior are not checked.")}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print("error: " + json.dumps(message))
        print('help: "Run agentmail-bootstrap --help for valid options"')
        self.exit(2)


def main(argv=None):
    parser = Parser(description="Inspect the IAC tool stack; optionally install missing helpers.",
                    allow_abbrev=False,
                    epilog=f"Example: {FLAG}=1 agentmail-bootstrap --json")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a compact table")
    parser.add_argument("--install", action="store_true", help="install missing tools (default: plan only)")
    parser.add_argument("--reviewed-installers", metavar="DIR",
                        help="confirm review of iac-<tool>-install.sh files in DIR; requires --install")
    parser.add_argument("-v", "-V", "--version", action="version", version="0.1.0")
    args = parser.parse_args(argv)
    if args.reviewed_installers and not args.install:
        parser.error("--reviewed-installers requires --install")
    data = report(args.install, args.reviewed_installers)
    if args.json:
        print(json.dumps(data))
    else:
        print("enabled: " + str(data["enabled"]).lower())
        print(f'tools[{len(data["tools"])}]{{tool,status,action}}:')
        for row in data["tools"]:
            print("  " + ",".join(json.dumps(row[key]) for key in ("tool", "status", "action")))
        if "error" in data:
            print("error: " + json.dumps(data["error"]))
        print("help: " + json.dumps(data["help"]))
    return 1 if "error" in data else 0
