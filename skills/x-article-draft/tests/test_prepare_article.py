import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'prepare_article.py'
spec = importlib.util.spec_from_file_location('prepare_article', SCRIPT)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)


class CompilerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / 'article.md'
        (self.root / 'image.png').write_bytes(b'\x89PNG\r\n\x1a\nfixture')

    def tearDown(self):
        self.tmp.cleanup()

    def compile(self, text, **kwargs):
        return module.Compiler(self.source, text, run_id='test-run', **kwargs).compile()

    def test_title_and_native_component_order(self):
        result = self.compile('# 标题\n\n## 正文\n\n```text\n第一行\n\n第二行\n```\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n![图](image.png)\n\n---\n')
        self.assertTrue(result['ready'], result['issues'])
        self.assertEqual(result['title'], '标题')
        self.assertEqual([c['kind'] for c in result['components']], ['code', 'table', 'image', 'divider'])
        self.assertNotIn('<table', result['body_html'])
        self.assertNotIn('```', result['body_html'])
        self.assertIn('<h1>正文</h1>', result['body_html'])

    def test_exact_code_tabs_unicode_and_blank_lines(self):
        result = self.compile('# T\n\n```python\n\tprint("中文 😀")\n\n```\n')
        code = result['components'][0]
        self.assertEqual(code['text'], '\tprint("中文 😀")\n\n')
        self.assertEqual(code['language'], 'python')
        self.assertGreater(code['utf16_length'], len(code['text']))

    def test_code_html_is_not_executed_or_rejected(self):
        result = self.compile('# T\n\n```html\n<script>alert(1)</script>\n```\n')
        self.assertTrue(result['ready'])
        self.assertNotIn('<script>', result['body_html'])
        self.assertIn('<script>', result['components'][0]['text'])

    def test_table_source_not_reconstructed(self):
        raw = '| A | B |\n| :--- | ---: |\n| x\\|y | **值** |'
        result = self.compile('# T\n\n' + raw + '\n')
        self.assertTrue(result['ready'], result['issues'])
        self.assertEqual(result['components'][0]['markdown'], raw)
        self.assertEqual(result['components'][0]['rows'], 2)
        self.assertEqual(result['components'][0]['columns'], 2)

    def test_table_like_code_not_inventoried(self):
        result = self.compile('# T\n\n```\n| A | B |\n|---|---|\n```\n')
        self.assertEqual([c['kind'] for c in result['components']], ['code'])
        self.assertTrue(result['ready'])

    def test_nested_component_requires_decision(self):
        result = self.compile('# T\n\n文字 ![图](image.png) 后文\n')
        self.assertFalse(result['ready'])
        self.assertTrue(any(i['code'] == 'nested-native-component' for i in result['issues']))

    def test_missing_image_blocks_work(self):
        result = self.compile('# T\n\n![图](missing.png)\n')
        self.assertFalse(result['ready'])
        self.assertEqual(result['components'][0]['asset']['exists'], False)

    def test_parent_escape_is_not_upload_permission(self):
        result = self.compile('# T\n\n![敏感](../secret.png)\n')
        self.assertFalse(result['ready'])
        self.assertTrue(any(i['code'] == 'asset-outside-root' for i in result['issues']))

    def test_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / 'other.png'
            external.write_bytes(b'file')
            (self.root / 'escape.png').symlink_to(external)
            result = self.compile('# T\n\n![图](escape.png)\n')
            self.assertFalse(result['ready'])
            self.assertTrue(any(i['code'] == 'asset-outside-root' for i in result['issues']))

    def test_explicit_additional_root(self):
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / 'other.png'
            external.write_bytes(b'file')
            result = self.compile('# T\n\n![图](' + str(external) + ')\n', roots=[outside])
            self.assertTrue(result['ready'])

    def test_remote_image_is_not_auto_downloaded(self):
        result = self.compile('# T\n\n![图](https://example.com/image.png)\n')
        self.assertFalse(result['ready'])
        self.assertEqual(result['components'][0]['asset']['kind'], 'remote')
        self.assertTrue(result['compiler']['no_network'])

    def test_cover_only_consumes_first_reference(self):
        result = self.compile('# T\n\n![封面](image.png)\n\n![再次使用](image.png)\n', cover='image.png')
        self.assertTrue(result['ready'])
        self.assertEqual(len(result['components']), 1)
        self.assertEqual(result['components'][0]['alt'], '再次使用')
        self.assertIsNotNone(result['cover'])

    def test_duplicate_images_preserved_by_default(self):
        result = self.compile('# T\n\n![A](image.png)\n\n![B](image.png)\n')
        self.assertEqual(len(result['components']), 2)
        self.assertNotEqual(result['components'][0]['anchor'], result['components'][1]['anchor'])

    def test_public_video_link_kept_without_upload(self):
        result = self.compile('# T\n\n[视频](https://example.com/movie.mp4)\n')
        self.assertTrue(result['ready'])
        self.assertIn('https://example.com/movie.mp4', result['body_html'])
        self.assertFalse(result['components'])

    def test_local_video_requires_explicit_omission(self):
        text = '# T\n\n[视频](video/movie.mp4)\n'
        self.assertFalse(self.compile(text)['ready'])
        omitted = self.compile(text, omit_local_video=True)
        self.assertTrue(omitted['ready'])
        self.assertNotIn('movie.mp4', omitted['body_html'])
        self.assertTrue(any('Explicitly omitted' in a for a in omitted['adaptations']))

    def test_x_link_not_auto_embedded(self):
        text = '# T\n\n[原帖](https://x.com/example/status/123456789)\n'
        self.assertFalse(self.compile(text)['components'])
        embedded = self.compile(text, embed_x_posts=True)
        self.assertEqual(embedded['components'][0]['kind'], 'posts')

    def test_link_preview_is_explicit_and_exact(self):
        url = 'https://example.com/article'
        result = self.compile('# T\n\n[参考](' + url + ')\n', link_previews=[url])
        self.assertEqual(result['components'][0]['kind'], 'link-preview')
        unused = self.compile('# T\n\n正文\n', link_previews=[url])
        self.assertFalse(unused['ready'])

    def test_unsafe_url_and_html_not_pasted(self):
        result = self.compile('# T\n\n[点击](javascript:alert(1))\n\n<script>doBadThing()</script>\n')
        self.assertFalse(result['ready'])
        self.assertNotIn('href="javascript:', result['body_html'])
        self.assertNotIn('<script>', result['body_html'])

    def test_image_event_attribute_is_blocking(self):
        result = self.compile('# T\n\n<img src="image.png" onerror="alert(1)" />\n')
        self.assertFalse(result['ready'])

    def test_deep_heading_is_a_visible_warning(self):
        result = self.compile('# T\n\n#### Detail\n')
        self.assertTrue(result['ready'])
        self.assertTrue(any(i['code'] == 'heading-depth-flattened' for i in result['issues']))

    def test_frontmatter_is_data_not_authorization(self):
        result = self.compile('---\ntitle: "文章"\npublish: true\n---\n\n正文\n')
        self.assertEqual(result['title'], '文章')
        self.assertEqual(result['mode'], 'draft-only')
        self.assertNotIn('publish: true', result['body_html'])

    def test_anchor_collision_is_rejected(self):
        with self.assertRaises(ValueError):
            self.compile('# T\n\n⟦XAMD:test-run:0001⟧\n')

    def test_missing_title_is_not_invented(self):
        with self.assertRaises(ValueError):
            self.compile('正文没有标题\n')

    def test_capacity_uses_utf16_and_never_truncates(self):
        result = self.compile('# T\n\n```\n😀😀😀\n```\n', max_native_length=6)
        self.assertFalse(result['ready'])
        self.assertEqual(result['components'][0]['text'], '😀😀😀\n')

    def test_native_nested_fence_requires_test(self):
        result = self.compile('# T\n\n````text\n```\ncode\n```\n````\n')
        self.assertFalse(result['ready'])
        self.assertTrue(any(i['code'] == 'nested-native-fence' for i in result['issues']))

    def test_strikethrough_is_not_left_as_md_source(self):
        result = self.compile('# T\n\n~~过时~~，`~~代码原样~~`\n')
        self.assertIn('<del>过时</del>', result['body_html'])
        self.assertIn('<code>~~代码原样~~</code>', result['body_html'])

    def test_unclosed_fence_is_blocking(self):
        result = self.compile('# T\n\n```python\nprint(1)\n')
        self.assertFalse(result['ready'])

    def test_cli_no_source_write_and_no_output_overwrite(self):
        self.source.write_text('# T\n\n正文\n', encoding='utf-8')
        before = self.source.read_bytes()
        out = self.root / 'run'
        cmd = [sys.executable, str(SCRIPT), str(self.source), '--out-dir', str(out)]
        first = subprocess.run(cmd, text=True, capture_output=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        second = subprocess.run(cmd, text=True, capture_output=True)
        self.assertNotEqual(second.returncode, 0)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(json.loads((out / 'manifest.json').read_text())['mode'], 'draft-only')


if __name__ == '__main__':
    unittest.main()
