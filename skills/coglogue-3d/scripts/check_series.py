"""Check a Coglogue episode's bilingual sentence timings from the project root."""
import json
import re
import sys
from pathlib import Path

from check_timeline import IDS, check, require


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def srt_time(seconds):
    minutes, ms = divmod(round(1000 * seconds), 60000)
    return f'{minutes // 60:02}:{minutes % 60:02}:{ms // 1000:02},{ms % 1000:03}'


def validate(slug):
    require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug), 'expected an episode slug')
    manifest = read_json(Path('.render') / slug / 'script.json')
    duration = manifest['lengthSeconds']
    starts = [s['start'] for s in manifest['scenes']] + [duration]
    require(len(starts) == len(IDS) + 1, 'expected five chapters')
    scenes = [dict(id=name, start=starts[i], end=starts[i + 1]) for i, name in enumerate(IDS)]
    cues = read_json(Path('src/lib') / f'{slug}-cues.json')
    ends = read_json(Path('src/lib') / f'{slug}-ends.json')
    for lang in ('zh', 'en'):
        text = manifest['scripts'][lang]
        require(len(text) == len(cues[lang]) == len(IDS), f'{lang}: chapter count mismatch')
        srt = (Path('public/media') / slug / f'{lang}.srt').read_text(encoding='utf-8-sig')
        blocks = re.split(r'\n\s*\n', srt.strip())
        require(len(blocks) == len(ends[lang]) == sum(map(len, text)), f'{lang}: sentence count mismatch')
        rows = []
        for ch, lines in enumerate(text):
            require(lines and len(lines) == len(cues[lang][ch]), f'{lang}: check chapter {ch + 1}')
            for line, start in zip(lines, cues[lang][ch]):
                i = len(rows)
                end = ends[lang][i]
                require(starts[ch] <= start < end <= starts[ch + 1], f'{lang}: cue {i + 1} outside chapter')
                expected = f'{i + 1}\n{srt_time(start)} --> {srt_time(end)}\n{line}'
                require(blocks[i] == expected, f'{lang}: SRT mismatch at cue {i + 1}')
                rows.append(dict(word=line, start=start, end=end))
        check(dict(duration=duration, scenes=scenes, words=rows))
        print(f'{slug} {lang}: {len(rows)} sentence cues, five chapters and SRT OK')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: check_series.py <slug>  (run from the Coglogue project root)')
    try:
        validate(sys.argv[1])
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        sys.exit(f'Invalid episode data: {exc}')
