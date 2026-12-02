"""Run additional R004 contrast checks against the isolated student fixture."""

import argparse
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
import time

from fastapi.testclient import TestClient
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from backend.student.api import create_student_app
from test_m4_reconstruction import SINGLE
from test_m5_policy import fixture
from test_student_accounts import test_accounts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        origin = f'http://127.0.0.1:{sock.getsockname()[1]}'
        app = create_student_app(test_accounts(), origin=origin, google_config={})
        with TestClient(app, base_url=origin, client=('127.0.0.1', 44000)) as client:
            headers = {'Origin': origin}
            response = client.post('/api/student/register', headers=headers, json={
                'username': 'synthetic_qa', 'password': 'invented-accessibility-only'})
            response.raise_for_status()
            headers['X-STAIR-CSRF'] = response.json()['csrf']
            request, _ = fixture(SINGLE)
            source = request.source_packet.source
            client.post('/api/student/source', content=SINGLE.encode(), headers={**headers,
                        'X-STAIR-Source-ID': source.source_document_id,
                        'X-STAIR-Source-SHA256': source.content_sha256}).raise_for_status()
            client.post('/api/review/ingest', json=request.model_dump(mode='json'), headers=headers).raise_for_status()
        server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', access_log=False))
        worker = Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            if not server.started:
                raise RuntimeError('Local fixture server did not start')
            subprocess.run([str(args.node), str(Path(__file__).with_name('ch56_r004_nontext.mjs')),
                            origin, str(args.out.resolve())], cwd=ROOT, check=True, timeout=90)
        finally:
            server.should_exit = True
            worker.join(timeout=5)


if __name__ == '__main__':
    main()
