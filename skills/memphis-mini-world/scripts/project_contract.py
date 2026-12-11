#!/usr/bin/env python3
"""Read-only schema-v2 preflight and layered revisions. Never grants approval."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

HEX = re.compile(r'^[0-9a-f]{64}$')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def local_path(root, name):
    if not isinstance(name, str) or not name or '\\' in name or ':' in name or '\0' in name:
        raise ValueError('local relative path required')
    p = Path(name)
    if p.is_absolute() or '..' in p.parts or any(x.startswith('.') for x in p.parts):
        raise ValueError('hidden/traversing input path rejected')
    resolved = (root / p).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError('input escapes project root')
    return resolved


def number(x):
    return isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x)


def validate(cfg):
    if cfg.get('schemaVersion') != 2:
        raise ValueError('schemaVersion 2 required; never silently migrate an approved legacy project')
    fmt = cfg['format']
    for key in ['width', 'height', 'fps', 'frameCount']:
        if not isinstance(fmt.get(key), int) or isinstance(fmt[key], bool) or fmt[key] <= 0:
            raise ValueError('positive integer format.' + key + ' required')
    if not number(fmt['durationSeconds']) or fmt['durationSeconds'] <= 0 or abs(fmt['fps'] * fmt['durationSeconds'] - fmt['frameCount']) > 1e-8:
        raise ValueError('fps, duration and frameCount disagree')
    if not isinstance(cfg.get('scene'), str) or not cfg['scene'].strip() or not isinstance(cfg.get('seed'), int) or isinstance(cfg['seed'], bool) or not 0 <= cfg['seed'] < 2**32:
        raise ValueError('agent must fill scene and uint32 seed')
    if cfg['camera']['projection'] not in ['top-down', 'oblique-isometric']:
        raise ValueError('choose top-down or oblique-isometric before preflight')
    if cfg['camera']['intent'] not in ['browse', 'follow-route', 'follow-actor']:
        raise ValueError('explicit camera intent required')
    n = fmt['frameCount']; samples = cfg['preview']['frames']
    if len(samples) != 4 or len(set(samples)) != 4 or any(type(i) is not int or not 0 <= i < n for i in samples):
        raise ValueError('four distinct integer sample frames required')
    if type(cfg['preview']['playbackStartFrame']) is not int or cfg['preview']['playbackStartFrame'] != 0:
        raise ValueError('playback must start at frame zero, independently of poster/sample frames')
    if any(type(cfg['window'].get(k)) is not int for k in ['introEndFrame', 'outroStartFrame']):
        raise ValueError('integer opening/closing frame indices required')
    if not 0 < cfg['window']['introEndFrame'] < cfg['window']['outroStartFrame'] < n-1:
        raise ValueError('opening, full display and closing intervals must be ordered')
    poster = cfg['preview']['posterFrame']
    if type(poster) is not int or not 0 <= poster < n:
        raise ValueError('invalid poster frame')
    ids = set()
    for e in cfg['events']:
        if not e.get('id') or e['id'] in ids:
            raise ValueError('unique event ids required')
        ids.add(e['id'])
        bounds = [e['startFrame'], e['contactFrame'], e['endFrame']]
        if any(type(i) is not int for i in bounds) or not 0 <= bounds[0] <= bounds[1] <= bounds[2] < n:
            raise ValueError('invalid event timing')
    for ref in cfg['referenceImages']:
        if ref.get('referenceIntent') not in ['layout', 'style', 'pose', 'detail', 'accepted-output']:
            raise ValueError('negative feedback belongs in review evidence, not the active reference set')
    if type(cfg['safety']['required']) is not bool or type(cfg['audio']['enabled']) is not bool:
        raise ValueError('safety.required and audio.enabled must be booleans')
    if cfg['safety']['required']:
        if not number(cfg['safety'].get('minimumClearance')) or cfg['safety']['minimumClearance'] < 0 or not cfg['safety']['forbiddenPairs']:
            raise ValueError('configure scene-scaled clearance and forbidden actor pairs')
    audio = cfg['audio']
    if audio['enabled'] and (type(audio['sampleRate']) is not int or audio['sampleRate'] <= 0 or type(audio['channels']) is not int or audio['channels'] not in [1, 2]):
        raise ValueError('invalid audio format')


def collect(root, specs, required=True):
    if not isinstance(specs, list) or any(not isinstance(s, str) for s in specs):
        raise ValueError('input lists required')
    files = {}
    for spec in specs:
        local_path(root, spec)
        pattern = spec + '/*' if spec == '**' or spec.endswith('/**') else spec
        matches = sorted(p for p in root.glob(pattern) if p.is_file() and not any(part.startswith('.') for part in p.relative_to(root).parts)) if any(c in spec for c in '*?[') else [root / spec]
        if required and not matches:
            raise ValueError('declared input missing: ' + spec)
        for file in matches:
            real = local_path(root, file.relative_to(root).as_posix())
            if not real.is_file():
                raise ValueError('declared file missing: ' + spec)
            files[file.relative_to(root).as_posix()] = hashlib.sha256(real.read_bytes()).hexdigest()
    return dict(sorted(files.items()))


def check_dependencies(root, files):
    # Best-effort static check plus explicit manifest ownership; variable dynamic
    # dependencies still must be declared by the scene author.
    for name in files:
        file = root / name
        if file.suffix not in ['.html', '.js', '.mjs', '.css']:
            continue
        text = file.read_text()
        if file.suffix == '.html':
            deps = re.findall(r'(?:src|href)\s*=\s*[\'\"]([^\'\"]+)', text)
        elif file.suffix == '.css':
            deps = re.findall(r'url\(\s*[\'\"]?([^\'\"\s)]+)', text)
        else:
            deps = re.findall(r'(?:from\s*|import\s*\(?\s*|require\s*\(\s*)[\'\"]([^\'\"]+)', text)
        for dep in deps:
            parsed = urlsplit(dep)
            if parsed.scheme in ['data', 'blob'] or dep.startswith('#'):
                continue
            if parsed.scheme or parsed.netloc:
                raise ValueError('freeze remote runtime dependency locally: ' + dep)
            relative = unquote(parsed.path)
            if not relative:
                continue
            target = root / relative.lstrip('/') if relative.startswith('/') else file.parent / relative
            if not target.resolve().is_relative_to(root):
                raise ValueError('runtime dependency escapes root')
            key = target.relative_to(root).as_posix()
            # Normalize ./ and ../ in imports without accepting manifest traversal.
            key = target.resolve().relative_to(root).as_posix()
            if key not in files:
                raise ValueError('runtime dependency absent from inputs manifest: ' + key)


def revisions(project):
    root = Path(project).resolve()
    cfg = json.loads((root / 'scene.json').read_text())
    validate(cfg)
    spec = cfg['production']['inputs']
    visual = collect(root, spec['visual'])
    assets = collect(root, spec['assets'], required=False)
    if not {'index.html', 'scene.js'}.issubset(visual):
        raise ValueError('index.html and scene.js must be declared visual inputs')
    check_dependencies(root, {**visual, **assets})
    for ref in cfg['referenceImages']:
        if assets.get(ref['assetPath']) != ref['sha256']:
            raise ValueError('frozen reference hash missing/mismatched')
    view = {k: copy.deepcopy(v) for k, v in cfg.items() if k not in ['audio', 'production']}
    for e in view['events']:
        e.pop('sound', None)
    plan = {'audio': cfg['audio'], 'events': [{'id': e['id'], 'contactFrame': e['contactFrame'], 'sound': e.get('sound')} for e in cfg['events']]}
    vr = digest({'contract': 2, 'config': view, 'visual': visual, 'assets': assets})
    ar = digest({'contract': 2, 'plan': plan})
    production_files = collect(root, cfg['production'].get('sources', []))
    pr = digest({'contract': 2, 'visualRevision': vr, 'audioPlanRevision': ar, 'settings': cfg['production'], 'sources': production_files})
    return {'contractVersion': 2, 'visualRevision': vr, 'audioPlanRevision': ar, 'productionRevision': pr,
            'format': cfg['format'], 'preview': cfg['preview'], 'safetyRequired': cfg['safety']['required'], 'inputs': {'visual': visual, 'assets': assets, 'production': production_files}}


def approved(review, state):
    if not isinstance(review, dict) or not isinstance(review.get('fullApproval'), dict) or not isinstance(review.get('checks'), dict):
        return False
    a = review['fullApproval']; checks = review['checks']
    required = ['repeat', 'outOfOrder', 'opaque', 'blankFirst', 'blankLast', 'startsAtZero', 'openingFromCenter', 'styleCalibrationReviewed', 'freshReload']
    if state.get('safetyRequired'):
        required.append('motionSafety')
    if any(checks.get(k) is not True for k in required):
        return False
    samples = state['preview']['frames']; hashes = review.get('samplePixelHashes', {})
    if not isinstance(hashes, dict):
        return False
    return bool(review.get('status') == 'approved' and review.get('previewRevision') == state['visualRevision']
                and review.get('audioPlanRevision') == state['audioPlanRevision']
                and a.get('visualRevision') == state['visualRevision'] and a.get('audioPlanRevision') == state['audioPlanRevision']
                and isinstance(a.get('userMessage'), str) and a['userMessage'].strip() and isinstance(a.get('at'), str) and a['at'].strip()
                and review.get('sampleFrames') == samples and set(hashes) == {str(i) for i in samples}
                and all(isinstance(v, str) and HEX.fullmatch(v) for v in hashes.values()))


def preview_files_match(project, review, state):
    """Verify the actual approved PNGs, not just plausible digest strings."""
    from PIL import Image
    root = Path(project).resolve()
    try:
        for i in state['preview']['frames']:
            file = local_path(root, f'preview/frame-{i:06d}.png')
            with Image.open(file) as image:
                if image.format != 'PNG' or image.size != (state['format']['width'], state['format']['height']):
                    return False
                rgba = image.convert('RGBA')
                if rgba.getchannel('A').getextrema() != (255, 255) or hashlib.sha256(rgba.tobytes()).hexdigest() != review['samplePixelHashes'][str(i)]:
                    return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--require-approved', action='store_true')
    args = parser.parse_args()
    try:
        result = revisions(args.project)
        review_file = args.project / 'review.json'
        review = json.loads(review_file.read_text()) if review_file.exists() else {}
        result['approved'] = approved(review, result) and preview_files_match(args.project, review, result)
        if args.require_approved and not result['approved']:
            raise ValueError('current full user approval absent; partial element acceptance is insufficient')
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.exit(1, str(error) + '\n')
