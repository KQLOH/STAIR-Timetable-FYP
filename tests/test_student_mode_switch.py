"""Real process/HTTP mode switching with temporary DPAPI accounts, no remote writes."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import httpx
import test_student_accounts as base
from tools import run_student_app

ROOT = Path(__file__).resolve().parents[1]


class PortReservationTests(unittest.TestCase):
    def test_busy_port_exits_before_storage_or_browser_access(self):
        with run_student_app.reserve_listener(0, 'human-confirmed') as listener:
            port = listener.getsockname()[1]
            with patch('sys.argv', ['run_student_app.py', '--port', str(port), '--open-browser']), \
                    patch('backend.student.api.build_student_app') as build, \
                    patch('webbrowser.open') as browser:
                with self.assertRaisesRegex(SystemExit, 'This launch did not change the running mode'):
                    run_student_app.main()
                build.assert_not_called()
                browser.assert_not_called()

    def test_reservation_is_released_after_startup_failure(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        with patch('sys.argv', ['run_student_app.py', '--port', str(port)]), \
                patch('backend.student.api.build_student_app', side_effect=RuntimeError('synthetic failure')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic failure'):
                run_student_app.main()
        with run_student_app.reserve_listener(port, 'registered-accept'):
            pass


@unittest.skipUnless(os.name == 'nt', 'Real production storage requires Windows DPAPI')
class RuntimeModeSwitchTests(unittest.TestCase):
    def start(self, directory, port, policy):
        # Replace only the browser opener: use the real parser, server, HTTP API and storage.
        script = ("import webbrowser; "
                  "webbrowser.open=lambda url: print('QA_BROWSER_OPEN '+url,flush=True); "
                  "from tools.run_student_app import main; main()")
        log_path = directory / f'process-{len(self.processes)}.log'
        log = log_path.open('w', encoding='utf-8')
        process = subprocess.Popen(
            [sys.executable, '-u', '-B', '-c', script, '--port', str(port),
             '--storage', str(directory / 'accounts'), '--calendar-policy', policy, '--open-browser'],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        self.processes.append((process, log, log_path))
        return process, log_path

    def stop(self, process):
        if process.poll() is None:
            if os.name == 'nt':
                # A Windows venv python.exe can be a redirector with a child
                # interpreter. Stop only this owned synthetic server's tree.
                subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T', '/F'],
                               capture_output=True, timeout=10)
            else:
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)

    def stop_all(self):
        for process, log, _ in self.processes:
            self.stop(process)
            log.close()

    def ready(self, process, log, origin):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.fail(log.read_text(encoding='utf-8'))
            try:
                if httpx.get(origin + '/', timeout=.5, trust_env=False).status_code == 200:
                    if 'QA_BROWSER_OPEN ' + origin in log.read_text(encoding='utf-8'):
                        return
            except httpx.TransportError:
                pass
            time.sleep(.05)
        self.fail('Server did not become ready: ' + log.read_text(encoding='utf-8'))

    def free_port(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            return probe.getsockname()[1]

    def test_simultaneous_different_policies_have_exactly_one_server_and_browser(self):
        from backend.review.secure_directory import user_local_root
        self.processes = []
        with tempfile.TemporaryDirectory(prefix='STAIR-start-race-', dir=user_local_root()) as temp:
            try:
                directory, port = Path(temp), self.free_port()
                origin = f'http://127.0.0.1:{port}'
                starts = [self.start(directory, port, policy)
                          for policy in ('registered-accept', 'human-confirmed')]
                deadline = time.monotonic() + 20
                while all(process.poll() is None for process, _ in starts) and time.monotonic() < deadline:
                    time.sleep(.05)
                winners = [(process, log) for process, log in starts if process.poll() is None]
                self.assertEqual(len(winners), 1)
                self.ready(*winners[0], origin)
                for process, log in starts:
                    if process is winners[0][0]:
                        continue
                    self.assertNotEqual(process.wait(timeout=10), 0)
                    text = log.read_text(encoding='utf-8')
                    self.assertIn('No browser was opened or account storage loaded', text)
                    self.assertNotIn('QA_BROWSER_OPEN', text)
            finally:
                self.stop_all()

    def test_live_policy_switch_preserves_data_but_invalidates_sessions_and_approvals(self):
        from backend.review.secure_directory import user_local_root
        self.processes = []
        with tempfile.TemporaryDirectory(prefix='STAIR-mode-switch-', dir=user_local_root()) as temp:
            try:
                directory, port = Path(temp), self.free_port()
                origin = f'http://127.0.0.1:{port}'
                process, log = self.start(directory, port, 'human-confirmed')
                self.ready(process, log, origin)
                case = base.StudentAccountTests()
                with patch.object(base, 'ORIGIN', origin):
                    with httpx.Client(base_url=origin, trust_env=False) as case.client:
                        case.login()
                        task, _ = case.enroll()
                        plan = case.plan(task)
                        self.assertEqual(case.approve(plan).status_code, 200)
                        self.assertEqual(case.execute(plan).json()['status'], 'SUCCEEDED')
                        saved = case.client.get('/api/student/workspace').json()
                        # Leave an explicitly approved but unapplied plan behind.
                        pending = case.plan(task)
                        self.assertEqual(case.approve(pending).status_code, 200)
                        old_cookie = case.client.cookies.get('stair_student_session')
                        for policy in ('registered-accept', 'human-confirmed'):
                            other, other_log = self.start(directory, port, policy)
                            self.assertNotEqual(other.wait(timeout=20), 0)
                            self.assertNotIn('QA_BROWSER_OPEN', other_log.read_text(encoding='utf-8'))
                            self.assertEqual(case.client.get('/api/student/session').json()['calendar_policy'], 'human-confirmed')
                    self.stop(process)

                    process, log = self.start(directory, port, 'registered-accept')
                    self.ready(process, log, origin)
                    with httpx.Client(base_url=origin, trust_env=False) as case.client:
                        case.client.cookies.set('stair_student_session', old_cookie, domain='127.0.0.1', path='/')
                        self.assertEqual(case.client.get('/api/student/session').status_code, 401)
                        case.login(create=False)
                        workspace = case.client.get('/api/student/workspace').json()
                        self.assertEqual(workspace['entries'], saved['entries'])
                        self.assertEqual(workspace['tasks'][0]['task_id'], task['task_id'])
                        self.assertEqual(workspace['schedules'], saved['schedules'])
                        self.assertEqual(next(iter(workspace['calendar_metadata'].values()))['calendar_policy'], 'human-confirmed')
                        self.assertEqual(case.approve(pending).status_code, 409)
                        self.assertEqual(case.execute(pending).status_code, 409)
                        checked = case.client.post('/api/student/calendar/check', headers=case.headers,
                                                   json={'plan_id': plan['id']})
                        self.assertEqual(checked.json(), {'status': 'SUCCEEDED', 'read_only': True})
                        blocked = case.client.post('/api/student/calendar/preview', headers=case.headers,
                            json={'task_ids': [task['task_id']], 'target': 'local'})
                        self.assertEqual(blocked.status_code, 409)
                        strict_cookie = case.client.cookies.get('stair_student_session')
                    self.stop(process)

                    process, log = self.start(directory, port, 'human-confirmed')
                    self.ready(process, log, origin)
                    with httpx.Client(base_url=origin, trust_env=False) as case.client:
                        case.client.cookies.set('stair_student_session', strict_cookie, domain='127.0.0.1', path='/')
                        self.assertEqual(case.client.get('/api/student/session').status_code, 401)
                        case.login(create=False)
                        # Returning to the original policy does not revive old approval authority.
                        self.assertEqual(case.execute(pending).status_code, 409)
                        preview = case.client.post('/api/student/calendar/preview', headers=case.headers,
                            json={'task_ids': [task['task_id']], 'target': 'local'})
                        self.assertEqual(preview.status_code, 200, preview.text)
                        fresh = preview.json()
                        self.assertEqual(fresh['operations'][0]['action'], 'NO_OP')
                        self.assertEqual(case.execute(fresh).status_code, 409)
                        self.assertEqual(case.approve(fresh).status_code, 200)
                        self.assertEqual(case.execute(fresh).json()['status'], 'SUCCEEDED')
                        self.assertEqual(case.client.get('/api/student/workspace').json()['entries'], saved['entries'])
            finally:
                self.stop_all()
