"""Opt-in inventory and installer for the machine-global tools in templates/agent-tooling.md.

Default off (IAC_BOOTSTRAP_ENABLED=1), plan-only unless --install, never pipes a URL into a shell.
Not bin/iac-bootstrap, which clones the project checkouts.
"""
import argparse
import json
import os
import re
import shlex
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


PLUGIN_MANIFEST = Path(__file__).with_name("optional_plugins.json")


def load_plugins():
    """Validate the fixed catalog before using its paths or commands."""
    entries = json.loads(PLUGIN_MANIFEST.read_text())
    if not isinstance(entries, list) or not entries:
        raise ValueError("Invalid plugin catalog")
    seen = set()
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("Invalid plugin entry")
        name = item.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9-]+", name) or name in seen:
            raise ValueError("Invalid or duplicate plugin name")
        seen.add(name)
        for field in ("upstream", "license", "attribution", "notes"):
            if not isinstance(item.get(field), str) or not item[field]:
                raise ValueError(f"Invalid {field} for {name}")
        if not item["upstream"].startswith("https://github.com/") or type(item.get("needs_account")) is not bool:
            raise ValueError(f"Invalid upstream or account flag for {name}")
        skills = item.get("skills")
        if not isinstance(skills, list):
            raise ValueError(f"Invalid skills for {name}")
        if item.get("kind") == "skill":
            if not re.fullmatch(r"[0-9a-f]{40}", item.get("commit") or "") or not skills:
                raise ValueError(f"Invalid commit or skills for {name}")
            if any(not isinstance(path, str) or not re.fullmatch(r"skills/[a-z0-9-]+", path) for path in skills):
                raise ValueError(f"Invalid skill path for {name}")
        elif item.get("kind") == "mcp":
            if skills or item.get("commit") is not None or item.get("url") != "https://21st.dev/api/mcp":
                raise ValueError(f"Invalid MCP entry for {name}")
        else:
            raise ValueError(f"Invalid kind for {name}")
    return {item["name"]: item for item in entries}


def plugin_rows(names):
    catalog = load_plugins()
    unknown = set(names) - set(catalog)
    if unknown:
        raise ValueError("Unknown plugins: " + ", ".join(sorted(unknown)))
    return [catalog[name] for name in dict.fromkeys(names)]


def plugin_plan(entries):
    home = Path.home()
    for item in entries:
        print(f"{item['name']} ({item['kind']}; {item['license']}): {item['notes']}")
        if item["kind"] == "mcp":
            cmd = ["claude", "mcp", "add", "--transport", "http", "--scope", "user", item["name"], item["url"]]
            print("  add (only with install --yes): " + shlex.join(cmd))
            print("  undo: " + shlex.join(["claude", "mcp", "remove", "--scope", "user", item["name"]]) + "; revoke access on 21st.dev")
        else:
            print(f"  fetch: {item['upstream']} @ {item['commit']}")
            print(f"  attribution: {item['attribution']}")
            for path in item["skills"]:
                name = Path(path).name
                dest = home / ".agents" / "skills" / name
                existing = any(os.path.lexists(home / root / "skills" / name) for root in (".agents", ".claude"))
                print(f"  {'skip existing' if existing else 'install'}: {dest}")
                if not existing:
                    print("  undo: " + shlex.join(["rm", "-rf", str(dest)]))


def install_plugins(entries, yes=False):
    home = Path.home()
    for item in entries:
        if item["kind"] == "mcp":
            if not yes:
                print(f"  {item['name']}: skipped; pass --yes to run MCP registration")
                continue
            subprocess.run(["claude", "mcp", "add", "--transport", "http", "--scope", "user", item["name"], item["url"]], check=True, stdin=subprocess.DEVNULL)
            continue
        pending = [path for path in item["skills"] if not any(
            os.path.lexists(home / root / "skills" / Path(path).name) for root in (".agents", ".claude"))]
        if not pending:
            continue
        cache = home / ".cache" / "iac-optional-plugins"
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=item["name"] + "-", dir=cache) as directory:
            repo = Path(directory)
            def git(*args):
                return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=repo,
                                      check=True, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600).stdout.strip()
            git("init", "-q")
            git("fetch", "--depth=1", "--no-tags", item["upstream"], item["commit"])
            git("checkout", "--detach", "FETCH_HEAD")
            if git("rev-parse", "HEAD") != item["commit"]:
                raise RuntimeError(f"Commit pin mismatch for {item['name']}")
            license_file = repo / "LICENSE"
            if not license_file.is_file() or license_file.is_symlink():
                raise RuntimeError(f"Missing LICENSE for {item['name']}")
            for path in pending:
                source = repo / path
                if not source.is_dir() or source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
                    raise RuntimeError(f"Invalid skill directory: {path}")
                dest = home / ".agents" / "skills" / source.name
                # Recheck both namespaces immediately before the exclusive copy.
                if any(os.path.lexists(home / root / "skills" / source.name) for root in (".agents", ".claude")):
                    print(f"  skip existing: {source.name}")
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.copytree(source, dest)
                except FileExistsError:
                    print(f"  skip existing: {source.name}")
                    continue
                shutil.copyfile(license_file, dest / "UPSTREAM-LICENSE")
                (dest / "UPSTREAM-ATTRIBUTION.txt").write_text(item["attribution"] + "\nSource: " + item["upstream"] + "\nCommit: " + item["commit"] + "\n")
                print(f"  installed: {dest}")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print("error: " + json.dumps(message))
        print('help: "Run agentmail-bootstrap --help for valid options"')
        self.exit(2)


def main(argv=None):
    parser = Parser(description="Inspect the IAC tool stack; optionally install missing helpers.",
                    allow_abbrev=False,
                    epilog=f"Example: {FLAG}=1 agentmail-bootstrap --json")
    parser.add_argument("--plugins", nargs="+", metavar="ACTION_OR_NAME", help="list, plan NAME..., or install NAME... optional plugins")
    parser.add_argument("--yes", action="store_true", help="run requested MCP registration")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a compact table")
    parser.add_argument("--install", action="store_true", help="install missing tools (default: plan only)")
    parser.add_argument("--reviewed-installers", metavar="DIR",
                        help="confirm review of iac-<tool>-install.sh files in DIR; requires --install")
    parser.add_argument("-v", "-V", "--version", action="version", version="0.1.0")
    args = parser.parse_args(argv)
    if args.plugins:
        if args.install or args.reviewed_installers or args.json:
            parser.error("--plugins cannot be combined with --install, --reviewed-installers or --json")
        action, *names = args.plugins
        if action not in ("list", "plan", "install") or (action == "list" and names) or (action != "list" and not names):
            parser.error("use --plugins list, plan NAME..., or install NAME...")
        if args.yes and action != "install":
            parser.error("--yes requires --plugins install")
        try:
            entries = list(load_plugins().values()) if action == "list" else plugin_rows(names)
            plugin_plan(entries)
            if action == "install":
                install_plugins(entries, args.yes)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            print("error: " + json.dumps(str(exc)))
            return 1
        return 0
    if args.yes:
        parser.error("--yes requires --plugins install")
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
