"""Synthetic timeline tests only; no video rendering or media access."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'check_timeline.py'
SPEC = importlib.util.spec_from_file_location('cutaway_timeline_check', SCRIPT)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


def fixture():
    return {
        'duration': 5,
        'scenes': [
            {'id': name, 'start': index, 'end': index + 1}
            for index, name in enumerate(CHECKER.IDS)
        ],
        'words': [
            {'word': 'fixture', 'start': 0.1, 'end': 0.4},
            {'word': 'example', 'start': 1.0, 'end': 1.3},
        ],
    }


class TimelineTests(unittest.TestCase):
    def test_valid_five_scene_timeline(self):
        CHECKER.check(fixture())

    def test_boolean_duration_rejected(self):
        data = fixture()
        data['duration'] = True
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_nonfinite_duration_rejected(self):
        data = fixture()
        data['duration'] = float('nan')
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_wrong_scene_order_rejected(self):
        data = fixture()
        data['scenes'][0]['id'] = 'system'
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_scene_gap_rejected(self):
        data = fixture()
        data['scenes'][1]['start'] = 1.1
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_scene_overlap_rejected(self):
        data = fixture()
        data['scenes'][1]['start'] = 0.9
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_incomplete_coverage_rejected(self):
        data = fixture()
        data['scenes'][-1]['end'] = 4.9
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_empty_words_rejected(self):
        data = fixture()
        data['words'] = []
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_overlapping_words_rejected(self):
        data = fixture()
        data['words'][1]['start'] = 0.3
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_out_of_range_word_rejected(self):
        data = fixture()
        data['words'][-1]['end'] = 5.1
        with self.assertRaises(ValueError):
            CHECKER.check(data)

    def test_check_does_not_mutate_input(self):
        data = fixture()
        before = copy.deepcopy(data)
        CHECKER.check(data)
        self.assertEqual(data, before)

    def test_cli_success_and_invalid_json(self):
        with tempfile.TemporaryDirectory(prefix='cutaway-test-') as directory:
            path = Path(directory) / 'timeline.json'
            path.write_text(json.dumps(fixture()), encoding='utf-8')
            good = subprocess.run([sys.executable, '-B', str(SCRIPT), str(path)], text=True, capture_output=True, timeout=10)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn('Timeline OK', good.stdout)
            path.write_text('{', encoding='utf-8')
            bad = subprocess.run([sys.executable, '-B', str(SCRIPT), str(path)], text=True, capture_output=True, timeout=10)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('Invalid timeline', bad.stderr)


if __name__ == '__main__':
    unittest.main()
