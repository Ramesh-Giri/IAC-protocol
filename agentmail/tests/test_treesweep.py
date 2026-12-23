"""tree-sweep and seat-close worktree release, on temp git repos and a temp HOME only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "lib"))
import treesweep as ts

ENV = dict(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="T",
           GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="T", GIT_COMMITTER_EMAIL="t@example.invalid")


class TreeSweep(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="treesweep-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.env = dict(os.environ, HOME=str(self.tmp / "home"), **ENV)
        self.env.pop("AGENTMAIL_SEAT", None)
        self.env.pop("AGENTMAIL_DIR", None)
        os.environ.update(ENV)
        old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.tmp / "home")
        self.addCleanup(lambda: os.environ.__setitem__("HOME", old_home))
        (self.tmp / "home").mkdir()
        self.repo, origin = self.tmp / "repo", self.tmp / "origin.git"
        self.git(self.tmp, "init", "-q", "--bare", str(origin))
        self.git(self.tmp, "init", "-q", "-b", "main", str(self.repo))
        self.git(self.repo, "commit", "-q", "--allow-empty", "-m", "base")
        self.git(self.repo, "remote", "add", "origin", str(origin))
        self.git(self.repo, "push", "-q", "origin", "main")
        self.pool = self.repo / ".treehouse" / "repo-abc"
        self.pool.mkdir(parents=True)
        self.rows = []
        stub = self.tmp / "bin"
        stub.mkdir()
        (stub / "treehouse").write_text(f'#!/bin/sh\necho "$@" >> {self.tmp}/treehouse.log\n')
        (stub / "treehouse").chmod(0o755)
        self.env["PATH"] = f"{stub}:{os.environ['PATH']}"
        old_path = os.environ["PATH"]
        os.environ["PATH"] = self.env["PATH"]
        self.addCleanup(lambda: os.environ.__setitem__("PATH", old_path))

    def git(self, cwd, *args):
        return subprocess.run(["git", "-C", str(cwd), *args], env=self.env, capture_output=True,
                              text=True, check=True, stdin=subprocess.DEVNULL).stdout.strip()

    def tree(self, name, holder="worker", push=True, leased=True):
        path = self.pool / name / "repo"
        self.git(self.repo, "worktree", "add", "-q", "-b", "br-" + name, str(path))
        if push:
            self.git(path, "push", "-q", "origin", "br-" + name)
        else:
            self.git(path, "commit", "-q", "--allow-empty", "-m", "local only")
        self.rows.append({"name": name, "path": str(path), "leased": leased, "lease_holder": holder})
        (self.pool / "treehouse-state.json").write_text(json.dumps({"worktrees": self.rows}))
        return path

    def run_sweep(self, **kw):
        kw.setdefault("busy", set())
        kw.setdefault("closed", {"worker"})
        return {Path(e["path"]).parent.name: (st, n) for e, st, n in ts.sweep([self.repo / ".treehouse"], **kw)}

    def test_statuses(self):
        clean, dirty, unpushed, secret, busy, owned = (
            self.tree("clean"), self.tree("dirty"), self.tree("unpushed", push=False),
            self.tree("secret"), self.tree("busy"), self.tree("owned", holder="open-seat"))

        (dirty / "x.txt").write_text("x")
        (secret / ".gitignore").write_text(".env\n")
        self.git(secret, "add", ".gitignore")
        self.git(secret, "commit", "-q", "-m", "ignore")
        self.git(secret, "push", "-q", "origin", "br-secret")
        (secret / ".env").write_text("KEY=1")
        out = self.run_sweep(busy={str(busy / "sub")})
        self.assertEqual({k: v[0] for k, v in out.items()},
                         {"clean": "removable", "dirty": "dirty", "unpushed": "dirty",
                          "secret": "dirty", "busy": "in use", "owned": "kept"})
        self.assertTrue(clean.is_dir())  # dry run removes nothing

    def test_merged_into_base_counts_without_a_remote_branch(self):
        self.tree("local", push=False)
        self.assertEqual(self.run_sweep()["local"][0], "dirty")
        self.git(self.repo, "merge", "-q", "--ff-only", "br-local")
        self.assertEqual(self.run_sweep(merged=True)["local"][0], "removable")
        self.assertEqual(self.run_sweep()["local"][0], "dirty")  # merged only counts when the seat's outcome is merged

    def test_apply_removes_only_removable_and_returns_the_lease(self):
        clean, dirty = self.tree("clean"), self.tree("dirty")
        (dirty / "x.txt").write_text("x")
        out = self.run_sweep(apply=True)
        self.assertEqual((out["clean"][0], out["dirty"][0]), ("removed", "dirty"))
        self.assertFalse(clean.exists())
        self.assertTrue(dirty.exists())
        self.assertIn("return " + str(clean), (self.tmp / "treehouse.log").read_text())
        self.assertNotIn("--force", (self.tmp / "treehouse.log").read_text())

    def ignore(self, tree, rule):
        (tree / ".gitignore").write_text(rule + "\n")
        self.git(tree, "add", ".gitignore")
        self.git(tree, "commit", "-q", "-m", "ignore")
        self.git(tree, "push", "-q", "origin", "HEAD")

    def test_ignored_paths(self):
        d, f, n, odd = (self.tree("igdir"), self.tree("igfile"), self.tree("nm"), self.tree("odd"))
        self.ignore(d, "secrets/")
        (d / "secrets").mkdir()
        (d / "secrets" / "a.txt").write_text("x")
        self.ignore(f, "local.properties")
        (f / "local.properties").write_text("sdk=1")
        self.ignore(n, "node_modules/")
        (n / "node_modules").mkdir()
        (n / "node_modules" / "p.js").write_text("x")
        self.ignore(odd, "we*")
        (odd / "we ird\n\"name'.txt").write_text("x")
        out = {k: v[0] for k, v in self.run_sweep().items()}
        self.assertEqual(out, {"igdir": "dirty", "igfile": "dirty", "nm": "removable", "odd": "dirty"})
        self.run_sweep(apply=True)
        self.assertFalse(n.exists())
        self.assertTrue(d.exists() and f.exists() and odd.exists())

    def test_holders_that_are_not_closed_workers_are_kept(self):
        trees = {h: self.tree(h) for h in ("parent", "sibling", "ghost", "fresh", "nolease")}
        self.rows[-1]["lease_holder"] = ""  # a tree with no lease
        for name in ("parent", "sibling", "ghost", "fresh"):
            self.rows[[r["name"] for r in self.rows].index(name)]["lease_holder"] = name
        (self.pool / "treehouse-state.json").write_text(json.dumps({"worktrees": self.rows}))
        agents = {"parent": {"role": "parent", "status": "closed"}, "sibling": {"role": "child"},
                  "fresh": {"role": "child", "status": "active"}}
        out = self.run_sweep(apply=True, closed=ts.closed_workers(agents))
        self.assertEqual({k: v[0] for k, v in out.items()}, {k: "kept" for k in trees})
        self.assertTrue(all(t.exists() for t in trees.values()))

    def test_failed_worktree_remove_keeps_the_lease(self):
        path = self.tree("clean")
        (self.tmp / "bin" / "git").write_text(
            '#!/bin/sh\ncase "$*" in *"worktree remove"*) echo nope >&2; exit 1;; esac\nexec /usr/bin/git "$@"\n')
        (self.tmp / "bin" / "git").chmod(0o755)
        out = self.run_sweep(apply=True)
        self.assertEqual(out["clean"][0], "dirty")
        self.assertIn("lease kept", out["clean"][1])
        self.assertTrue(path.exists())
        self.assertFalse((self.tmp / "treehouse.log").exists())

    def test_symlinked_tree_and_home_pool_are_skipped(self):
        real = self.tree("clean")
        link = self.pool / "lnk"
        os.symlink(real, link)
        entry = {"path": str(link), "pool": str(self.pool), "lease_holder": "worker", "leased": True}
        self.assertEqual(ts.classify(entry, closed={"worker"})[0], "kept")
        entry = {"path": str(real), "pool": str(self.tmp / "home"), "lease_holder": "worker", "leased": True}
        self.assertEqual(ts.classify(entry, closed={"worker"})[0], "kept")  # outside the pool and pool is $HOME
        entry["pool"] = str(self.pool)
        self.assertEqual(ts.classify(entry, closed={"worker"})[0], "removable")

    def test_non_git_directory_is_never_removed(self):
        plain = self.pool / "plain" / "repo"
        plain.mkdir(parents=True)
        self.rows.append({"name": "plain", "path": str(plain), "leased": False, "lease_holder": "worker"})
        (self.pool / "treehouse-state.json").write_text(json.dumps({"worktrees": self.rows}))
        self.assertEqual(self.run_sweep(apply=True)["plain"][0], "dirty")
        self.assertTrue(plain.is_dir())

    def test_cli_defaults_to_dry_run(self):
        path = self.tree("clean")
        (self.tmp / "m").mkdir()
        (self.tmp / "m" / "roster.json").write_text(json.dumps({"agents": {"worker": {"role": "child", "status": "closed"}}}))
        cmd = [sys.executable, str(BASE / "bin" / "tree-sweep"), "-d", str(self.tmp / "m"), "--repo", str(self.repo)]
        dry = subprocess.run(cmd, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertIn("removable", dry.stdout)
        self.assertTrue(path.is_dir())
        subprocess.run(cmd + ["--apply"], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertFalse(path.exists())

    def test_seat_close_releases_clean_tree_and_reports_dirty_one(self):
        clean, dirty, sibling = self.tree("clean", holder="worker"), self.tree("dirty", holder="worker"), self.tree("sib", holder="task-1")
        (dirty / "x.txt").write_text("x")
        mail = self.tmp / "mail"
        (mail).mkdir()
        (mail / "roster.json").write_text(json.dumps({"roster_owner": "parent", "agents": {
            "parent": {"role": "parent"},
            "worker": {"role": "child", "task_id": "task-1", "home": str(self.repo)}}}))
        r = subprocess.run([sys.executable, str(BASE / "bin" / "seat-close"), "worker", "-d", str(mail),
                            "--actor", "parent", "--outcome", "not_integrated", "--reason", "done"],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(clean.exists())
        self.assertTrue(dirty.exists())
        self.assertTrue(sibling.exists())  # held by the task id, not this seat
        event = json.loads((mail / "events.jsonl").read_text().splitlines()[-1])
        self.assertIn("dirty", event["worktrees"])
        self.assertIn("removed", event["worktrees"])

    def test_seat_close_leaves_trees_alone_for_other_outcomes(self):
        clean = self.tree("clean", holder="worker")
        mail = self.tmp / "mail"
        mail.mkdir()
        (mail / "roster.json").write_text(json.dumps({"roster_owner": "parent", "agents": {
            "parent": {"role": "parent"}, "worker": {"role": "child", "task_id": "task-1", "home": str(self.repo)}}}))
        subprocess.run([sys.executable, str(BASE / "bin" / "seat-close"), "worker", "-d", str(mail), "--actor", "parent",
                        "--outcome", "failed", "--reason", "broke"], env=self.env, capture_output=True, timeout=60)
        self.assertTrue(clean.exists())


if __name__ == "__main__":
    unittest.main()
