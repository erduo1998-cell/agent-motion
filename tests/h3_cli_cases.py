"""CLI integration tests using an in-memory HTTP transport and isolated ledgers."""
import concurrent.futures
import contextlib
import http.client
from io import BytesIO
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '03-AI镜头生成/tools'))
import clips
import h3_service


class Provider:
    def __init__(self):
        self.posts = 0
        self.mode = 'success'
        self.status = 'running'
        self.entered = threading.Event()
        self.proceed = threading.Event()
        self.two_started = threading.Event()
        self.lock = threading.Lock()

    def connect(self, connection):
        if connection._method == 'POST' and self.mode == 'dns':
            raise socket.gaierror('offline test')
        connection.sock = ReplySocket(self)


class ReplySocket:
    def __init__(self, provider):
        self.provider = provider
        self.response = b''

    def sendall(self, data):
        if self.response:
            return
        method, path, _ = data.split(b'\r\n', 1)[0].decode('ascii').split(' ')
        status = 200
        provider = self.provider
        if method == 'POST':
            with provider.lock:
                provider.posts += 1
                sequence = provider.posts
                if sequence == 2:
                    provider.two_started.set()
            if provider.mode == 'hold':
                provider.entered.set()
                if not provider.proceed.wait(10):
                    raise AssertionError('Test did not release the held POST.')
            if provider.mode == 'disconnect':
                raise ConnectionResetError('test drop after headers reached the server')
            if provider.mode == 'http-error':
                status = 503
            result = {'task_id': f'job-{sequence}'} if provider.mode != 'missing-id' else {}
        elif path.endswith('/skills/key'):
            result = dict(status=1, custom_groups_in_effect=True,
                          custom_groups=[{'model': 'minimax-h3', 'group_ids': [1]}])
        elif path.endswith('/pricing'):
            route = dict(group_name='DMC-default', group_id=1, is_active=True, in_key_whitelist=True,
                         excluded_for_this_key=False, billing_method='按秒', input_image_free_count=5,
                         input_image_price=0, option_prices=[dict(param_name='resolution', option_value='768P', final_price=1)])
            result = dict(available_for_this_key=True, channel_groups=[route])
        elif '/query/video_generation/' in path:
            remote = path.rsplit('/', 1)[1]
            if not remote.startswith('job-'):
                status = 404
            result = {'task': {'id': remote, 'status': provider.status, 'content': {'url': 'https://media.invalid/clip'}}}
        elif path.startswith('/v1/skills/task-status?task_id='):
            result = {'is_final': True, 'cost': '6'}
        else:
            raise AssertionError(f'Unexpected test request: {method} {path}')
        body = json.dumps(result).encode()
        self.response = f'HTTP/1.1 {status} Test\r\nContent-Length: {len(body)}\r\n\r\n'.encode() + body

    def makefile(self, *args):
        return BytesIO(self.response)

    def close(self):
        pass


