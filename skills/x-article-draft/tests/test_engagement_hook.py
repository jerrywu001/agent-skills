import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / 'scripts'))
import engagement_hook as hook

COMPILER_PATH = SKILL_ROOT / 'scripts' / 'prepare_article.py'
spec = importlib.util.spec_from_file_location('prepare_article_hook_tests', COMPILER_PATH)
compiler_module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = compiler_module
spec.loader.exec_module(compiler_module)


def png_chunk(kind, payload):
    return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload) & 0xffffffff)


def tiny_png(red=30):
    return (b'\x89PNG\r\n\x1a\n'
            + png_chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 6, 0, 0, 0))
            + png_chunk(b'IDAT', zlib.compress(bytes([0, red, 90, 140, 255])))
            + png_chunk(b'IEND', b''))


class EngagementHookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data_dir = self.root / 'skill-data'
        self.article = self.root / 'article.md'
        self.article_text = '# 示例文章\n\n正文内容。\n'
        self.article.write_text(self.article_text, encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def save_config(self, enabled=False, copy='', image=None):
        config = {'schema_version': 1, 'enabled': enabled, 'copy': copy, 'image': image}
        hook.atomic_write_config(self.data_dir, config)

    def make_image_record(self, payload=None, token='a' * 32):
        payload = payload or tiny_png()
        filename = f'engagement-hook-{token}.png'
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / filename).write_bytes(payload)
        return {'filename': filename, 'mime_type': 'image/png', 'bytes': len(payload),
                'sha256': hashlib.sha256(payload).hexdigest()}

    def compile(self, *, without=False):
        return compiler_module.Compiler(
            self.article, self.article_text, run_id='hook-test', hook_data_dir=self.data_dir,
            without_engagement_hook=without,
        ).compile()

    def test_missing_settings_are_disabled_without_creating_skill_data(self):
        result = self.compile()
        self.assertTrue(result['ready'], result['issues'])
        self.assertFalse(result['engagement_hook']['appended'])
        self.assertFalse(self.data_dir.exists())
        self.assertEqual(result['body_html'], '<p>正文内容。</p>')

    def test_enabled_hook_appends_escaped_copy_then_native_image_without_changing_source(self):
        image = self.make_image_record()
        self.save_config(True, '继续聊聊 <script>\n第二行', image)
        original = self.article.read_text(encoding='utf-8')
        result = self.compile()
        self.assertTrue(result['ready'], result['issues'])
        self.assertEqual(result['source_sha256'], hashlib.sha256(self.article_text.encode()).hexdigest())
        self.assertEqual(self.article.read_text(encoding='utf-8'), original)
        self.assertIn('继续聊聊 &lt;script&gt;<br />第二行', result['body_html'])
        self.assertNotIn('<script>', result['body_html'])
        self.assertTrue(result['body_html'].endswith('<p>⟦XAMD:hook-test:0001⟧</p>'))
        self.assertEqual([item['kind'] for item in result['components']], ['image'])
        self.assertEqual(result['components'][0]['alt'], '文章结尾引导配图')
        self.assertEqual(result['engagement_hook']['image']['sha256'], image['sha256'])
        self.assertTrue(result['engagement_hook']['appended'])

    def test_disabled_hook_does_not_append_anything(self):
        image = self.make_image_record()
        self.save_config(False, '这段设置暂不使用', image)
        result = self.compile()
        self.assertTrue(result['ready'], result['issues'])
        self.assertEqual(result['components'], [])
        self.assertEqual(result['body_html'], '<p>正文内容。</p>')
        self.assertEqual(result['engagement_hook']['reason'], 'disabled')

    def test_per_article_override_skips_even_invalid_settings(self):
        self.data_dir.mkdir(parents=True)
        (self.data_dir / 'engagement-hook.json').write_text('broken', encoding='utf-8')
        result = self.compile(without=True)
        self.assertTrue(result['ready'], result['issues'])
        self.assertFalse(result['components'])
        self.assertEqual(result['engagement_hook']['reason'], 'per-article-override')

    def test_invalid_settings_fail_closed_and_do_not_silently_omit(self):
        self.data_dir.mkdir(parents=True)
        (self.data_dir / 'engagement-hook.json').write_text('{bad json', encoding='utf-8')
        result = self.compile()
        self.assertFalse(result['ready'])
        self.assertTrue(any(issue['code'] == 'engagement-hook-settings-invalid' for issue in result['issues']))
        self.assertEqual(result['engagement_hook']['reason'], 'invalid-settings')

    def test_enabled_empty_hook_is_rejected(self):
        with self.assertRaises(hook.HookConfigError):
            hook.validate_config({'schema_version': 1, 'enabled': True, 'copy': '  ', 'image': None}, self.data_dir)

    def test_image_mime_is_checked_against_bytes(self):
        with self.assertRaises(hook.HookConfigError):
            hook.inspect_image_bytes(tiny_png(), 'image/jpeg')

    def test_oversized_and_unknown_images_are_rejected(self):
        with self.assertRaises(hook.HookConfigError):
            hook.inspect_image_bytes(b'\x89PNG\r\n\x1a\n' + b'x' * hook.MAX_IMAGE_BYTES)
        with self.assertRaises(hook.HookConfigError):
            hook.inspect_image_bytes(b'not an image')

    def test_image_symlink_and_digest_mismatch_are_rejected(self):
        image = self.make_image_record()
        self.save_config(False, '', image)
        actual = self.data_dir / image['filename']
        actual.unlink()
        external = self.root / 'outside.png'
        external.write_bytes(tiny_png())
        actual.symlink_to(external)
        with self.assertRaises(hook.HookConfigError):
            hook.read_config(self.data_dir)
        actual.unlink()
        actual.write_bytes(tiny_png(red=31))
        with self.assertRaises(hook.HookConfigError):
            hook.read_config(self.data_dir)

    def test_config_and_data_directory_symlinks_are_rejected(self):
        self.data_dir.mkdir()
        outside = self.root / 'outside.json'
        outside.write_text('{"schema_version":1,"enabled":false,"copy":"","image":null}', encoding='utf-8')
        config_path = self.data_dir / 'engagement-hook.json'
        config_path.symlink_to(outside)
        with self.assertRaises(hook.HookConfigError):
            hook.read_config(self.data_dir)
        config_path.unlink()
        data_link = self.root / 'data-link'
        data_link.symlink_to(self.data_dir, target_is_directory=True)
        with self.assertRaises(hook.HookConfigError):
            hook.read_config(data_link)

    def test_copy_limit_uses_utf16_and_controls_are_rejected(self):
        hook.validate_copy('a' * 1000)
        with self.assertRaises(hook.HookConfigError):
            hook.validate_copy('😀' * 501)
        with self.assertRaises(hook.HookConfigError):
            hook.validate_copy('text\x00')

    def test_duplicate_json_keys_are_rejected(self):
        self.data_dir.mkdir(parents=True)
        (self.data_dir / 'engagement-hook.json').write_text(
            '{"schema_version":1,"enabled":false,"enabled":true,"copy":"","image":null}', encoding='utf-8')
        with self.assertRaises(hook.HookConfigError):
            hook.read_config(self.data_dir)


if __name__ == '__main__':
    unittest.main()
