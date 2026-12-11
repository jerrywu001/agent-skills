import json
from pathlib import Path
import re
import stat
import sys
import tempfile
import unittest
import unicodedata
import warnings
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from archive_utils import ArchiveError, checked_entries
from safe_unpack import unpack
from preflight_zip import inspect
from fetch_official_docs import MAX_BYTES, URL, readable, save_docs


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.archive = self.work / 'input.zip'
        self.dest = self.work / 'unpacked'

    def make_zip(self, items):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.archive, 'w', zipfile.ZIP_DEFLATED) as z:
                for name, data in items:
                    z.writestr(name, data)
        return self.archive

    def reject(self, items):
        self.make_zip([('SKILL.md', '# Safe root'), *items])
        with self.assertRaises(ArchiveError):
            unpack(self.archive, self.dest)
        self.assertFalse(self.dest.exists())

    def test_unpack_normal(self):
        self.make_zip([('official/SKILL.md', '# Official example'), ('official/ref.md', 'reference')])
        result = unpack(self.archive, self.dest)
        self.assertEqual(result['status'], 'UNPACKED_NOT_EXECUTED')
        self.assertEqual((self.dest / 'official/ref.md').read_text(), 'reference')

    def test_no_overwrite(self):
        self.make_zip([('SKILL.md', 'new')])
        self.dest.mkdir()
        (self.dest / 'keep').write_text('original')
        with self.assertRaises(ArchiveError):
            unpack(self.archive, self.dest)
        self.assertEqual((self.dest / 'keep').read_text(), 'original')

    def test_traversal(self):
        self.reject([('../escape', 'x')])
        self.assertFalse((self.work / 'escape').exists())

    def test_internal_dotdot(self):
        self.reject([('a/../escape', 'x')])

    def test_absolute(self):
        self.reject([('/escape', 'x')])

    def test_backslash(self):
        self.reject([('a\\escape', 'x')])

    def test_drive_path(self):
        self.reject([('C:/escape', 'x')])

    def test_symlink(self):
        info = zipfile.ZipInfo('link')
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.reject([(info, '../escape')])

    def test_duplicate(self):
        self.reject([('same', 'a'), ('same', 'b')])

    def test_case_collision(self):
        self.reject([('Same', 'a'), ('same', 'b')])

    def test_unicode_collision(self):
        name = 'café.md'
        self.reject([(name, 'a'), (unicodedata.normalize('NFD', name), 'b')])

    def test_file_as_parent(self):
        self.reject([('folder', 'file'), ('folder/child.md', 'child')])

    def test_device_name(self):
        self.reject([('CON.txt', 'x')])

    def test_trailing_dot(self):
        self.reject([('name.', 'x')])

    def test_hash_mismatch(self):
        self.make_zip([('SKILL.md', '#')])
        with self.assertRaises(ArchiveError):
            unpack(self.archive, self.dest, '0' * 64)
        self.assertFalse(self.dest.exists())

    def test_size_limit(self):
        self.make_zip([('SKILL.md', '#' * 50)])
        with self.assertRaises(ArchiveError):
            unpack(self.archive, self.dest, max_uncompressed=10)
        self.assertFalse(self.dest.exists())

    def test_no_skill(self):
        self.make_zip([('index.html', '<html></html>')])
        with self.assertRaises(ArchiveError):
            unpack(self.archive, self.dest)

    def test_crc_failure_before_final_destination(self):
        with zipfile.ZipFile(self.archive, 'w', zipfile.ZIP_STORED) as z:
            z.writestr('SKILL.md', 'CRC_TEST_PAYLOAD')
        raw = bytearray(self.archive.read_bytes())
        offset = raw.index(b'CRC_TEST_PAYLOAD')
        raw[offset] ^= 1
        self.archive.write_bytes(raw)
        with self.assertRaises(zipfile.BadZipFile):
            unpack(self.archive, self.dest)
        self.assertFalse(self.dest.exists())

    def test_destination_symlink_not_followed(self):
        self.make_zip([('SKILL.md', '#')])
        elsewhere = self.work / 'elsewhere'
        elsewhere.mkdir()
        self.dest.symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaises(ArchiveError):
            unpack(self.archive, self.dest)
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_entry_count_limit(self):
        self.make_zip([('SKILL.md', '#'), ('a.md', 'a')])
        with zipfile.ZipFile(self.archive) as z:
            with self.assertRaises(ArchiveError):
                checked_entries(z, max_files=1)

    def test_script_not_executed(self):
        self.make_zip([('SKILL.md', '#'), ('run.py', "raise RuntimeError('MUST NOT RUN')")])
        unpack(self.archive, self.dest)
        self.assertTrue((self.dest / 'run.py').is_file())

    def test_install_dir_not_workspace(self):
        self.make_zip([('SKILL.md', '#')])
        with self.assertRaises(ArchiveError):
            unpack(self.archive, ROOT / 'must-not-create-official')
        self.assertFalse((ROOT / 'must-not-create-official').exists())

    def test_encrypted_metadata(self):
        info = zipfile.ZipInfo('SKILL.md')
        info.flag_bits = 1
        archive = type('A', (), {'infolist': lambda self: [info]})()
        with self.assertRaises(ArchiveError):
            checked_entries(archive)

    def app(self, html, extra=()):
        self.make_zip([('index.html', html), *extra])
        return inspect(self.archive)

    def codes(self, result):
        return {f['code'] for f in result['findings']}

    def test_valid_app_is_not_official_pass(self):
        result = self.app('<style>body{color:red}</style><script src="app.js"></script>', [('app.js', '"use strict";')])
        self.assertEqual(result['status'], 'STRUCTURE_PREFLIGHT_ONLY')
        self.assertEqual(result['officialAudit'], 'NOT_RUN')
        self.assertFalse(result['findings'])

    def test_inline_script(self):
        self.assertIn('INLINE_SCRIPT', self.codes(self.app('<script>alert(1)</script>')))

    def test_inline_event(self):
        self.assertIn('INLINE_EVENT_ATTRIBUTE', self.codes(self.app('<button onclick="x()">x</button>')))

    def test_iframe(self):
        self.assertIn('EMBEDDED_DOCUMENT', self.codes(self.app('<iframe></iframe>')))

    def test_missing_resource(self):
        self.assertIn('MISSING_LOCAL_RESOURCE', self.codes(self.app('<img src="missing.png">')))

    def test_external_resource(self):
        self.assertIn('EXTERNAL_OR_SCHEME_URL', self.codes(self.app('<img src="https://example.com/x.png">')))

    def test_protocol_relative_resource(self):
        self.assertIn('EXTERNAL_OR_SCHEME_URL', self.codes(self.app('<script src="//example.com/x.js"></script>')))

    def test_escaped_local_reference(self):
        self.assertIn('RESOURCE_ESCAPES_PACKAGE', self.codes(self.app('<img src="%2e%2e/x.png">')))

    def test_nested_relative_reference(self):
        result = self.app('<link href="style.css" rel="stylesheet">', [('style.css', ''), ('views/a.html', '<script src="../app.js"></script>'), ('app.js', '')])
        self.assertFalse(result['findings'])

    def test_data_image(self):
        self.assertFalse(self.app('<img src="data:image/png;base64,AA==">')['findings'])

    def test_module_is_review_warning(self):
        result = self.app('<script src="app.js" type="module"></script>', [('app.js', '')])
        self.assertIn('MODULE_ENTRY', self.codes(result))
        self.assertEqual(result['status'], 'STRUCTURE_PREFLIGHT_ONLY')

    def test_download_link(self):
        self.assertIn('DOWNLOAD_LINK', self.codes(self.app('<a download href="#">save</a>')))

    def test_sensitive_file(self):
        self.assertIn('DEVELOPMENT_OR_SENSITIVE_FILE', self.codes(self.app('<p>app</p>', [('.env', 'DO_NOT_PRINT_CONTENT')])) )

    def test_missing_root(self):
        self.make_zip([('nested/index.html', '<p>x</p>')])
        self.assertIn('ROOT_ENTRY_MISSING', self.codes(inspect(self.archive)))

    def test_explicit_extension_policy(self):
        self.make_zip([('index.html', '<p>ok</p>'), ('extra.txt', 'x')])
        self.assertIn('EXPLICIT_EXTENSION_POLICY', self.codes(inspect(self.archive, allowed_extensions={'html'})))

    def test_explicit_size_policy(self):
        self.make_zip([('index.html', '<p>x</p>')])
        self.assertIn('EXPLICIT_SIZE_LIMIT', self.codes(inspect(self.archive, max_zip_mib=0.000001)))

    def test_doc_parser(self):
        html = '<html><head><script>SECRET_SCRIPT</script></head><body><h2>能力</h2><p>文字 <code>api()</code></p><a href="#s3">链接</a><pre><code>var x = 1;\nvar y = 2;</code></pre></body></html>'
        text = readable(html)
        self.assertNotIn('SECRET_SCRIPT', text)
        self.assertIn('## 能力', text)
        self.assertIn('`api()`', text)
        self.assertIn(URL + '#s3', text)
        self.assertIn('var x = 1;\nvar y = 2;', text)

    def test_local_doc_not_online(self):
        result = save_docs(self.work, b'<html><body><h1>Local fixture</h1></body></html>', False)
        self.assertFalse(result['onlineVerified'])
        self.assertEqual(result['source'], 'local-html-input')
        self.assertTrue((Path(result['directory']) / 'official.md').is_file())

    def test_login_page_not_current_document(self):
        with self.assertRaises(ValueError):
            save_docs(self.work, b'<html><body>Login required</body></html>', True)

    def test_doc_output_not_install_dir(self):
        with self.assertRaises(ValueError):
            save_docs(ROOT, b'<html><body>no</body></html>', False)

    def test_doc_size_cap(self):
        with self.assertRaises(ValueError):
            save_docs(self.work, b'x' * (MAX_BYTES + 1), False)

    def test_frontmatter(self):
        text = (ROOT / 'SKILL.md').read_text()
        fm = text.split('---', 2)[1]
        name = re.search(r'^name: (.+)$', fm, re.M).group(1)
        desc = re.search(r'^description: (.+)$', fm, re.M).group(1)
        self.assertEqual(name, ROOT.name)
        self.assertRegex(name, r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
        self.assertLessEqual(len(name), 64)
        self.assertTrue(0 < len(desc) <= 1024)

    def test_markdown_links(self):
        for file in ROOT.rglob('*.md'):
            for target in re.findall(r'\]\(([^)]+)\)', file.read_text()):
                if re.match(r'^(https?://|#)', target):
                    continue
                path = (file.parent / target.split('#', 1)[0]).resolve()
                self.assertTrue(path == ROOT or ROOT in path.parents, (file.name, target))
                self.assertTrue(path.exists(), (file.name, target))

    def test_no_personal_machine_paths(self):
        for file in ROOT.rglob('*'):
            if file.is_file() and file.suffix in ('.md', '.py', '.json'):
                self.assertNotRegex(file.read_text(), r'/Users/[A-Za-z0-9_.-]+/|/home/[A-Za-z0-9_.-]+/', file.name)

    def test_public_distribution_does_not_bundle_official_full_text(self):
        meta = json.loads((ROOT / 'references/source.json').read_text())
        self.assertEqual(meta['source'], URL)
        self.assertIs(meta['bundledOfficialSnapshot'], False)
        self.assertFalse((ROOT / 'references/official-doc.snapshot.md').exists())
        self.assertNotIn('bundledSnapshotSha256', meta)
        self.assertIn('not the full official document', meta['distributionNote'])


if __name__ == '__main__':
    unittest.main()