class H3CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.provider = Provider()
        self.output = threading.local()
        patches = [
            patch.object(clips, 'print', self.save_output, create=True),
            patch.object(http.client.HTTPSConnection, 'connect', lambda conn: self.provider.connect(conn)),
            patch.object(socket, 'getaddrinfo', side_effect=AssertionError('Network forbidden')),
            patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden')),
            patch.dict(os.environ, {'AGENT_MOTION_H3_KEY': 'offline-fixture', 'NO_PROXY': '*', 'no_proxy': '*'}),
        ]
        for guard in patches:
            guard.start()
            self.addCleanup(guard.stop)
        # Pre-upgrade database with compiled jobs. Billing and recovery tests
        # can run using just Python's standard library on every CI platform.
        with contextlib.closing(sqlite3.connect(self.work / 'jobs.sqlite3')) as db, db:
            db.execute('CREATE TABLE jobs (shot TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, provider TEXT, '
                       'state TEXT NOT NULL, remote TEXT UNIQUE, start_ms INTEGER, end_ms INTEGER, '
                       'payload BLOB NOT NULL, file_sha256 TEXT)')
            for shot in ('A', 'B', 'C'):
                db.execute('INSERT INTO jobs VALUES (?,?,?,?,NULL,0,6000,?,NULL)',
                           (shot, shot + '-fingerprint', 'H3/DMC', 'ready', b'{"duration":6,"content":[{}]}'))

    def save_output(self, value):
        self.output.result = json.loads(value)

    def cli(self, action, shot, *flags):
        clips.main([action, shot, '--work', str(self.work), *flags])
        return self.output.result

    def submit(self, shot, *more):
        return self.cli('submit', shot, '--approve', shot + '-fingerprint', '--max-cost', '6', *more)

    def recover(self, shot, *flags):
        return self.cli('recover', shot, '--approve', shot + '-fingerprint', *flags)

    def clear(self, token):
        return self.recover('A', '--confirm-not-accepted', '--attempt', str(token),
                            '--reason', 'Fixture account confirmed that no order was accepted.')

    def test_success_and_terminal_status_free_a_slot(self):
        self.assertEqual(self.submit('A')['remote'], 'job-1')
        self.assertEqual(self.submit('A')['remote'], 'job-1')
        self.submit('B')
        with self.assertRaisesRegex(ValueError, 'Two jobs'):
            self.submit('C')
        self.provider.status = 'failed'
        self.assertEqual(self.cli('status', 'A')['state'], 'failed')
        self.assertEqual(self.submit('A')['state'], 'failed')
        self.assertEqual(self.submit('C')['remote'], 'job-3')
        self.assertEqual(self.provider.posts, 3)

    def test_unsent_and_over_budget_do_not_reserve(self):
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            self.cli('submit','A','--approve','A-fingerprint','--max-cost','5')
        self.assertEqual(self.cli('receipt','A')['history'], [])
        self.provider.mode = 'dns'
        for shot in ('A', 'B'):
            with self.assertRaises(h3_service.SubmissionNotSent):
                self.submit(shot)
            result = self.cli('receipt',shot)
            self.assertEqual(result['state'], 'ready')
            self.assertEqual(result['history'][-1]['outcome'], 'not_sent')
        self.assertEqual(self.provider.posts, 0)
        self.provider.mode = 'success'
        self.submit('A')
        self.submit('C')
        self.assertEqual(self.provider.posts, 2)

    def test_ambiguous_requests_require_account_reconciliation(self):
        self.provider.mode = 'disconnect'
        with self.assertRaisesRegex(ValueError, 'unknown'):
            self.submit('A')
        token = self.submit('A')['attempt']
        self.provider.mode = 'http-error'
        with self.assertRaisesRegex(ValueError,'unknown'):
            self.submit('B')
        self.assertEqual(self.provider.posts, 2)
        with self.assertRaisesRegex(ValueError, 'Two jobs'):
            self.submit('C')
        with self.assertRaisesRegex(ValueError,'Attempt changed'):
            self.clear(token+10)
        self.assertEqual(self.clear(token)['state'], 'released')
        self.assertEqual(self.clear(token)['attempt'], token)
        with self.assertRaisesRegex(ValueError,'retry-attempt'):
            self.submit('A')
        self.provider.mode = 'success'
        self.submit('C')
        self.provider.status = 'succeeded'
        self.assertEqual(self.recover('B','--task-id','job-2')['state'],'succeeded')
        self.assertEqual(self.submit('A','--retry-attempt',str(token))['remote'],'job-4')
        history = self.cli('receipt','A')['history']
        self.assertEqual([v['outcome'] for v in history], ['confirmed_not_accepted','accepted'])
        self.assertIn('account confirmed',history[0]['note'])
        self.assertEqual(self.provider.posts, 4)

    def test_recover_an_existing_or_missing_id(self):
        self.provider.mode = 'missing-id'
        with self.assertRaisesRegex(ValueError, 'unknown'):
            self.submit('A')
        with self.assertRaises(ValueError):
            self.recover('A','--task-id','absent')
        self.provider.status = 'unexpected'
        with self.assertRaisesRegex(ValueError,'Unrecognized'):
            self.recover('A','--task-id','job-1')
        self.assertIsNone(self.cli('receipt','A')['remote'])
        self.provider.status = 'processing'
        self.assertEqual(self.recover('A','--task-id','job-1')['state'],'processing')
        self.assertEqual(self.recover('A','--task-id','job-1')['remote'],'job-1')
        with self.assertRaisesRegex(ValueError,'different'):
            self.recover('A','--task-id','job-2')
        self.assertEqual(self.provider.posts, 1)

    def test_released_retry_cannot_be_bought_by_a_stale_command_after_dns_failure(self):
        self.provider.mode = 'disconnect'
        with self.assertRaisesRegex(ValueError, 'unknown'):
            self.submit('A')
        original = self.cli('receipt', 'A')['attempt']
        self.clear(original)
        self.provider.mode = 'dns'
        with self.assertRaises(h3_service.SubmissionNotSent):
            self.submit('A', '--retry-attempt', str(original))
        row = self.cli('receipt', 'A')
        self.assertEqual(row['state'], 'released')
        self.assertEqual([item['outcome'] for item in row['history']], ['confirmed_not_accepted', 'not_sent'])
        self.provider.mode = 'success'
        with self.assertRaisesRegex(ValueError, 'retry-attempt'):
            self.submit('A')
        with self.assertRaisesRegex(ValueError, 'retry-attempt'):
            self.submit('A', '--retry-attempt', str(original))
        self.assertEqual(self.submit('A', '--retry-attempt', str(row['attempt']))['remote'], 'job-2')

    def test_invalid_local_key_stays_private_and_creates_no_order(self):
        with patch.dict(os.environ, {'AGENT_MOTION_H3_KEY': 'private-test-fragment\ntrailing'}):
            with self.assertRaisesRegex(ValueError, 'valid AGENT_MOTION_H3_KEY') as error:
                self.submit('A')
        self.assertNotIn('private-test-fragment', str(error.exception))
        self.assertEqual(self.cli('receipt', 'A')['state'], 'ready')
        self.assertEqual(self.provider.posts, 0)

    def test_successful_fetch_and_final_charge_are_repeatable(self):
        self.submit('A')
        self.provider.status = 'succeeded'
        def local_download(url, destination):
            self.assertEqual(url, 'https://media.invalid/clip')
            destination.write_bytes(b'offline fake media')
        info = {'streams':[{'width':1024,'height':768,'duration':'6.0'}],
                'format':{'duration':'6.0'},'has_audio':True}
        with patch.object(h3_service, 'download', side_effect=local_download) as download, \
                patch.object(clips, 'media_info', return_value=info):
            first = self.cli('fetch','A')
            self.assertEqual(first['state'],'downloaded')
            self.assertTrue(first['picture_covers_window'])
            self.assertEqual(self.cli('fetch','A')['file_sha256'],first['file_sha256'])
            self.assertEqual(download.call_count,1)
        self.assertEqual(self.cli('charges','A')['actual_cost'],'6')
        self.assertEqual(self.submit('A')['state'],'downloaded')
        self.assertEqual(self.provider.posts,1)

    def test_crashed_submit_releases_process_lock_but_keeps_ledger_reservation(self):
        worker = subprocess.run([sys.executable, '-B', __file__, '--crash-fixture', str(self.work)],
                                timeout=10, capture_output=True)
        self.assertEqual(worker.returncode, 73, worker.stderr)
        row = self.cli('receipt','A')
        self.assertEqual(row['state'], 'submission_unknown')
        self.assertEqual(self.submit('A')['attempt'], row['attempt'])
        self.recover('A', '--task-id', 'job-reconciled')
        self.assertEqual(self.submit('A')['remote'], 'job-reconciled')
        self.assertEqual(self.provider.posts, 0)

    def test_old_unknown_reservation_can_be_cleared(self):
        with contextlib.closing(sqlite3.connect(self.work / 'jobs.sqlite3')) as db, db:
            db.execute("UPDATE jobs SET state='submission_unknown' WHERE shot='A'")
        old = self.cli('receipt','A')
        self.assertGreater(old['attempt'],0)
        self.assertEqual(self.clear(old['attempt'])['state'], 'released')
        self.assertEqual(self.provider.posts, 0)

    def test_active_submit_blocks_manual_release(self):
        self.provider.mode = 'hold'
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.submit,'A')
            try:
                self.assertTrue(self.provider.entered.wait(5))
                pending = self.cli('receipt','A')
                self.assertEqual(self.submit('A')['state'], 'submission_unknown')
                with self.assertRaisesRegex(ValueError,'active submission'):
                    self.clear(pending['attempt'])
                with self.assertRaisesRegex(ValueError,'active submission'):
                    self.recover('A','--task-id','job-1')
            finally:
                self.provider.proceed.set()
            self.assertEqual(future.result(timeout=5)['remote'], 'job-1')
        self.assertEqual(self.provider.posts, 1)

    def test_two_shots_can_submit_together_but_a_third_cannot(self):
        self.provider.mode = 'hold'
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.submit, shot) for shot in ('A', 'B')]
            try:
                self.assertTrue(self.provider.two_started.wait(5))
                with self.assertRaisesRegex(ValueError, 'Two jobs'):
                    self.submit('C')
                self.assertEqual(self.cli('receipt', 'C')['history'], [])
            finally:
                self.provider.proceed.set()
            self.assertEqual({job.result(timeout=5)['remote'] for job in futures}, {'job-1','job-2'})
        self.assertEqual(self.provider.posts, 2)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--crash-fixture':
        # Exit after SQLite committed the reservation. Both service boundaries
        # are replaced; the child never contacts a model or payment service.
        with patch.object(h3_service, 'estimate', return_value=6), \
                patch.object(h3_service, 'api', side_effect=lambda *args: os._exit(73)):
            clips.main(['submit', 'A', '--work', sys.argv[2], '--approve', 'A-fingerprint', '--max-cost', '6'])
    else:
        unittest.main()
