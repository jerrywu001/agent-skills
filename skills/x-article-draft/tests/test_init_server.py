import importlib.util
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / 'scripts'))
import engagement_hook as hook

SERVER_PATH = SKILL_ROOT / 'scripts' / 'init_server.py'
spec = importlib.util.spec_from_file_location('x_article_init_server_tests', SERVER_PATH)
server_module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server_module
spec.loader.exec_module(server_module)


def tiny_png(marker=b'one'):
    # The server validates byte signatures/limits; browser rendering is covered separately.
    return b'\x89PNG\r\n\x1a\n' + marker


class LocalInitializerServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data_dir = self.root / 'skill-data'
        self.ui_dir = self.root / 'ui'
        self.ui_dir.mkdir()
        (self.ui_dir / 'index.html').write_text('<h1>本地初始化器</h1>', encoding='utf-8')
        (self.ui_dir / 'styles.css').write_text('body{}', encoding='utf-8')
        (self.ui_dir / 'app.js').write_text("fetch('/api/config')", encoding='utf-8')
        self.server = server_module.InitServer(('127.0.0.1', 0), server_module.Handler, self.data_dir, self.ui_dir)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]
        self.origin = f'http://127.0.0.1:{self.port}'
        self.url = self.origin + '/'

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def request(self, path, *, method='GET', body=None, content_type=None, origin=True, host=True):
        headers = {}
        headers['Host'] = f'127.0.0.1:{self.port}' if host else 'example.invalid'
        if origin:
            headers['Origin'] = self.origin
        if content_type:
            headers['Content-Type'] = content_type
        request = urllib.request.Request(self.origin + path, data=body, method=method, headers=headers)
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(request, timeout=3) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read()

    def json_request(self, path, *, method='POST', payload=None, origin=True):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
        status, _, raw = self.request(path, method=method, body=body,
                                      content_type='application/json', origin=origin)
        return status, json.loads(raw.decode('utf-8'))

    def stage(self, data=None, *, content_type='image/png', origin=True):
        status, _, raw = self.request('/api/stage', method='POST', body=data or tiny_png(),
                                      content_type=content_type, origin=origin)
        return status, json.loads(raw.decode('utf-8'))

    def test_server_binds_loopback_and_serves_only_fixed_ui_routes(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        status, headers, body = self.request('/')
        self.assertEqual(status, 200)
        self.assertIn('本地初始化器', body.decode('utf-8'))
        self.assertEqual(headers.get('X-Frame-Options'), 'DENY')
        self.assertIn("connect-src 'self'", headers.get('Content-Security-Policy'))
        status, _, _ = self.request('/', host=False)
        self.assertEqual(status, 403)
        status, _, body = self.request('/../engagement-hook.json')
        self.assertEqual(status, 404)
        self.assertNotIn('engagement-hook.json', body.decode('utf-8'))

    def test_initial_config_is_disabled_and_has_no_written_config_file(self):
        status, data = self.json_request('/api/config', method='GET')
        self.assertEqual(status, 200)
        self.assertFalse(data['enabled'])
        self.assertFalse(data['saved'])
        self.assertIsNone(data['image'])
        self.assertFalse((self.data_dir / 'engagement-hook.json').exists())

    def test_rejects_wrong_origin_host_and_mime_before_writing(self):
        status, result = self.stage(origin=False)
        self.assertEqual(status, 403)
        self.assertEqual(result['code'], 'origin_rejected')
        status, _, raw = self.request('/api/stage', method='POST', body=tiny_png(),
                                      content_type='image/png', host=False)
        self.assertEqual(status, 403)
        status, result = self.stage(content_type='image/jpeg')
        self.assertEqual(status, 400)
        self.assertEqual(result['code'], 'invalid_request')
        status, result = self.stage(data=b'not image')
        self.assertEqual(status, 400)
        self.assertFalse(self.data_dir.exists())

    def test_stages_and_atomically_saves_or_replaces_managed_image(self):
        status, first = self.stage(tiny_png(b'first'))
        self.assertEqual(status, 201)
        status, saved1 = self.json_request('/api/save', payload={
            'enabled': True, 'copy': '自然收尾', 'image_token': first['token'], 'remove_image': False,
        })
        self.assertEqual(status, 200)
        old_name = saved1['image']['filename']
        old_path = self.data_dir / old_name
        self.assertTrue(old_path.exists())
        self.assertEqual(hook.read_config(self.data_dir)['copy'], '自然收尾')

        status, second = self.stage(tiny_png(b'second'))
        self.assertEqual(status, 201)
        status, saved2 = self.json_request('/api/save', payload={
            'enabled': True, 'copy': '更新后的文案', 'image_token': second['token'], 'remove_image': False,
        })
        self.assertEqual(status, 200)
        self.assertNotEqual(saved2['image']['filename'], old_name)
        self.assertFalse(old_path.exists())
        self.assertEqual(hook.read_config(self.data_dir)['copy'], '更新后的文案')
        images = list(self.data_dir.glob('engagement-hook-*'))
        self.assertEqual(len(images), 1)

        status, saved3 = self.json_request('/api/save', payload={
            'enabled': False, 'copy': '保留文案但关闭', 'image_token': None, 'remove_image': True,
        })
        self.assertEqual(status, 200)
        self.assertIsNone(saved3['image'])
        self.assertFalse((self.data_dir / saved2['image']['filename']).exists())

    def test_failed_config_commit_preserves_existing_image_and_settings(self):
        data = tiny_png(b'previous')
        self.data_dir.mkdir()
        filename = 'engagement-hook-' + ('b' * 32) + '.png'
        (self.data_dir / filename).write_bytes(data)
        previous = {'schema_version': 1, 'enabled': True, 'copy': '原设置', 'image': {
            'filename': filename, 'mime_type': 'image/png', 'bytes': len(data),
            'sha256': __import__('hashlib').sha256(data).hexdigest(),
        }}
        hook.atomic_write_config(self.data_dir, previous)
        status, staged = self.stage(tiny_png(b'new'))
        self.assertEqual(status, 201)
        config_before = (self.data_dir / 'engagement-hook.json').read_bytes()
        with mock.patch.object(server_module, 'atomic_write_config', side_effect=OSError('controlled test')):
            status, _, _ = self.request('/api/save', method='POST',
                body=json.dumps({'enabled': True, 'copy': '新设置', 'image_token': staged['token'], 'remove_image': False}).encode(),
                content_type='application/json')
        self.assertEqual(status, 500)
        self.assertEqual((self.data_dir / 'engagement-hook.json').read_bytes(), config_before)
        self.assertTrue((self.data_dir / filename).exists())
        self.assertEqual(hook.read_config(self.data_dir)['copy'], '原设置')

    def test_malformed_config_is_never_overwritten(self):
        self.data_dir.mkdir()
        config_path = self.data_dir / 'engagement-hook.json'
        config_path.write_text('not-json', encoding='utf-8')
        original = config_path.read_bytes()
        status, result = self.json_request('/api/save', payload={
            'enabled': False, 'copy': '', 'image_token': None, 'remove_image': False,
        })
        self.assertEqual(status, 400)
        self.assertEqual(config_path.read_bytes(), original)
        self.assertEqual(result['code'], 'invalid_request')

    def test_symlinked_stage_is_not_read_or_saved(self):
        status, staged = self.stage(tiny_png(b'stage'))
        self.assertEqual(status, 201)
        stage_path = self.data_dir / '.staged' / (staged['token'] + '.stage')
        stage_path.unlink()
        external = self.root / 'outside.png'
        external.write_bytes(tiny_png(b'external'))
        stage_path.symlink_to(external)
        status, result = self.json_request('/api/save', payload={
            'enabled': True, 'copy': '', 'image_token': staged['token'], 'remove_image': False,
        })
        self.assertEqual(status, 400)
        self.assertFalse((self.data_dir / 'engagement-hook.json').exists())
        self.assertTrue(external.exists())

    def test_staging_route_does_not_accept_traversal_token(self):
        status, result = self.json_request('/api/stage/../../engagement-hook.json', method='DELETE')
        self.assertEqual(status, 404)
        self.assertEqual(result['code'], 'not_found')


if __name__ == '__main__':
    unittest.main()
