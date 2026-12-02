"""Manual-invocation Windows CMD smoke check, not a research experiment.

Runs the actual launchers with their normal browser opening and default port/storage.
Does not sign in, upload data or write calendar events. Only its own server is stopped.
"""
from pathlib import Path
import json
import os
import socket
import subprocess
import tempfile
import time

import httpx
import psutil

ROOT = Path(__file__).resolve().parents[1]


def main():
    results = []
    for filename, policy in (('Start STAIR.cmd', 'registered-accept'),
                             ('Start STAIR Human-Confirmed.cmd', 'human-confirmed')):
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', 8020)) == 0:
                raise RuntimeError('Port 8020 is occupied; existing processes were not changed.')
        with tempfile.TemporaryFile(mode='w+', encoding='utf-8') as log:
            command = f'cmd.exe /d /s /c ""{ROOT / filename}""'
            process = subprocess.Popen(command, cwd=tempfile.gettempdir(), stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, 'PYTHONUNBUFFERED': '1'}, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    log.seek(0)
                    output = log.read()
                    if process.poll() is not None:
                        raise RuntimeError(output)
                    try:
                        page = httpx.get('http://127.0.0.1:8020/', timeout=.5, trust_env=False)
                        session = httpx.get('http://127.0.0.1:8020/api/student/session', timeout=.5, trust_env=False)
                        if page.status_code == 200 and f'Calendar policy: {policy}' in output:
                            assert session.status_code == 401, session.text
                            python = next(child for child in psutil.Process(process.pid).children(recursive=True)
                                          if any('run_student_app.py' in arg for arg in child.cmdline()))
                            results.append({'launcher': filename, 'policy': policy,
                                'python': python.exe(), 'page_status': page.status_code,
                                'anonymous_session_status': session.status_code,
                                'started_via_actual_cmd': True, 'browser_opening': 'enabled, not intercepted',
                                'account_or_calendar_writes': False})
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError('Startup timed out: ' + output)
            finally:
                if process.poll() is None:
                    for child in psutil.Process(process.pid).children(recursive=True):
                        try:
                            if any('run_student_app.py' in arg for arg in child.cmdline()):
                                child.terminate()
                                child.wait(timeout=10)
                        except psutil.NoSuchProcess:
                            pass
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=5)
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
