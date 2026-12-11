#!/usr/bin/env python3
"""Fetch the fixed public official document, never account data or arbitrary URLs."""
import argparse
import datetime
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urljoin

URL = 'https://miniapp-sandbox.xiaohongshu.com/minitool/doc'
MAX_BYTES = 2 * 1024 * 1024
SKILL_ROOT = Path(__file__).resolve().parent.parent


class ReadableHTML(HTMLParser):
    """Small stdlib fallback; preserves text, headings, code, links and table cells."""
    SKIP = {'script', 'style', 'svg', 'noscript', 'head'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links = [], []
        self.skip, self.pre = 0, False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        a = dict(attrs)
        if re.fullmatch(r'h[1-6]', tag):
            self.parts.append('\n\n' + '#' * int(tag[1]) + ' ')
        elif tag in ('p', 'section', 'article', 'div', 'ul', 'ol', 'table'):
            self.parts.append('\n')
        elif tag == 'li':
            self.parts.append('\n- ')
        elif tag == 'br':
            self.parts.append('\n')
        elif tag == 'pre':
            self.parts.append('\n```\n')
            self.pre = True
        elif tag == 'code' and not self.pre:
            self.parts.append('`')
        elif tag == 'tr':
            self.parts.append('\n| ')
        elif tag == 'a':
            self.links.append(a.get('href', ''))
            self.parts.append('[')

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == 'pre':
            self.parts.append('\n```\n')
            self.pre = False
        elif tag == 'code' and not self.pre:
            self.parts.append('`')
        elif tag in ('td', 'th'):
            self.parts.append(' | ')
        elif tag == 'a' and self.links:
            self.parts.append('](' + urljoin(URL, self.links.pop()) + ')')
        elif tag in ('p', 'li', 'tr', 'section', 'article') or re.fullmatch(r'h[1-6]', tag):
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data if self.pre else re.sub(r'\s+', ' ', data))


def readable(html):
    parser = ReadableHTML()
    parser.feed(html)
    parser.close()
    return re.sub(r'\n[ \t]*\n(?:[ \t]*\n)+', '\n\n', ''.join(parser.parts)).strip() + '\n'


def download():
    if not shutil.which('curl'):
        raise RuntimeError('curl unavailable; use an existing authorized fetch tool, do not auto-install')
    with tempfile.TemporaryDirectory(prefix='xhs-public-doc-') as temp:
        output = Path(temp) / 'page.html'
        result = subprocess.run([
            'curl', '--fail', '--silent', '--show-error', '--proto', '=https', '--tlsv1.2',
            '--connect-timeout', '10', '--max-time', '45', '--max-redirs', '0',
            '--max-filesize', str(MAX_BYTES), '--write-out', '%{http_code}',
            '--output', str(output), URL,
        ], capture_output=True, text=True, timeout=50, check=False)
        if result.returncode != 0 or result.stdout.strip() != '200':
            raise RuntimeError('Public document fetch failed (no insecure/redirect fallback): ' + result.stderr.strip()[:500])
        data = output.read_bytes()
    if not data or len(data) > MAX_BYTES:
        raise RuntimeError('Empty/oversized public document')
    return data


def save_docs(output_dir, data, online):
    output_dir = Path(output_dir).resolve()
    if output_dir == SKILL_ROOT or SKILL_ROOT in output_dir.parents:
        raise ValueError('Write task evidence in the workspace, not the installed generic Skill')
    if len(data) > MAX_BYTES:
        raise ValueError('Document safety size limit exceeded')
    text = data.decode('utf-8-sig')
    if '<html' not in text.lower() or '<body' not in text.lower():
        raise ValueError('Input does not look like an HTML document')
    if online and not all(marker in text for marker in ('小工具', 'window.xhs', 'getLaunchOptions')):
        raise ValueError('Expected public document markers absent; do not treat login/error pages as current docs')
    markdown = readable(text)
    now = datetime.datetime.now(datetime.timezone.utc)
    updated = re.search(r'最后更新.{0,160}?(20\d{2}-\d{2}-\d{2})', text, re.S)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix='xhs-docs-' + now.strftime('%Y%m%d-%H%M%S') + '-', dir=str(output_dir)))
    metadata = {'source': URL if online else 'local-html-input', 'referenceUrl': URL,
                'mode': 'remote-public-doc' if online else 'offline-html-parse',
                'onlineVerified': bool(online), 'fetchedAt': now.isoformat(),
                'documentUpdated': updated.group(1) if updated else None,
                'htmlBytes': len(data), 'htmlSha256': hashlib.sha256(data).hexdigest(),
                'markdownSha256': hashlib.sha256(markdown.encode()).hexdigest(),
                'parser': 'stdlib HTML text extraction; consult raw HTML for exact layout/parameters'}
    (target / 'official.html').write_bytes(data)
    (target / 'official.md').write_text(markdown, encoding='utf-8')
    (target / 'source.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'status': 'DOCUMENT_SAVED', 'directory': str(target), **metadata}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir', required=True)
    p.add_argument('--from-html', help='Parse a saved HTML file; will NOT be marked as online verification')
    args = p.parse_args(argv)
    try:
        if args.from_html:
            source = Path(args.from_html)
            if source.stat().st_size > MAX_BYTES:
                raise ValueError('Input HTML exceeds safety limit')
            data = source.read_bytes()
        else:
            data = download()
        result = save_docs(args.output_dir, data, online=not bool(args.from_html))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({'status': 'NOT_CURRENTLY_VERIFIED', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
