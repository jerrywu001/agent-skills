"""Validate local bilingual cuts; no browser, downloads, TTS or media decoding."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from check_timeline import IDS, check, number, require


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def srt_time(seconds):
    minutes, ms = divmod(round(1000 * seconds), 60000)
    return f'{minutes // 60:02}:{minutes % 60:02}:{ms // 1000:02},{ms % 1000:03}'


def tracks(data):
    duration = data['lengthSeconds']
    require(type(duration) is int and duration >= 5, 'expected whole seconds, minimum 5')
    for field in ('motion', 'shots'):
        keys = data[field]
        require(len(keys) >= 2 and keys[0][0] == 0 and keys[-1][0] == duration, field + ': coverage')
        previous = -1
        for row in keys:
            require(isinstance(row, list) and all(map(number, row)), field + ': non-numeric value')
            require(row[0] > previous, field + ': key order')
            require((len(row) == 2 and row[1] >= 0) if field == 'motion' else
                    (len(row) in (7, 8) and row[4] > 0), field + ': invalid key')
            previous = row[0]


def validate(slug, fmt=None):
    require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug), 'expected an episode slug')
    require(fmt in (None, 'landscape', 'portrait'), 'unknown format')
    media = Path('public/media') / slug / (fmt or '')
    work = Path('.render') / slug / (fmt or '') / 'script.json'
    if fmt:
        data = read_json(Path('src/lib/editions') / f'{slug}-{fmt}.json')
        require(data['format'] == fmt, 'wrong cut in ' + fmt)
        tracks(data)
        plan = read_json(Path('episodes') / slug / f'{fmt}.json')
        effective = plan.copy()
        require(not plan.get('brandOutro') or 'closing' in data, 'missing branded ending')
        if 'closing' in data:
            require(plan.get('brandOutro', True) and set(data['closing']) == {'zh','en'}, 'unexpected or incomplete ending')
            tracks(plan)
            require(data['lengthSeconds'] > plan['lengthSeconds'], 'ending must extend the original cut')
            for field in ('motion','shots'):
                require(data[field][:-1] == plan[field], 'changed body: ' + field)
            effective.update({k:data[k] for k in ('lengthSeconds','motion','shots','closing')})
        require(all(data.get(k) == v for k, v in effective.items()), 'stale cut: plan changed')
        revision = hashlib.sha256(json.dumps(effective, sort_keys=True).encode())
        for lang in ('zh', 'en'):
            for ext in ('srt', 'mp3'):
                payload = (media / f'{lang}.{ext}').read_bytes()
                require(payload, f'{fmt}/{lang}: empty {ext}')
                revision.update(payload)
        require(data['revision'] == revision.hexdigest()[:16], 'stale or mismatched audio/subtitle revision')
        # Raw takes and manifests are deliberately excluded from portable playback archives.
        manifest = read_json(work) if work.exists() else {}
        if manifest:
            require(manifest['format'] == fmt and manifest['tts'] == 'ming', 'wrong recording manifest')
            for field in ('lengthSeconds','scenes','scripts','events'):
                require(manifest[field] == plan[field], 'stale recording manifest: ' + field)
        if manifest.get('assembly'):
            assembly=manifest['assembly']
            for key,item in assembly.get('takes',assembly).items():
                require(re.fullmatch(r'(zh|en)-part-0[1-5]',key), 'invalid assembled take name')
                wave=work.parent/(key+'.wav')
                receipt=read_json(wave.with_suffix('.ming.json'))
                lang=key[:2];lines=data['scripts'][lang][int(key[-1])-1]
                require(receipt['text']==('' if lang=='zh' else ' ').join(lines), 'changed assembled script: '+key)
                require(receipt['lang']==lang and receipt['voice']=='lingguang','wrong voice: '+key)
                require(item['sha256']==receipt['sha256']==hashlib.sha256(wave.read_bytes()).hexdigest(),'changed assembled audio: '+key)
        cues, ends = data['cues'], data['ends']
    else:
        data = manifest = read_json(work)
        cues = read_json(Path('src/lib') / ('cues.json' if slug == 'watch' else f'{slug}-cues.json'))
        ends = read_json(Path('src/lib') / f'{slug}-ends.json')
    duration = data['lengthSeconds']
    starts = [s['start'] for s in data['scenes']] + [duration]
    require(len(starts) == len(IDS) + 1, 'expected five chapters')
    if fmt:
        require(len({s['id'] for s in data['scenes']}) == len(IDS), 'duplicate chapter IDs')
    scenes = [dict(id=name, start=starts[i], end=starts[i + 1]) for i, name in enumerate(IDS)]
    outro = data.get('events', {}).get('outro', duration)
    require(number(outro) and starts[-2] < outro <= duration, 'invalid outro')
    for lang in ('zh', 'en'):
        voice = manifest.get('voices', {}).get(lang, ['unknown'])
        if manifest.get('tts') == 'ming':
            require(manifest.get('paragraphs') is True, 'Ming: use paragraph timing')
            require(isinstance(voice, list) and voice and voice[0] == 'Lingguang', f'{lang}: check Lingguang')
        text = data['scripts'][lang]
        require(len(text) == len(cues[lang]) == len(IDS), f'{lang}: chapter count mismatch')
        srt = (media / f'{lang}.srt').read_text(encoding='utf-8-sig')
        blocks = re.split(r'\n\s*\n', srt.strip())
        tail = data.get('closing', {}).get(lang, [])
        require('closing' not in data or tail, f'{lang}: missing closing cues')
        require(len(blocks)-len(tail) == len(ends[lang]) == sum(map(len, text)), f'{lang}: sentence count mismatch')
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
        require(rows[-1]['end'] <= outro, f'{lang}: final caption overlaps outro')
        for cue in tail:
            i = len(rows)
            a,b,line = cue['start'],cue['end'],cue['text']
            require(outro <= a < b <= duration and cue['word'] in line, f'{lang}: invalid closing cue')
            require(blocks[i] == f'{i+1}\n{srt_time(a)} --> {srt_time(b)}\n{line}', f'{lang}: closing SRT mismatch')
            rows.append(dict(word=line, start=a, end=b))
        check(dict(duration=duration, scenes=scenes, words=rows))
        gap, at = max((round(b['start']-a['end'], 3), a['end']) for a,b in zip(rows, rows[1:]))
        print(f'{slug}/{fmt or "legacy"} {duration}s {lang} ({voice[0]}): {len(rows)} cues, five chapters and SRT OK; '
              f'largest caption gap {gap:.3f}s at {at:.3f}s')
        if gap > 1:
            print('  Review the pause against the action and audio; not necessarily silence.')
    return data


def validate_pair(slug):
    wide, tall = (validate(slug, fmt) for fmt in ('landscape', 'portrait'))
    require([s['id'] for s in wide['scenes']] == [s['id'] for s in tall['scenes']], 'chapter order differs')
    for field in ('shots', 'scripts'):
        if wide[field] == tall[field]:
            print(f'  Review identical {field}: two cuts should be independently authored.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('slug')
    parser.add_argument('--format', choices=('portrait','landscape','both'))
    args = parser.parse_args()
    try:
        if args.format == 'both':
            validate_pair(args.slug)
        else:
            validate(args.slug, args.format)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        sys.exit(f'Invalid episode data: {exc}')
