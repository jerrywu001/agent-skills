#!/usr/bin/env python3
"""Safely unpack a downloaded official Skill. Never download or execute it."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile
sys.dont_write_bytecode = True
from archive_utils import ArchiveError, checked_entries


def unpack(archive, destination, expected_sha256=None, max_archive_bytes=32 * 1024 * 1024,
           max_uncompressed=128 * 1024 * 1024):
    archive, destination = Path(archive), Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise ArchiveError('Destination must be a new, nonexistent directory; no overwrite')
    skill_root = Path(__file__).resolve().parent.parent
    resolved = destination.resolve()
    if resolved == skill_root or skill_root in resolved.parents:
        raise ArchiveError('Unpack the official Skill in the task workspace, not this generic Skill')
    if not archive.is_file() or archive.stat().st_size > max_archive_bytes:
        raise ArchiveError('Archive absent or larger than the helper safety limit')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if expected_sha256 and digest.lower() != expected_sha256.lower():
        raise ArchiveError('SHA256 mismatch')
    with zipfile.ZipFile(archive) as z:
        entries = checked_entries(z, max_uncompressed=max_uncompressed)
        roots = [i.filename for i in entries if not i.is_dir() and Path(i.filename).name == 'SKILL.md']
        if not roots:
            raise ArchiveError('No SKILL.md found; this helper expects a Skill archive, not an app ZIP')
        # Validate contents in our private staging area before creating the final destination.
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.xhs-skill-stage-', dir=str(destination.parent)) as temp:
            stage = Path(temp) / 'contents'
            stage.mkdir()
            actual = 0
            for info in entries:
                target = stage.joinpath(*info.filename.rstrip('/').split('/'))
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as source, target.open('xb') as sink:
                    written = 0
                    while True:
                        chunk = source.read(256 * 1024)
                        if not chunk:
                            break
                        written += len(chunk)
                        actual += len(chunk)
                        if written > info.file_size or actual > max_uncompressed:
                            raise ArchiveError('Actual extraction size exceeded safety limit')
                        sink.write(chunk)
                    if written != info.file_size:
                        raise ArchiveError('Entry size did not match ZIP metadata')
            # copytree creates destination exclusively; it will not merge/overwrite an existing dir.
            shutil.copytree(stage, destination)
    return {'status': 'UNPACKED_NOT_EXECUTED', 'archiveSha256': digest,
            'destination': str(destination.resolve()), 'skillFiles': roots, 'uncompressedBytes': actual,
            'notice': 'Verify official source separately; read SKILL.md/references before running anything.'}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive')
    p.add_argument('--destination', required=True)
    p.add_argument('--sha256')
    args = p.parse_args(argv)
    try:
        result = unpack(args.archive, args.destination, args.sha256)
    except (ArchiveError, OSError, zipfile.BadZipFile, RuntimeError) as exc:
        print(json.dumps({'status': 'REJECTED', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
