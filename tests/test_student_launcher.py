"""Launcher policy boundaries and a real, encrypted local approve/save round trip.

Synthetic source only; no research data, OAuth or remote calendar is used.
"""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import test_student_accounts as base
from tools import run_student_app

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def test_separate_launchers_pin_their_policies(self):
        for filename, policy in (
            ('Start STAIR.cmd', 'registered-accept'),
            ('Start STAIR Human-Confirmed.cmd', 'human-confirmed'),
        ):
            text = (ROOT / filename).read_text()
            self.assertIn('cd /d "%~dp0"', text)
            command = next(line for line in text.splitlines() if line.startswith('call '))
            self.assertEqual(command, f'call "%~dp0tools\\start_student_app.cmd" {policy}')
        shared = (ROOT / 'tools/start_student_app.cmd').read_text()
        self.assertIn('tools\\check_student_runtime.py', shared)
        self.assertIn('--calendar-policy %~1 --open-browser', shared)

    def test_cli_policy_dispatch_preserves_loopback_and_no_google_default(self):
        # Run the real argument parser and app wiring without starting a listener.
        for arguments, expected in (([], 'registered-accept'),
                                    (['--calendar-policy', 'human-confirmed'], 'human-confirmed')):
            with self.subTest(policy=expected), patch('sys.argv', ['run_student_app.py', *arguments]), \
                    patch('backend.student.api.build_student_app') as build, \
                    patch('uvicorn.Server') as server, \
                    patch.object(run_student_app, 'reserve_listener') as reserve, redirect_stdout(io.StringIO()):
                run_student_app.main()
                self.assertEqual(build.call_args.kwargs['calendar_policy'], expected)
                self.assertIsNone(build.call_args.kwargs['google_config'])
                self.assertIsNone(build.call_args.kwargs['registry'])
                config = server.call_args.args[0]
                self.assertEqual(config.host, '127.0.0.1')
                self.assertEqual(config.port, 8020)
                self.assertEqual(config.workers, 1)
                reserve.assert_called_once_with(8020, expected)
                server.return_value.run.assert_called_once_with(sockets=[reserve.return_value.__enter__.return_value])


@unittest.skipUnless(os.name == 'nt', 'Requires actual Windows DPAPI storage')
class HumanConfirmedPersistenceTests(unittest.TestCase):
    def test_real_host_approval_save_reconciliation_and_restart(self):
        from backend.review.secure_directory import user_local_root
        from backend.student.api import build_student_app

        with tempfile.TemporaryDirectory(prefix='STAIR-launcher-QA-', dir=user_local_root()) as temp:
            directory = Path(temp) / 'accounts'
            case = base.StudentAccountTests()
            app = build_student_app(directory, calendar_policy='human-confirmed')
            case.app = app
            case.accounts = app.state.student_accounts
            with TestClient(app, base_url=base.ORIGIN, client=('127.0.0.1', 44000)) as case.client:
                case.login()
                self.assertEqual(case.client.get('/api/student/session').json()['calendar_policy'], 'human-confirmed')
                task, _ = case.enroll()
                self.assertFalse(task['decision']['registered_routing_eligible'])
                plan = case.plan(task)
                self.assertEqual(plan['operations'][0]['action'], 'CREATE')
                self.assertEqual(case.execute(plan).status_code, 409)
                denied = case.client.post('/api/student/calendar/approve', headers=case.headers,
                    json={'plan_id': plan['id'], 'confirmed': False})
                self.assertEqual(denied.status_code, 422)
                self.assertEqual(case.approve(plan).status_code, 200)
                self.assertEqual(case.client.get('/api/student/workspace').json()['entries'], {})
                applied = case.execute(plan)
                self.assertEqual(applied.status_code, 200, applied.text)
                self.assertEqual(applied.json()['status'], 'SUCCEEDED')
                self.assertEqual(case.execute(plan).json(), applied.json())
                checked = case.client.post('/api/student/calendar/check', headers=case.headers,
                                           json={'plan_id': plan['id']})
                self.assertEqual(checked.json(), {'status': 'SUCCEEDED', 'read_only': True})
                saved = case.client.get('/api/student/workspace').json()['entries']
                self.assertEqual(len(saved), 1)
                repeat = case.client.post('/api/student/calendar/preview', headers=case.headers,
                    json={'task_ids': [task['task_id']], 'target': 'local'}).json()
                self.assertEqual(repeat['operations'][0]['action'], 'NO_OP')

            # A fresh production app restores encrypted events, not old session authority.
            restarted = build_student_app(directory, calendar_policy='human-confirmed')
            with TestClient(restarted, base_url=base.ORIGIN, client=('127.0.0.1', 44000)) as case.client:
                case.login(create=False)
                self.assertEqual(case.client.get('/api/student/workspace').json()['entries'], saved)
                self.assertEqual(case.execute(repeat).status_code, 409)
