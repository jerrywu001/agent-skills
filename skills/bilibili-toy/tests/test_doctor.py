"""Offline regression tests for the vendored Toy checker; no platform calls."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'toy_doctor.py'


class ToyDoctorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='toy-doctor-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_doctor(self, path, expected_ok, *extra):
        result = subprocess.run(
            [sys.executable, '-B', str(SCRIPT), str(path), '--json', *extra],
            text=True, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0 if expected_ok else 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertIs(report['ok'], expected_ok)
        return report

    def valid_package(self):
        package = self.root / 'valid'
        (package / 'assets').mkdir(parents=True)
        (package / 'index.html').write_text(
            '<!doctype html><title>Fixture</title>'
            '<script src="./assets/app-a1b2c3.js"></script>'
            '<link rel="stylesheet" href="./assets/style-a1b2c3.css">', encoding='utf-8',
        )
        (package / 'assets/app-a1b2c3.js').write_text('void 0;', encoding='utf-8')
        (package / 'assets/style-a1b2c3.css').write_text('body{margin:0}', encoding='utf-8')
        return package

    def test_valid_relative_package(self):
        self.assertEqual(self.run_doctor(self.valid_package(), True)['findings'], [])

    def test_missing_resource_rejected(self):
        path = self.root / 'missing.html'
        path.write_text('<title>Fixture</title><img src="missing.png">', encoding='utf-8')
        report = self.run_doctor(path, False)
        self.assertTrue(any('not found' in f['message'] for f in report['findings']))

    def test_root_relative_resource_rejected(self):
        path = self.root / 'absolute.html'
        path.write_text('<title>Fixture</title><script src="/assets/app.js"></script>', encoding='utf-8')
        report = self.run_doctor(path, False)
        self.assertTrue(any('root-relative' in f['message'] for f in report['findings']))

    def test_oversized_entry_rejected(self):
        path = self.root / 'oversized.html'
        path.write_text('<title>Fixture</title>' + 'A' * (1024 * 1024), encoding='utf-8')
        report = self.run_doctor(path, False)
        self.assertTrue(any('entry index.html' in f['message'] for f in report['findings']))

    def test_unique_first_level_zip_is_warning_not_error(self):
        path = self.root / 'nested.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('dist/index.html', '<title>Fixture</title><script src="app.js"></script>')
            archive.writestr('dist/app.js', 'void 0;')
        report = self.run_doctor(path, True)
        self.assertTrue(any(f['severity'] == 'WARN' for f in report['findings']))
        self.assertFalse(any(f['severity'] == 'ERROR' for f in report['findings']))

    def test_underscore_slug_is_legal(self):
        self.run_doctor(self.valid_package(), True, '--slug', '_legal_1')

    def test_warning_only_does_not_mean_zero_findings(self):
        package = self.root / 'warning'
        package.mkdir()
        (package / 'index.html').write_text(
            '<title>Fixture</title><script src="app.js"></script>'
            '<link rel="stylesheet" href="style.css">', encoding='utf-8',
        )
        (package / 'app.js').write_text('void 0;', encoding='utf-8')
        (package / 'style.css').write_text('body{margin:0}', encoding='utf-8')
        report = self.run_doctor(package, True)
        self.assertTrue(any(f['severity'] == 'WARN' for f in report['findings']))


if __name__ == '__main__':
    unittest.main()
