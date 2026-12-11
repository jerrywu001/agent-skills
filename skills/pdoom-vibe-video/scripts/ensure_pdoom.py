#!/usr/bin/env python3
"""Locate or clone the official pdoom-video reference; optionally create an isolated project.
No dependency installation, auto-pull, destructive replacement, or upstream script execution.
Python 3.8+, standard library, Git for clone/worktree.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

URL = 'https://github.com/mexicat/pdoom-video.git'
CORE = ('README.md', 'LICENSE', 'docs/ENGINE.md', 'docs/TREATMENT.md',
        'app/package.json', 'app/src/main.ts', 'app/src/timeline.ts',
        'app/src/engine/scene.ts', 'app/src/engine/engine.ts', 'app/src/engine/gl.ts',
        'app/src/engine/post.ts', 'app/src/engine/audio.ts', 'app/src/engine/lyrics.ts',
        'app/scripts/render.ts')

def resolved(path):
    return Path(path).expanduser().resolve()

def valid(path):
    return path.is_dir() and all((path / f).is_file() for f in CORE)

def git(root, *args, timeout=180):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                          text=True, timeout=timeout, check=True).stdout.strip()

def official(url):
    u = url.strip().rstrip('/').lower()
    if u.endswith('.git'):
        u = u[:-4]
    return u in ('https://github.com/mexicat/pdoom-video', 'http://github.com/mexicat/pdoom-video',
                 'git@github.com:mexicat/pdoom-video', 'ssh://git@github.com/mexicat/pdoom-video',
                 'git://github.com/mexicat/pdoom-video')

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inspect(root):
    if not valid(root):
        missing = [f for f in CORE if not (root/f).is_file()]
        raise RuntimeError(f'Invalid pdoom-video layout at {root}; missing: {", ".join(missing)}')
    hashes = {f: file_hash(root/f) for f in CORE}
    report = {'reference': str(root), 'official_url': URL, 'core_sha256': hashes}
    if (root/'.git').exists():
        if resolved(git(root, 'rev-parse', '--show-toplevel')) != root:
            raise RuntimeError(f'Not a repository root: {root}')
        remotes = {}
        for name in git(root, 'remote').splitlines():
            # Avoid disclosing credentials from custom remote URLs in the report.
            url = git(root, 'config', '--get', f'remote.{name}.url')
            remotes[name] = URL if official(url) else '(non-official remote; URL omitted)'
        if URL not in remotes.values():
            raise RuntimeError(f'{root} has no official pdoom-video remote; set --repo to the official checkout. No files changed.')
        report.update(kind='git', origin=remotes.get('origin'), remotes=remotes,
                      revision=git(root, 'rev-parse', 'HEAD'),
                      dirty=bool(git(root, 'status', '--porcelain', '--untracked-files=normal')),
                      provenance='official remote configured; local commit recorded, not cryptographically authenticated')
    else:
        digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        report.update(kind='archive', origin=None, revision=None, dirty=None, snapshot_sha256=digest,
                      provenance='layout-checked archive; upstream commit/origin unverified')
    return report

def locate(workspace, explicit=None):
    if explicit:
        root = resolved(explicit)
        if root.exists():
            return root, False  # explicit invalid location fails rather than being overwritten
        return root, True
    candidates = []
    for p in (workspace, *workspace.parents):
        marker = p/'.pdoom-vibe-video-project.json'
        if marker.is_file():
            try:
                candidates.append(Path(json.loads(marker.read_text(encoding='utf-8'))['reference']))
            except (OSError, ValueError, KeyError, TypeError):
                raise RuntimeError(f'Invalid project marker: {marker}; use --repo to select reference.')
        candidates.append(p/'pdoom-video')
    candidates.append(Path.home()/'pdoom-video')
    candidates.extend((workspace, *workspace.parents))
    visited = set()
    for p in candidates:
        p = resolved(p)
        if p in visited:
            continue
        visited.add(p)
        if valid(p) and not (p/'.pdoom-vibe-video-project.json').exists():
            return p, False
    default = resolved(Path.home()/'pdoom-video')
    if default.exists():
        raise RuntimeError(f'{default} exists but is not a valid checkout; use --repo <different-path>. Nothing overwritten.')
    return default, True

def create_project(root, target, report):
    if target.exists() or target.is_symlink():
        raise RuntimeError(f'Project path already exists: {target}; refuse to overwrite.')
    if root == target or root in target.parents or target in root.parents:
        raise RuntimeError('Project must be separate from the reference checkout.')
    target.parent.mkdir(parents=True, exist_ok=True)
    if report['kind'] == 'git':
        git(root, 'worktree', 'add', '--detach', str(target), report['revision'])
        # Worktree reflects the committed state, not user changes in the reference.
        if not valid(target):
            raise RuntimeError(f'Worktree created but lacks required files: {target}; inspect committed version.')
        baseline = {f: file_hash(target/f) for f in CORE}
        report['project_baseline_sha256'] = baseline
        report['project_base'] = 'committed revision; reference working-tree edits not copied'
    else:
        shutil.copytree(root, target, symlinks=True,
                        ignore=shutil.ignore_patterns('.git', 'node_modules', 'out', 'dist', '__pycache__', '.venv'))
        report['project_baseline_sha256'] = {f: file_hash(target/f) for f in CORE}
        report['project_base'] = 'unverified archive snapshot'
    report['project'] = str(target)
    with (target/'.pdoom-vibe-video-project.json').open('x', encoding='utf-8') as fp:
        json.dump(report, fp, indent=2, ensure_ascii=False)
        fp.write('\n')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', help='Explicit reference path; if absent, clone there')
    p.add_argument('--workspace', default='.', help='Search from this directory')
    p.add_argument('--project', help='Create a NEW isolated worktree/copy here (optional)')
    p.add_argument('--report', help='Write JSON report to a new file outside the reference (optional)')
    p.add_argument('--no-clone', action='store_true', help='Offline discovery only; report missing source')
    a = p.parse_args()
    try:
        workspace = resolved(a.workspace)
        if not workspace.is_dir():
            raise RuntimeError(f'Workspace does not exist: {workspace}')
        root, needs_clone = locate(workspace, a.repo or os.environ.get('PDOOM_VIDEO_DIR'))
        if needs_clone:
            if a.no_clone:
                raise RuntimeError(f'No local checkout; clone required at {root}')
            if root.exists() or root.is_symlink():
                raise RuntimeError(f'Refuse to overwrite {root}')
            root.parent.mkdir(parents=True, exist_ok=True)
            print(f'Cloning {URL} into {root}', file=sys.stderr)
            env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
            subprocess.run(['git', 'clone', '--', URL, str(root)], env=env, check=True, timeout=300)
        report = inspect(root)
        report['cloned_this_run'] = needs_clone
        if a.project:
            create_project(root, resolved(a.project), report)
        if a.report:
            dest = resolved(a.report)
            if dest == root or root in dest.parents:
                raise RuntimeError('Report must not modify reference checkout')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('x', encoding='utf-8') as fp:
                json.dump(report, fp, indent=2, ensure_ascii=False)
                fp.write('\n')
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        detail = getattr(e, 'stderr', None)
        print(f'PDOOM SOURCE BLOCKED: {e}' + (f'\n{detail}' if detail else ''), file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
