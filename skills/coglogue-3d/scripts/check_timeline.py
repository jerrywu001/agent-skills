"""Validate a Coglogue-3d timeline, using only the Python standard library."""
import json
import math
import sys
from pathlib import Path

IDS = ['hook', 'reveal', 'mechanism', 'detail', 'system']


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def check(data):
    d = data['duration']
    require(number(d) and d > 0, 'invalid duration')
    for key in ('scenes', 'words'):
        rows = data[key]
        require(isinstance(rows, list) and rows, 'missing ' + key)
        last = 0
        for i, row in enumerate(rows):
            tag = f'{key}[{i}]'
            a, b = row['start'], row['end']
            require(number(a) and number(b) and 0 <= a < b <= d, tag + ': invalid range')
            if key == 'scenes':
                require(abs(a-last) < 0.001, tag + ': gap or overlap')
            else:
                require(isinstance(row['word'], str) and row['word'].strip(), tag + ': empty word')
                require(a >= last - 0.001, tag + ': unordered or overlapping words')
            last = b
        if key == 'scenes':
            require([r['id'] for r in rows] == IDS, 'incorrect scene IDs or order')
            require(abs(last-d) < 0.001, 'scenes do not cover duration')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: check_timeline.py timeline.json')
    try:
        check(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f'Invalid timeline: {exc}')
    print('Timeline OK')
