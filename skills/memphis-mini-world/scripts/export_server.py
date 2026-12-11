#!/usr/bin/env python3
"""Schema-v2 localhost PNG receiver. Does not launch Chrome or grant approval."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import secrets
import threading
import tempfile
from urllib.parse import unquote, urlsplit
from PIL import Image
import project_contract
from project_contract import approved, local_path, preview_files_match, revisions


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError('metadata symlink rejected')
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.memphis-', delete=False) as temp:
        temp.write((json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
    Path(temp.name).replace(path)


def decode_png(body, fmt, expected):
    if not isinstance(expected, str) or len(expected) != 64 or not body.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('PNG plus browser RGBA digest required')
    with Image.open(io.BytesIO(body)) as original:
        if original.format != 'PNG' or original.size != (fmt['width'], fmt['height']):
            raise ValueError('PNG dimensions differ from scene.format')
        image = original.convert('RGBA'); image.load()
    if image.getchannel('A').getextrema() != (255, 255):
        raise ValueError('opaque paper background required')
    raw = hashlib.sha256(image.tobytes()).hexdigest()
    if not secrets.compare_digest(raw, expected):
        raise ValueError('browser RGBA and decoded PNG disagree')
    return raw


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, request, client_address, server):
        super().__init__(request, client_address, server, directory=str(server.project))

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        super().end_headers()

    def log_message(self, *_):
        pass  # Tokens and request headers are never logged.

    def reply(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

    def host_ok(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def read_review(self):
        try:
            return json.loads((self.server.project / 'review.json').read_text())
        except (OSError, ValueError):
            return {}

    def state(self):
        actual_tools = hashlib.sha256(Path(__file__).read_bytes() + Path(project_contract.__file__).read_bytes()).hexdigest()
        if actual_tools != self.server.tool_revision:
            raise ValueError('receiver tools changed; restart the same-project server before resuming')
        result = revisions(self.server.project)
        review = self.read_review()
        result.update(approved=approved(review, result) and preview_files_match(self.server.project, review, result), token=self.server.token, projectDirectory=str(self.server.project), serverToolRevision=self.server.tool_revision,
                      framesDirectory=str(self.server.work / 'frames' / result['visualRevision']))
        return result

    def do_GET(self):
        if not self.host_ok():
            return self.reply(403, {'error': 'invalid host'})
        target = urlsplit(self.path).path
        if target == '/api/state':
            try:
                return self.reply(200, self.state())
            except (ValueError, OSError, KeyError, TypeError) as e:
                return self.reply(409, {'error': str(e)})
        if target.startswith('/api/'):
            return self.reply(404, {'error': 'unknown API'})
        try:
            path = self.server.project / 'index.html' if target == '/' else local_path(self.server.project, unquote(target).lstrip('/'))
            if not path.is_file():
                return self.reply(404, {'error': 'no directory listing or missing file'})
        except ValueError as e:
            return self.reply(403, {'error': str(e)})
        super().do_GET()

    def do_HEAD(self):
        # Apply exactly the same filesystem boundary as GET, including symlinks.
        if not self.host_ok():
            return self.reply(403, {'error': 'invalid host'})
        try:
            target = urlsplit(self.path).path
            path = self.server.project / 'index.html' if target == '/' else local_path(self.server.project, unquote(target).lstrip('/'))
            if not path.is_file():
                return self.reply(404, {'error': 'missing file'})
        except ValueError as e:
            return self.reply(403, {'error': str(e)})
        super().do_HEAD()

    def do_POST(self):
        origin = f'http://127.0.0.1:{self.server.server_port}'
        if not self.host_ok() or self.headers.get('Origin') != origin:
            return self.reply(403, {'error': 'same-origin loopback request required'})
        if not secrets.compare_digest(self.headers.get('X-Memphis-Token', ''), self.server.token):
            return self.reply(403, {'error': 'invalid task token'})
        try:
            state = self.state()
            if self.headers.get('X-Visual-Revision') != state['visualRevision'] or self.headers.get('X-Audio-Plan-Revision') != state['audioPlanRevision']:
                return self.reply(409, {'error': 'input/plan changed; reload and review the current revision'})
            size = int(self.headers.get('Content-Length', '0'))
            limit = min(128*1024*1024, state['format']['width']*state['format']['height']*5 + 1024*1024)
            if not 0 < size <= limit:
                return self.reply(413, {'error': 'invalid request size'})
            target = urlsplit(self.path).path
            if target.startswith('/api/frame/'):
                suffix = target[len('/api/frame/'):]
                if not suffix.isascii() or not suffix.isdigit():
                    raise ValueError('integer frame index required')
                index = int(suffix)
                if not 0 <= index < state['format']['frameCount']:
                    raise ValueError('frame out of range')
                mode = self.headers.get('X-Export-Mode', 'preview')
                if mode not in ['preview', 'full']:
                    raise ValueError('invalid export mode')
                if mode == 'full' and not state['approved']:
                    return self.reply(423, {'error': 'explicit current full approval required'})
                if mode == 'preview' and index not in state['preview']['frames']:
                    return self.reply(423, {'error': 'only the four configured preview samples are unlocked'})
                if self.headers.get('Content-Type') != 'image/png':
                    return self.reply(415, {'error': 'PNG content type required'})
                body = self.rfile.read(size)
                pixel = decode_png(body, state['format'], self.headers.get('X-Pixel-SHA256'))
                with self.server.write_lock:
                    current = self.state()
                    if any(current[k] != state[k] for k in ['visualRevision', 'audioPlanRevision']) or (mode == 'full' and not current['approved']):
                        return self.reply(409, {'error': 'source or approval changed during save'})
                    if mode == 'preview':
                        destination = self.server.project / 'preview' / f'frame-{index:06d}.png'
                    else:
                        destination = Path(state['framesDirectory']) / f'{index:06d}.png'
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    if destination.is_symlink() or not destination.resolve().is_relative_to((self.server.project if mode == 'preview' else self.server.work).resolve()):
                        raise ValueError('output symlink/path escape')
                    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.memphis-', delete=False) as temp:
                        temp.write(body)
                    Path(temp.name).replace(destination)
                return self.reply(200, {'savedFrame': index, 'pixelSha256': pixel, 'pngSha256': hashlib.sha256(body).hexdigest()})
            if target == '/api/preview/finish':
                if self.headers.get('Content-Type') != 'application/json':
                    return self.reply(415, {'error': 'JSON required'})
                validation = json.loads(self.rfile.read(size)); checks = validation['checks']
                required = ['repeat', 'outOfOrder', 'opaque', 'blankFirst', 'blankLast', 'startsAtZero', 'openingFromCenter', 'styleCalibrationReviewed']
                if any(checks.get(k) is not True for k in required) or checks.get('freshReload') not in [None, True]:
                    raise ValueError('actual preview checks required; no false/missing passes')
                cfg = json.loads((self.server.project / 'scene.json').read_text())
                if cfg['safety']['required'] and checks.get('motionSafety') is not True:
                    raise ValueError('shared-model motion safety audit required')
                with Image.open(self.server.project/'preview/contact-sheet.png') as sheet:
                    if sheet.format != 'PNG':
                        raise ValueError('actual four-frame PNG contact sheet required')
                    sheet.verify()
                hashes = validation['samplePixelHashes']
                if set(hashes) != {str(i) for i in state['preview']['frames']}:
                    raise ValueError('exact four sample hashes required')
                for i in state['preview']['frames']:
                    decode_png((self.server.project/'preview'/f'frame-{i:06d}.png').read_bytes(), state['format'], hashes[str(i)])
                with self.server.write_lock:
                    current = self.state()
                    if any(current[k] != state[k] for k in ['visualRevision', 'audioPlanRevision']):
                        return self.reply(409, {'error': 'source changed before preview finalization'})
                    old = self.read_review()
                    review = {'status': 'awaiting_approval', 'previewRevision': state['visualRevision'], 'audioPlanRevision': state['audioPlanRevision'],
                              'sampleFrames': state['preview']['frames'], 'samplePixelHashes': hashes, 'checks': checks,
                              'acceptedElements': old.get('acceptedElements', []), 'fullApproval': None,
                              'previewCreatedAt': datetime.now(timezone.utc).isoformat()}
                    atomic_json(self.server.project/'review.json', review)
                return self.reply(200, {'status': 'awaiting_approval', 'visualRevision': state['visualRevision']})
            return self.reply(404, {'error': 'unknown API'})
        except (ValueError, KeyError, TypeError, OSError) as e:
            return self.reply(400, {'error': str(e)})


def create_server(project, work_dir, port=0):
    project = Path(project).resolve(); work = Path(work_dir).resolve()
    revisions(project)
    if work == project or work.is_relative_to(project/'assets') or work.is_relative_to(project/'preview'):
        raise ValueError('work dir must not overlap project source/assets/preview')
    work.mkdir(parents=True, exist_ok=True)
    owner = work / '.memphis-work-owner.json'
    if owner.exists():
        if owner.is_symlink() or json.loads(owner.read_text()).get('project') != str(project):
            raise ValueError('work directory belongs to another project')
    else:
        atomic_json(owner, {'project': str(project), 'contractVersion': 2})
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.project = project; server.work = work; server.token = secrets.token_urlsafe(28); server.write_lock = threading.Lock()
    server.tool_revision = hashlib.sha256(Path(__file__).read_bytes() + Path(project_contract.__file__).read_bytes()).hexdigest()
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--port', type=int, default=0)
    args = parser.parse_args()
    server = create_server(args.project, args.work_dir, args.port)
    print(f'Existing-Chrome preview URL: http://127.0.0.1:{server.server_port}/', flush=True)
    print('No browser launched. No approval granted. Full frames remain locked until explicit current user approval.', flush=True)
    server.serve_forever()
