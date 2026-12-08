"""Offline coverage for first-run planning and team descriptor validation."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'agentmail/bin/iac-join'


class JoinPlanTest(unittest.TestCase):
    def test_plan_is_read_only_and_validates_team_descriptors(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / 'home'
            home.mkdir()
            repo = base / 'fork'
            repo.mkdir()
            subprocess.run(['git', 'init', '-q', str(repo)], check=True)
            subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 'test@example.invalid'], check=True)
            subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
            bare = base / 'fork.git'
            subprocess.run(['git', 'init', '--bare', '-q', str(bare)], check=True)
            subprocess.run(['git', '--git-dir', str(bare), 'symbolic-ref', 'HEAD', 'refs/heads/master'], check=True)
            env = dict(os.environ, HOME=str(home), PYTHONDONTWRITEBYTECODE='1')
            workspace = home / 'workspace'
            good = {'version': 1, 'mail_repository': 'git@example.com:group/private.git'}
            bad = [
                {'version': True, 'mail_repository': good['mail_repository']},
                {'version': 2, 'mail_repository': good['mail_repository']},
                {'version': 1, 'mail_repository': 'https://user:password@example.com/a.git'},
                {'version': 1, 'mail_repository': 'https://example.com/a.git?token=abc'},
                {'version': 1, 'mail_repository': '/tmp/private'},
                {'version': 1, 'mail_repository': 'git@example.com:group/a;touch'},
                {'version': 1, 'mail_repository': good['mail_repository'], 'extra': 1},
            ]
            for descriptor in [good] + bad:
                (repo / 'iac-team.json').write_text(json.dumps(descriptor))
                subprocess.run(['git', '-C', str(repo), 'add', 'iac-team.json'], check=True)
                subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'fixture'], check=True)
                subprocess.run(['git', '-C', str(repo), 'push', '-q', str(bare), 'HEAD:master'], check=True)
                result = subprocess.run([str(SCRIPT), '--fork', str(bare), '--workspace', str(workspace)],
                                        env=env, text=True, capture_output=True)
                if descriptor is good:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn('platform:', result.stdout)
                    self.assertIn('mode: plan', result.stdout)
                    self.assertIn('git@example.com:group/private.git', result.stdout)
                else:
                    self.assertNotEqual(result.returncode, 0, descriptor)
                self.assertEqual(list(home.iterdir()), [], 'plan wrote to HOME')


if __name__ == '__main__':
    unittest.main()
