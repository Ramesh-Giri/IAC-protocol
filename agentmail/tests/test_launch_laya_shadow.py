"""Launch boundaries and private outcome evidence, without terminals or providers."""
import contextlib
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / 'bin/agentmail-launch'
spec = importlib.util.spec_from_file_location('launch_laya_test', SCRIPT,
    loader=SourceFileLoader('launch_laya_test', str(SCRIPT)))
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
import laya_launch as laya


def prediction(security=True, mode='advisory'):
    return {'status': 'available', 'security_critical': security,
            'heads': {k: {'answer': True, 'probability': .9, 'confidence': .9}
                      for k in ('security', 'strength', 'host')},
            'floor_hit': False, 'cascade': None, 'laya_mode': mode, 'latency_ms': 4}


class LaunchAdviceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.seat = {'id': 'worker', 'role': 'child', 'runtime': 'codex-cli',
                     'model': 'gpt-6-luna', 'task_id': 'task-1', 'home': str(self.root),
                     'description': 'PRIVATE unique task prose'}
        (self.root / 'worker/new').mkdir(parents=True)
        (self.root / 'roster.json').write_text(json.dumps({'agents': {'worker': self.seat}}))
        env = mock.patch.dict(os.environ, {'LAYA_DATA_DIR': str(self.root / 'laya'), 'AGENTMAIL_SITE': ''})
        env.start()
        self.addCleanup(env.stop)

    def run_launch(self, result=None, failure=None, apply=True):
        output = io.StringIO()
        kwargs = {'side_effect': failure} if failure else {'return_value': result}
        with mock.patch.object(laya, '_run_worker', **kwargs), \
             mock.patch.object(launch._mg, '_POLICY', {'laya_mode': (result or {}).get('laya_mode', 'advisory')}), \
             mock.patch.object(launch, 'guard_report', return_value={'decision': None, 'error': 'fixture', 'mismatch': False}), \
             mock.patch.object(launch, '_launch_gate_problems', return_value=[]), \
             mock.patch.object(launch, '_log_launch_event'), \
             mock.patch.object(launch, '_log_launch_decision'), \
             mock.patch.object(launch, '_mail_security_advice') as mail, \
             mock.patch.object(launch, 'spawn', return_value=(True, 'fixture')) as spawn, \
             contextlib.redirect_stdout(output):
            argv = ['-d', str(self.root), '--seat', 'worker', '--terminal', 'tmux']
            code = launch.main(argv + (['--apply'] if apply else []))
        return code, output.getvalue(), spawn, mail

    def test_advice_only_for_positive_available_advisory(self):
        for mode in ('off', 'shadow', 'advisory', 'active'):
            for bit in (True, False, None, 1, 'true'):
                value = prediction(bit, mode)
                self.assertEqual(laya.advice(value), laya.ADVICE if mode == 'advisory' and bit is True else None)
        value = prediction()
        value['status'] = 'laya unavailable'
        self.assertIsNone(laya.advice(value))

    def test_launch_print_mail_and_model_boundaries(self):
        for mode, security in (('advisory', True), ('advisory', False), ('shadow', True)):
            with self.subTest(mode=mode, security=security):
                code, out, spawn, mail = self.run_launch(prediction(security, mode))
                self.assertEqual(code, 0)
                self.assertIn('--model gpt-6-luna', spawn.call_args.args[2])
                expected = mode == 'advisory' and security
                self.assertEqual(laya.ADVICE in out, expected)
                self.assertEqual(mail.called, expected)
                self.assertEqual(self.seat['model'], 'gpt-6-luna')

    def test_errors_and_timeouts_still_launch_the_roster_command(self):
        for failure in (OSError('private text'), ValueError('private text'), subprocess.TimeoutExpired('worker', 20)):
            code, out, spawn, mail = self.run_launch(failure=failure)
            self.assertEqual(code, 0)
            self.assertIn('--model gpt-6-luna', spawn.call_args.args[2])
            self.assertNotIn('private text', out)
            mail.assert_not_called()
        rows = [json.loads(s) for s in (self.root / 'laya/launches.jsonl').read_text().splitlines()]
        self.assertTrue(all(r['status'] == 'laya unavailable' for r in rows))
        self.assertEqual(rows[-1]['reason'], 'timeout')

    def test_dry_run_does_not_compute_log_or_mail(self):
        code, out, spawn, mail = self.run_launch(failure=AssertionError('must not infer'), apply=False)
        self.assertEqual(code, 0)
        spawn.assert_not_called()
        mail.assert_not_called()
        self.assertFalse((self.root / 'laya/launches.jsonl').exists())

    def test_no_mode_or_payload_can_select_another_model(self):
        for mode in ('off', 'shadow', 'advisory', 'active'):
            with mock.patch.dict(launch._mg._POLICY, {'laya_mode': mode}):
                self.assertEqual(launch._laya_active_choice(self.seat,
                    {'qualified': True, 'tier': 'host-tools', 'suggested_model_per_provider': {'codex': 'different'}})[0], 'gpt-6-luna')

    def test_predictions_do_not_enter_any_guard_inputs(self):
        candidate = launch._mg.Candidate(runtime='codex-cli', model='gpt-6-luna')
        cache = {os.path.realpath(os.path.expanduser('~/.codex')): {'codex-cli': {'gpt-6-luna'}}}
        with mock.patch.object(launch, '_CATALOGUE_CACHE', cache), \
             mock.patch.object(launch._mg, 'resolve', return_value=mock.Mock(candidates=[candidate])) as resolve:
            launch.guard_report(self.seat, {'tier': 'security-critical', 'source': 'laya',
                'probabilities': {'security-critical': 1}, 'host_tools_required': True})
        self.assertIsNone(resolve.call_args.kwargs['task_kind'])
        self.assertIsNone(resolve.call_args.kwargs['laya_p_security'])
        self.assertFalse(resolve.call_args.kwargs['host_tool_required'])

    def test_off_never_starts_worker_and_default_is_shadow(self):
        with mock.patch.object(laya, '_run_worker') as worker:
            self.assertEqual(laya.compute(self.seat, {'laya_mode': 'off'})['status'], 'off')
            worker.assert_not_called()
        with mock.patch.object(laya, '_run_worker', return_value=prediction()):
            self.assertEqual(laya.compute(self.seat, {})['laya_mode'], 'shadow')
            self.assertEqual(laya.compute(self.seat, {'laya_mode': 'active'})['laya_mode'], 'shadow')

    def test_private_policy_accepts_only_the_three_advisory_modes(self):
        path = self.root / 'policy.json'
        for mode in ('off', 'shadow', 'advisory'):
            path.write_text(json.dumps({'laya_mode': mode}))
            self.assertEqual(launch._mg._load_policy(path)['laya_mode'], mode)
        path.write_text(json.dumps({'laya_mode': 'active'}))
        with self.assertRaises(ValueError):
            launch._mg._load_policy(path)

    def test_missing_and_wrong_freeze_never_infer_or_advise(self):
        self.assertEqual(laya.infer('brief')['reason'], 'missing_artifacts')
        path = self.root / 'laya/phase4/build-checkpointed-1208/frozen-router.json'
        path.parent.mkdir(parents=True)
        path.write_text('{}')
        self.assertEqual(laya.infer('brief')['reason'], 'identity_mismatch')

    def frozen_infer(self, probabilities, cascade=None, floor=False, provider=True):
        import laya_multitask
        from types import SimpleNamespace
        path = self.root / 'laya/phase4/build-checkpointed-1208/frozen-router.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        names = ('laya_multitask.py', 'laya_safety.py', 'laya_contract.py', 'laya_cascade.py', 'laya_phase4_cascade.py')
        sources = {'agentmail/lib/' + name: 'expected' for name in names}
        sources.update({name: 'expected' for name in ('agentmail/research/layaroute/phase4_train.py',
                        'agentmail/research/layaroute/PHASE4-RUBRIC.md')})
        sources['agentmail/lib/laya_safety.py'] = laya_multitask.FLOOR_SHA
        request = {'sources': sources, 'checkpoint_files': {}, 'base_checkpoint': 'unused',
                   'privacy_terms': 'unused', 'privacy_terms_sha256': 'expected'}
        path.write_text(json.dumps({'request': request, 'choice': {'lr': 1e-5, 'epochs': 3, 'metadata': False},
            'prediction_device': 'mps', 'artifacts': {'lr1e-05-meta0/epoch-3.pt': 'expected'}}))
        def digest(path):
            if Path(path).name == 'frozen-router.json': return laya.FREEZE_SHA
            if Path(path).name == 'laya_safety.py': return laya_multitask.FLOOR_SHA
            return 'expected'
        predict = mock.Mock(return_value=[probabilities])
        classifier = mock.Mock(return_value=cascade)
        with mock.patch.object(laya, 'digest', side_effect=digest), \
             mock.patch.dict(sys.modules, {'phase4_train': SimpleNamespace(predict=predict)}), \
             mock.patch('laya_phase4_cascade.infer', classifier), \
             mock.patch('laya_safety.security_floor_evidence', return_value=['floor'] if floor else []), \
             mock.patch('shutil.which', return_value='codex' if provider else None), \
             mock.patch.dict(os.environ):
            result = laya.infer('generic brief')
        self.assertEqual(predict.call_args.args[-1], 'mps')
        self.assertIs(predict.call_args.args[-2], False)
        return result, classifier

    def test_pinned_security_uses_head_floor_and_only_uncertain_cascade(self):
        cascade = {'key': 'a' * 64, 'tier': 'security-critical', 'host_tools_required': False, 'confidence': .8}
        result, classify = self.frozen_infer({'security': .75, 'strong': .1, 'host': .1})
        self.assertTrue(result['security_critical'])
        classify.assert_not_called()
        result, classify = self.frozen_infer({'security': .1, 'strong': .5, 'host': .5}, cascade)
        self.assertFalse(result['security_critical'], 'strength/host cascade must not replace confident security')
        classify.assert_called_once_with('generic brief', timeout=20.0)
        self.assertEqual(result['cascade']['model'], 'gpt-6.1-sol')
        result, classify = self.frozen_infer({'security': .5, 'strong': .1, 'host': .1}, cascade)
        self.assertTrue(result['security_critical'])
        result, classify = self.frozen_infer({'security': .1, 'strong': .1, 'host': .1}, floor=True)
        self.assertTrue(result['security_critical'])
        self.assertTrue(result['floor_hit'])
        classify.assert_not_called()

    def test_missing_provider_retains_heads_without_advice(self):
        result, classify = self.frozen_infer({'security': .5, 'strong': .8, 'host': .1}, provider=False)
        self.assertEqual(result['reason'], 'provider_missing')
        self.assertEqual(result['heads']['security']['probability'], .5)
        self.assertIsNone(laya.advice(dict(result, laya_mode='advisory')))
        classify.assert_not_called()

    def test_log_contains_required_evidence_and_no_brief_text(self):
        laya.log_launch(self.seat, prediction())
        path = self.root / 'laya/launches.jsonl'
        self.assertNotIn(self.seat['description'], path.read_text())
        row = json.loads(path.read_text())
        self.assertEqual(row['brief_sha256'], hashlib.sha256(self.seat['description'].encode()).hexdigest())
        self.assertEqual(row['task_id'], 'task-1')
        self.assertEqual(row['roster_model'], 'gpt-6-luna')
        self.assertEqual(row['roster_runtime'], 'codex-cli')
        for field in ('timestamp', 'seat', 'heads', 'cascade', 'floor_hit', 'laya_mode', 'latency_ms'):
            self.assertIn(field, row)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_worker_payload_allowlist_drops_prose_and_rejects_invalid_probabilities(self):
        payload = prediction()
        payload.update(brief='PRIVATE TEXT', error='PRIVATE TEXT')
        payload['heads']['host']['brief'] = 'PRIVATE TEXT'
        self.assertNotIn('PRIVATE TEXT', json.dumps(laya.safe_result(payload)))
        payload['heads']['host']['probability'] = float('nan')
        with self.assertRaises(ValueError):
            laya.safe_result(payload)

    def test_process_group_timeout_kills_descendant(self):
        # Real pipes and real descendant; small injected budget keeps this offline check fast.
        pidfile = self.root / 'pid'
        marker = self.root / 'survived'
        child = "import time,pathlib; time.sleep(.8); pathlib.Path(" + repr(str(marker)) + ").write_text('alive'); time.sleep(60)"
        script = ("import subprocess,sys,time; p=subprocess.Popen([sys.executable,'-c'," + repr(child) + "]); "
                  "open(sys.argv[1],'w').write(str(p.pid)); time.sleep(60)")
        real_popen = subprocess.Popen
        def start(*args, **kwargs):
            return real_popen([sys.executable, '-c', script, str(pidfile)], **kwargs)
        start_time = time.monotonic()
        with mock.patch.object(laya.subprocess, 'Popen', side_effect=start), mock.patch.object(laya, 'TIMEOUT', .3):
            value = laya.compute(self.seat, {})
        self.assertEqual(value['reason'], 'timeout')
        self.assertLess(time.monotonic() - start_time, 3)
        self.assertTrue(pidfile.exists())
        time.sleep(.9)
        self.assertFalse(marker.exists(), 'descendant survived worker timeout')

    def test_advisory_mail_is_threaded_to_task_lead(self):
        (self.root / 'roster.json').write_text(json.dumps({'roster_owner': 'owner', 'agents': {
            'worker': self.seat, 'lead': {}, 'owner': {}}}))
        with mock.patch.dict(os.environ, {'AGENTMAIL_SEAT': 'owner'}), \
             mock.patch.object(launch, '_seat_task_dispatch', return_value=('lead', 'incoming-id')), \
             mock.patch.object(launch.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertTrue(launch._mail_security_advice(str(self.root), self.seat, laya.ADVICE))
        argv = run.call_args.args[0]
        self.assertEqual(argv[argv.index('--to')+1], 'lead')
        self.assertEqual(argv[argv.index('--in-reply-to')+1], 'incoming-id')
        self.assertIn('--no-reply', argv)
        self.assertIn(laya.ADVICE, argv[-1])

    def test_startup_advice_delivers_under_launcher_sender_binding(self):
        import iac
        (self.root / 'roster.json').write_text(json.dumps({'roster_owner': 'owner', 'agents': {
            'worker': self.seat, 'lead': {}, 'owner': {}}}))
        for seat in ('worker', 'lead', 'owner'):
            for box in ('new', 'cur', 'tmp'):
                (self.root / seat / box).mkdir(parents=True, exist_ok=True)
        with mock.patch.dict(os.environ, {'AGENTMAIL_SEAT': 'lead'}):
            incoming = iac.deliver(self.root, 'lead', 'worker', 'Task', 'generic brief',
                                   kind='task', metadata={'task_id': 'task-1'})
        with mock.patch.dict(os.environ, {'AGENTMAIL_SEAT': 'owner'}):
            self.assertTrue(launch._mail_security_advice(str(self.root), self.seat, laya.ADVICE))
        messages = list((self.root / 'lead/new').glob('*.md'))
        self.assertEqual(len(messages), 1)
        message = messages[0].read_text()
        metadata = iac.headers(message)
        self.assertEqual(metadata['from'], 'owner')
        self.assertEqual(metadata['in_reply_to'], iac.headers(incoming.read_text())['id'])
        self.assertEqual(metadata['expects_reply'], 'false')
        self.assertEqual(message.count(laya.ADVICE), 1)

    def test_join_real_seat_close_and_no_cross_task_matches(self):
        import fleet_events
        laya.log_launch(self.seat, prediction())
        event = fleet_events.close_seat(self.root, 'worker', 'not_integrated', 'report delivered', actor='owner')
        rows = [json.loads(s) for s in (self.root / 'laya/launches.jsonl').read_text().splitlines()]
        joined = list(laya.join_outcomes(rows + [dict(rows[0], task_id='other'), dict(rows[0], task_id=None)], [event]))
        self.assertEqual([r['outcome'] for r in joined], ['not_integrated', None, None])
        events = [dict(event, outcome=outcome) for outcome in ('merged', 'merged_then_reworked', 'failed')]
        for event, expected in zip(events, ('integrated', 'rework', 'failed')):
            self.assertEqual(list(laya.join_outcomes(rows, [event]))[0]['outcome'], expected)
        command = [str(SCRIPT.with_name('laya-outcomes')), '-d', str(self.root), '--data-dir', str(self.root / 'laya')]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads((self.root / 'laya/outcomes.jsonl').read_text())['outcome'], 'not_integrated')
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_joiner_version_help_unknown_flags_and_empty_state(self):
        command = str(SCRIPT.with_name('laya-outcomes'))
        for flag in ('-v', '-V', '--version'):
            self.assertEqual(subprocess.check_output([command, flag], text=True).strip(), '1.0.0')
        result = subprocess.run([command, '--bogus'], text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--data-dir', result.stdout)
        result = subprocess.run([command, '--data-dir', str(self.root / 'empty'), '-d', str(self.root)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('no launch records found', result.stdout)
        (self.root / 'empty/launches.jsonl').write_text('"invalid evidence"\n')
        result = subprocess.run([command, '--data-dir', str(self.root / 'empty'), '-d', str(self.root)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('error:', result.stdout)
        self.assertNotIn('Traceback', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
