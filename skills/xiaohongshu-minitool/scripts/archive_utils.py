"""Shared ZIP safety checks, not Xiaohongshu's official artifact audit."""
import re
import stat
import unicodedata
import zipfile


class ArchiveError(ValueError):
    pass


def checked_entries(archive, max_files=2000, max_uncompressed=128 * 1024 * 1024):
    infos = archive.infolist()
    if len(infos) > max_files:
        raise ArchiveError('Safety limit: too many ZIP entries')
    seen, result, total = {}, [], 0
    devices = {'CON', 'PRN', 'AUX', 'NUL'} | {'COM%d' % n for n in range(1, 10)} | {'LPT%d' % n for n in range(1, 10)}
    for info in infos:
        name = getattr(info, 'orig_filename', info.filename)
        if not name or '\\' in name or '\x00' in name or name.startswith('/') or re.match(r'^[A-Za-z]:', name):
            raise ArchiveError('Unsafe ZIP path: %r' % name)
        if any(ord(c) < 32 or ord(c) == 127 for c in name) or len(name) > 512:
            raise ArchiveError('Unsafe ZIP filename: %r' % name)
        clean = name[:-1] if name.endswith('/') else name
        parts = clean.split('/')
        if len(parts) > 20 or any(p in ('', '.', '..') or ':' in p or p.rstrip(' .') != p for p in parts):
            raise ArchiveError('Unsafe ZIP components: %r' % name)
        if any(p.split('.')[0].upper() in devices for p in parts):
            raise ArchiveError('Nonportable device filename: %r' % name)
        key = unicodedata.normalize('NFC', clean).casefold()
        if key in seen:
            raise ArchiveError('Duplicate/case/Unicode-colliding ZIP entry: %r' % name)
        mode = (info.external_attr >> 16) & 0xFFFF
        kind = stat.S_IFMT(mode)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR) or stat.S_ISLNK(mode):
            raise ArchiveError('Links/special files are not accepted: %r' % name)
        if (kind == stat.S_IFDIR and not info.is_dir()) or (info.is_dir() and kind == stat.S_IFREG):
            raise ArchiveError('Conflicting directory metadata: %r' % name)
        if info.flag_bits & 1:
            raise ArchiveError('Encrypted ZIP entries are not accepted')
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ArchiveError('Unsupported compression for this safety helper')
        total += info.file_size
        if info.file_size < 0 or total > max_uncompressed:
            raise ArchiveError('Safety limit: declared uncompressed size too large')
        seen[key] = info
        result.append(info)
    for info in result:
        parts = info.filename.rstrip('/').split('/')
        for i in range(1, len(parts)):
            parent = unicodedata.normalize('NFC', '/'.join(parts[:i])).casefold()
            if parent in seen and not seen[parent].is_dir():
                raise ArchiveError('A parent path is also a file: %r' % info.filename)
    return result
