#!/usr/bin/env python3
"""Read-only ZIP structure/HTML preflight; NOT the official platform audit."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import unquote, urlsplit
import zipfile
sys.dont_write_bytecode = True
from archive_utils import ArchiveError, checked_entries


class HTMLAudit(HTMLParser):
    def __init__(self, filename, names, findings):
        super().__init__(convert_charrefs=True)
        self.filename, self.names, self.findings = filename, names, findings

    def flag(self, code, detail, severity='error'):
        self.findings.append({'file': self.filename, 'line': self.getpos()[0],
                              'severity': severity, 'code': code, 'detail': detail})

    def reference(self, value, tag):
        if not value or value.startswith('#'):
            return
        parts = urlsplit(value.strip())
        if parts.scheme in ('data', 'blob'):
            if tag in ('img', 'source', 'video', 'audio', 'poster'):
                return
            self.flag('UNSUPPORTED_INLINE_RESOURCE', 'Only allowed media may use data/blob sources')
            return
        if parts.scheme or parts.netloc or value.strip().startswith('//'):
            self.flag('EXTERNAL_OR_SCHEME_URL', 'Resource/navigation is not a package-local path')
            return
        path = unquote(parts.path)
        if not path:
            return
        if '\\' in path or '\x00' in path:
            self.flag('AMBIGUOUS_RESOURCE_PATH', 'Unsafe resource path')
            return
        if path.startswith('/'):
            resolved = posixpath.normpath(path.lstrip('/'))
        else:
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(self.filename), path))
        if resolved == '..' or resolved.startswith('../'):
            self.flag('RESOURCE_ESCAPES_PACKAGE', 'Resource path leaves package')
        elif resolved not in self.names:
            self.flag('MISSING_LOCAL_RESOURCE', 'Referenced package file is absent: ' + resolved)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('iframe', 'object', 'embed'):
            self.flag('EMBEDDED_DOCUMENT', 'Embedded documents/plugins are disallowed by current baseline')
        if any(re.fullmatch(r'on[a-z]+', key) for key in a):
            self.flag('INLINE_EVENT_ATTRIBUTE', 'Move event handlers to an external script')
        if tag == 'script':
            if not a.get('src'):
                self.flag('INLINE_SCRIPT', 'Inline scripts require removal/review under the official current rules')
            if a.get('type', '').lower() == 'module':
                self.flag('MODULE_ENTRY', 'Review/compile classic entry per current official Skill', 'warning')
        if tag == 'a' and 'download' in a:
            self.flag('DOWNLOAD_LINK', 'Download links are not the supported photo-save flow')
        if a.get('target', '').lower() == '_blank':
            self.flag('NEW_WINDOW', 'New-window navigation is disallowed')
        if tag == 'form':
            self.flag('FORM_SUBMISSION_REVIEW', 'Ensure submit is prevented; no form navigation', 'warning')
        if 'action' in a and tag == 'form':
            self.reference(a['action'], tag)
        for attribute in ('src', 'href', 'poster'):
            if attribute in a:
                self.reference(a[attribute], 'poster' if attribute == 'poster' else tag)

    handle_startendtag = handle_starttag


def inspect(artifact, entry='index.html', max_zip_mib=None, allowed_extensions=None):
    artifact = Path(artifact)
    if not artifact.is_file():
        raise ArchiveError('Expected an existing application ZIP file')
    size = artifact.stat().st_size
    # Safety cap is not a platform size rule; explicit --max-zip-mib uses this task's official rule.
    if size > 64 * 1024 * 1024:
        raise ArchiveError('Safety helper declines ZIPs over 64 MiB; use a reviewed official tool')
    findings = []
    if max_zip_mib is not None and size > max_zip_mib * 1024 * 1024:
        findings.append({'severity': 'error', 'code': 'EXPLICIT_SIZE_LIMIT', 'detail': 'ZIP exceeds supplied current limit'})
    with zipfile.ZipFile(artifact) as z:
        entries = checked_entries(z)
        files = [i for i in entries if not i.is_dir()]
        names = {i.filename for i in files}
        if entry not in names:
            findings.append({'severity': 'error', 'code': 'ROOT_ENTRY_MISSING', 'detail': 'Expected root entry: ' + entry})
        for info in files:
            path = Path(info.filename)
            if any(p in ('.git', 'node_modules', '__pycache__') for p in path.parts) or path.name.startswith('.env') or path.name in ('id_rsa', 'id_ed25519', 'SKILL.md') or path.suffix.lower() == '.map':
                findings.append({'file': info.filename, 'severity': 'error', 'code': 'DEVELOPMENT_OR_SENSITIVE_FILE', 'detail': 'Not a runtime application artifact; inspect privately'})
            if allowed_extensions is not None and path.suffix.lower().lstrip('.') not in allowed_extensions:
                findings.append({'file': info.filename, 'severity': 'error', 'code': 'EXPLICIT_EXTENSION_POLICY', 'detail': 'Not in supplied current extension list'})
            if path.suffix.lower() == '.html':
                if info.file_size > 2 * 1024 * 1024:
                    findings.append({'file': info.filename, 'severity': 'warning', 'code': 'HTML_SCAN_SKIPPED', 'detail': 'HTML exceeds helper text scan limit; official audit still required'})
                    continue
                text = z.read(info).decode('utf-8-sig')
                parser = HTMLAudit(info.filename, names, findings)
                parser.feed(text)
                parser.close()
        result = {'status': 'PREFLIGHT_FINDINGS' if any(f['severity'] == 'error' for f in findings) else 'STRUCTURE_PREFLIGHT_ONLY',
                  'officialAudit': 'NOT_RUN', 'physicalDeviceTest': 'NOT_RUN',
                  'artifact': str(artifact), 'bytes': size, 'sha256': hashlib.sha256(artifact.read_bytes()).hexdigest(),
                  'fileCount': len(files), 'uncompressedBytes': sum(i.file_size for i in files),
                  'extensions': sorted({Path(i.filename).suffix.lower() for i in files}),
                  'findings': findings,
                  'notCovered': ['complete JS/CSS/SVG analysis', 'ES2017 parsing', 'dynamic resources', 'SDK contracts/permissions', 'runtime behavior', 'platform audit/approval'],
                  'policy': {'entry': entry, 'maxZipMiB': max_zip_mib, 'allowedExtensions': sorted(allowed_extensions) if allowed_extensions is not None else None},
                  'notice': 'Read-only partial helper. Zero findings is not official compliance or release approval.'}
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('artifact')
    p.add_argument('--entry', default='index.html')
    p.add_argument('--max-zip-mib', type=float)
    p.add_argument('--allow-ext', help='Comma-separated extensions FROM the current official policy')
    args = p.parse_args(argv)
    if args.max_zip_mib is not None and (not 0 < args.max_zip_mib <= 64):
        p.error('--max-zip-mib must be positive and within this helper safety cap')
    extensions = None if args.allow_ext is None else {e.strip().lower().lstrip('.') for e in args.allow_ext.split(',') if e.strip()}
    try:
        result = inspect(args.artifact, args.entry, args.max_zip_mib, extensions)
    except (ArchiveError, OSError, UnicodeError, zipfile.BadZipFile, RuntimeError, ValueError) as exc:
        print(json.dumps({'status': 'REJECTED', 'officialAudit': 'NOT_RUN', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result['status'] == 'PREFLIGHT_FINDINGS' else 0


if __name__ == '__main__':
    sys.exit(main())
