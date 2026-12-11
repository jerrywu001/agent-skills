import http.client
import importlib.util
import io
import json
import socket
from contextlib import redirect_stdout
from unittest.mock import Mock, patch
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import review_server as review
from prepare_article import Compiler


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / 'article.md'
        self.image = self.root / 'cover.png'
        Image.new('RGB', (16, 8), 'white').save(self.image)
        self.source.write_text('# 一篇文章\n\n![图](cover.png)\n\n## 开始\n\n正文 <https://example.com>\n\n```js\n\tconsole.log("中文");\n```\n\n| A | B |\n|---|---|\n| 一 | 二 |\n', encoding='utf-8')
        self.manifest = self.root / 'manifest.json'
        self.compile()
        self.server = review.ReviewServer(('127.0.0.1', 0), review.Snapshot(self.manifest))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)
        self.tmp.cleanup()

    def compile(self):
        result = Compiler(self.source, self.source.read_text(), cover='cover.png', run_id='review-test', without_engagement_hook=True).compile()
        self.assertTrue(result['ready'], result['issues'])
        self.manifest.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')

    def request(self, method='GET', path='', value=None, origin=True, host=True):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        headers = {'Host': self.server.host if host else 'evil.test'}
        if origin:
            headers['Origin'] = 'http://' + self.server.host
        raw = None
        if value is not None:
            headers['Content-Type'] = 'application/json'
            raw = json.dumps(value).encode()
        connection.request(method, self.server.prefix + path, raw, headers)
        response = connection.getresponse()
        result = (response.status, response.read(), dict(response.getheaders()))
        connection.close()
        return result

    def approval(self):
        return {'action': 'approve-draft-only', 'review_id': self.server.snapshot.review_id}

    def test_preview_renders_content_and_never_confirms_by_get(self):
        status, body, headers = self.request()
        self.assertEqual(status, 200)
        text = body.decode()
        self.assertIn('<h1>一篇文章</h1>', text)
        self.assertIn('<h2>开始</h2>', text)
        self.assertIn('\tconsole.log(&quot;中文&quot;);', text)
        self.assertIn('<table>', text)
        self.assertNotIn('⟦XAMD:', text)
        self.assertNotIn(str(self.root), text)
        self.assertIn("script-src 'self'", headers['Content-Security-Policy'])
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertFalse(review.check_approval(self.manifest)['approved'])
        self.assertFalse(self.server.event.is_set())

    def test_explicit_confirmation_wakes_waiter_and_binds_exact_version(self):
        before = self.source.read_bytes()
        code, body, _ = self.request('POST', 'approve', self.approval())
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(body)['approved'])
        self.assertTrue(self.server.event.wait(.1))
        self.assertTrue(review.check_approval(self.manifest)['approved'])
        receipt_before = self.server.approval_path.read_bytes()
        self.assertEqual(self.request('POST', 'approve', self.approval())[0], 200)
        self.assertEqual(receipt_before, self.server.approval_path.read_bytes())
        self.assertEqual(self.source.read_bytes(), before)
        self.source.write_text(self.source.read_text() + '\n改动\n')
        self.assertFalse(self.server.status()['approved'])
        with self.assertRaises(review.ReviewError):
            review.check_approval(self.manifest)

    def test_wait_endpoint_delivers_phone_confirmation_to_waiting_agent(self):
        result = []
        def wait_for_phone():
            result.append(self.request(path='wait'))
        waiter = threading.Thread(target=wait_for_phone, daemon=True)
        waiter.start()
        self.assertEqual(self.request('POST', 'approve', self.approval())[0], 200)
        waiter.join(3)
        self.assertFalse(waiter.is_alive())
        self.assertEqual(result[0][0], 200)
        self.assertTrue(json.loads(result[0][1])['approved'])

    def test_approval_before_agent_then_receipt_sync_and_result_are_visible(self):
        self.assertEqual(self.request('POST', 'approve', self.approval())[0], 200)
        saved = self.server.approval_path.read_bytes()
        self.assertEqual(self.server.status()['sync_phase'], 'pending')
        review.receive_confirmation(self.manifest)
        self.assertEqual(self.server.status()['sync_phase'], 'received')
        task = review.record_progress(self.manifest, 'syncing')
        self.assertEqual(self.server.status()['sync_phase'], 'syncing')
        self.assertNotIn('attempt_id', self.server.status())
        with self.assertRaises(review.ReviewError):
            review.record_progress(self.manifest, 'syncing')
        with self.assertRaises(review.ReviewError):
            review.record_progress(self.manifest, 'completed', 'wrong-task', 'https://x.com/compose/articles/edit/123')
        url = 'https://x.com/compose/articles/edit/123'
        review.record_progress(self.manifest, 'completed', task['attempt_id'], url)
        self.assertEqual(self.server.status()['sync_phase'], 'completed')
        self.assertEqual(self.server.status()['draft_url'], url)
        self.assertEqual(review.receive_confirmation(self.manifest)['sync_phase'], 'completed')
        self.assertEqual(saved, self.server.approval_path.read_bytes())
        self.assertEqual(self.request('POST', 'sync', {'sync_phase': 'completed'})[0], 403)

    def test_dropped_approval_reply_does_not_lose_confirmation(self):
        original = review.Handler.send_json
        def drop_reply(handler, status, value):
            if handler.command == 'POST' and handler.route() == 'approve' and status == 200:
                handler.close_connection = True
                return
            return original(handler, status, value)
        with patch.object(review.Handler, 'send_json', drop_reply):
            with self.assertRaises(http.client.RemoteDisconnected):
                self.request('POST', 'approve', self.approval())
        self.assertTrue(review.check_approval(self.manifest)['approved'])
        review.receive_confirmation(self.manifest)
        self.assertEqual(json.loads(self.request(path='status')[1])['sync_phase'], 'received')

    def test_same_session_restart_preserves_qr_expiry_and_approval(self):
        self.request('POST', 'approve', self.approval())
        saved = self.server.approval_path.read_bytes()
        session = {'url': self.server.url, 'expires_at': self.server.expires, 'review_id': self.server.snapshot.review_id}
        qr, address = self.server.qr, self.server.server_address
        self.server.shutdown(); self.server.server_close(); self.thread.join(2)
        self.server = review.ReviewServer(address, review.Snapshot(self.manifest), session=session)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.assertEqual(self.server.url, session['url'])
        self.assertEqual(self.server.qr, qr)
        self.assertEqual(self.server.expires, session['expires_at'])
        self.assertTrue(self.server.status()['approved'])
        self.assertEqual(saved, self.server.approval_path.read_bytes())

    def test_sync_failure_keeps_approval_and_retry_requires_explicit_new_attempt(self):
        with self.assertRaises(review.ReviewError):
            review.record_progress(self.manifest, 'syncing')
        self.request('POST', 'approve', self.approval())
        old = review.record_progress(self.manifest, 'syncing')
        review.record_progress(self.manifest, 'failed', old['attempt_id'], message='上传中断，请回到原对话处理。')
        self.assertTrue(self.server.status()['approved'])
        self.assertEqual(self.server.status()['sync_phase'], 'failed')
        with self.assertRaises(review.ReviewError):
            review.record_progress(self.manifest, 'syncing')
        task = review.record_progress(self.manifest, 'syncing', retry=True)
        self.assertNotEqual(old['attempt_id'], task['attempt_id'])
        with self.assertRaises(review.ReviewError):
            review.record_progress(self.manifest, 'completed', old['attempt_id'], 'https://x.com/compose/articles/edit/123')
        with self.assertRaises(review.ReviewError):
            review.record_progress(self.manifest, 'completed', task['attempt_id'], 'https://evil.test/')
        self.assertEqual(self.server.status()['sync_phase'], 'syncing')

    def test_corrupt_progress_is_visible_and_does_not_reauthorize_or_reset(self):
        self.request('POST', 'approve', self.approval())
        path = self.root / 'review-sync.json'
        path.write_text('{broken')
        self.assertTrue(self.server.status()['approved'])
        self.assertEqual(self.server.status()['sync_phase'], 'unknown')
        with self.assertRaises(ValueError):
            review.record_progress(self.manifest, 'syncing')
        self.assertEqual(path.read_text(), '{broken')

    def test_startup_bind_failure_does_not_clear_existing_approval(self):
        self.request('POST', 'approve', self.approval())
        saved = self.server.approval_path.read_bytes()
        with patch.object(sys, 'argv', ['review_server.py', 'serve', '--manifest', str(self.manifest), '--host', '192.168.1.23']), \
             patch.object(review, 'ReviewServer', side_effect=OSError('port busy')), redirect_stdout(io.StringIO()):
            self.assertEqual(review.main(), 2)
        self.assertEqual(saved, self.server.approval_path.read_bytes())

    def test_new_confirmation_cannot_reuse_previous_sync_result(self):
        self.request('POST', 'approve', self.approval())
        task = review.record_progress(self.manifest, 'syncing')
        review.record_progress(self.manifest, 'completed', task['attempt_id'], 'https://x.com/compose/articles/edit/123')
        receipt = json.loads(self.server.approval_path.read_text())
        receipt['confirmed_at'] += 1
        review.atomic_json(self.server.approval_path, receipt)
        self.assertTrue(self.server.status()['approved'])
        self.assertEqual(self.server.status()['sync_phase'], 'pending')

    def test_bad_origin_host_and_wrong_version_do_not_approve(self):
        self.assertEqual(self.request('POST', 'approve', self.approval(), origin=False)[0], 403)
        self.assertEqual(self.request('POST', 'approve', self.approval(), host=False)[0], 403)
        self.assertEqual(self.request('POST', 'approve', {'action': 'publish', 'review_id': self.server.snapshot.review_id})[0], 400)
        self.assertEqual(self.request('POST', 'approve', {'action': 'approve-draft-only', 'review_id': 'other'})[0], 400)
        self.assertFalse(self.server.event.is_set())

    def test_only_token_scoped_fixed_assets_are_served(self):
        self.assertEqual(self.request(path='../../article.md')[0], 404)
        self.assertEqual(self.request(path='assets/' + '0' * 64)[0], 404)
        self.assertEqual(self.request(host=False)[0], 404)
        self.assertEqual(self.request(path='review.css')[0], 200)
        self.assertEqual(self.request(path='interaction.js')[0], 200)
        self.assertEqual(self.request(path='qr.png')[1][:8], b'\x89PNG\r\n\x1a\n')
        key = self.server.snapshot.cover
        status, raw, _ = self.request(path='assets/' + key)
        self.assertEqual(status, 200)
        self.assertEqual(raw, self.image.read_bytes())

    def test_changed_image_and_expiry_block_confirmation(self):
        Image.new('RGB', (16, 8), 'black').save(self.image)
        self.assertEqual(self.request('POST', 'approve', self.approval())[0], 409)
        self.assertEqual(self.server.status()['status'], 'stale')
        self.server.expires = time.time() - 1
        self.assertEqual(self.request()[0], 410)
        self.assertFalse(self.server.status()['approved'])

    def test_recompiled_source_invalidates_previous_confirmation(self):
        self.request('POST', 'approve', self.approval())
        self.source.write_text(self.source.read_text() + '\n新的段落。\n')
        self.compile()
        self.assertFalse(review.check_approval(self.manifest)['approved'])

    def test_invalid_and_executable_manifest_is_blocked(self):
        m = json.loads(self.manifest.read_text())
        m['body_html'] += '<script>fetch("https://evil.test")</script>'
        m['body_html_sha256'] = review.digest(m['body_html'])
        self.manifest.write_text(json.dumps(m))
        with self.assertRaises(review.ReviewError):
            review.Snapshot(self.manifest)

    def test_snapshot_retains_inline_code_and_escapes_title(self):
        m = json.loads(self.manifest.read_text())
        m['title'] = '<img onerror=bad>{{BODY}}'
        m['body_html'] += '<p><code>node --check</code></p>'
        m['body_html_sha256'] = review.digest(m['body_html'])
        self.manifest.write_text(json.dumps(m))
        snap = review.Snapshot(self.manifest)
        self.assertIn('<code>node --check</code>', snap.body)

    def test_confirmation_before_wait_is_reused_without_network_or_second_click(self):
        self.assertEqual(self.request('POST', 'approve', self.approval())[0], 200)
        before = self.server.approval_path.read_bytes()
        output = io.StringIO()
        with patch.object(sys, 'argv', ['review_server.py', 'wait', '--manifest', str(self.manifest), '--timeout', '5']), \
             patch.object(review.urllib.request, 'build_opener', side_effect=AssertionError('already approved: no network wait')), redirect_stdout(output):
            code = review.main()
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(output.getvalue())['approved'])
        self.assertEqual(self.server.approval_path.read_bytes(), before)

    def test_wait_deadline_on_older_python_socket_timeout_does_not_authorize(self):
        session = {'url': 'http://192.168.1.23:1234/r/test-token/', 'review_id': self.server.snapshot.review_id}
        (self.root / 'review-session.json').write_text(json.dumps(session))
        opener = Mock()
        opener.open.side_effect = socket.timeout('timed out')
        output = io.StringIO()
        with patch.object(sys, 'argv', ['review_server.py', 'wait', '--manifest', str(self.manifest), '--timeout', '1']), \
             patch.object(review.urllib.request, 'build_opener', return_value=opener), \
             patch.object(review.time, 'monotonic', side_effect=[0, 0, 0, 2]), redirect_stdout(output):
            code = review.main()
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(output.getvalue())['status'], 'timeout')
        self.assertFalse(review.check_approval(self.manifest)['approved'])

    def test_glass_theme_assets_and_template_do_not_mutate_approval(self):
        self.request('POST', 'approve', self.approval())
        before = self.server.approval_path.read_bytes()
        code, page, _ = self.request()
        self.assertEqual(code, 200)
        self.assertIn('id="themeToggle"', page.decode())
        self.assertIn('content="glass-3"', page.decode())
        self.assertNotIn('{{SCENE}}', page.decode())
        self.assertNotIn('{{THUMB}}', page.decode())
        self.assertEqual(self.request(path='theme.js')[0], 200)
        self.assertEqual(self.request(path='../../theme.js')[0], 404)
        self.assertEqual(self.server.approval_path.read_bytes(), before)

    def test_cli_requires_real_private_ipv4(self):
        for host in ('0.0.0.0', '127.0.0.1', '8.8.8.8', 'localhost', '169.254.1.2', '::1'):
            with self.assertRaises(review.ReviewError):
                review.local_host(host)
        self.assertEqual(review.local_host('192.168.1.23'), '192.168.1.23')


if __name__ == '__main__':
    unittest.main()
