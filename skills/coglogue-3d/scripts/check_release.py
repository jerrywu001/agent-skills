"""Check a completed Coglogue production build, not the live .next/dev tree."""
from pathlib import Path
import sys


MARKERS = ('coglogue:review:', 'cog-review-', '审片台', 'Review desk', 'review-desk')


def check(root):
    if not (root / 'BUILD_ID').is_file():
        raise ValueError('missing production BUILD_ID; run next build first')
    for folder in ('static', 'server'):
        scanned = 0
        for path in (root / folder).rglob('*'):
            if not path.is_file():
                continue
            # Server-only maps may list the original dead conditional import.
            if path.suffix == '.map' and folder == 'server':
                continue
            if path.suffix not in {'.js', '.mjs', '.css', '.html', '.rsc', '.json', '.map', '.body'}:
                continue
            data = path.read_bytes()
            if any(m.encode() in data or m in path.name for m in MARKERS):
                raise ValueError(f'development review marker in {path}')
            scanned += path.suffix in ('.js', '.mjs')
        if not scanned:
            raise ValueError(f'missing JavaScript bundles under {root / folder}')
    print('Production assets and server output: no Coglogue review desk markers')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        sys.exit('usage: check_release.py [path/to/.next]')
    try:
        check(Path(sys.argv[1] if len(sys.argv) == 2 else '.next'))
    except (OSError, ValueError) as err:
        sys.exit(f'Release check failed: {err}')
