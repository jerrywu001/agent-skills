#!/usr/bin/env python3
"""Serve the x-article-draft initializer on loopback and persist local settings."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import stat
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from engagement_hook import (
    HookConfigError,
    MAX_IMAGE_BYTES,
    MIME_TO_EXT,
    TOKEN_RE,
    atomic_write_config,
    ensure_data_dir,
    inspect_image_bytes,
    is_managed_image_filename,
    read_config,
    validate_copy,
)

SKILL_ROOT = Path(__file__).resolve().parents[1]
UI_ROOT = SKILL_ROOT / "ui" / "initializer"
DATA_ROOT = SKILL_ROOT / "data"
STAGE_MAX_AGE_SECONDS = 30 * 60
JSON_MAX_BYTES = 16 * 1024
STAGE_DIR_NAME = ".staged"


def _strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _write_stage_file(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(path), flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise


def _safe_stage_dir(data_dir: Path, *, create: bool) -> Path:
    root = ensure_data_dir(data_dir) if create or data_dir.exists() else data_dir
    stage_dir = root / STAGE_DIR_NAME
    if stage_dir.exists() and stage_dir.is_symlink():
        raise HookConfigError("本地暂存目录不能是符号链接。")
    if create:
        stage_dir.mkdir(mode=0o700, exist_ok=True)
    if stage_dir.exists():
        info = stage_dir.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise HookConfigError("本地暂存路径必须是普通目录。")
    return stage_dir


def _read_staged_file(path: Path) -> bytes:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise HookConfigError("暂存图片不存在或不可读取。") from exc
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size <= 0 or info.st_size > MAX_IMAGE_BYTES:
            raise HookConfigError("暂存图片文件类型或大小无效。")
        data = stream.read(MAX_IMAGE_BYTES + 1)
    if len(data) != info.st_size or len(data) > MAX_IMAGE_BYTES:
        raise HookConfigError("暂存图片文件发生变化或超过大小限制。")
    return data


def _remove_old_stages(stage_dir: Path) -> None:
    if not stage_dir.exists():
        return
    cutoff = time.time() - STAGE_MAX_AGE_SECONDS
    for entry in stage_dir.iterdir():
        if not re.fullmatch(r"[a-f0-9]{32}\.stage", entry.name):
            continue
        try:
            info = entry.lstat()
            if stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode) and info.st_mtime < cutoff:
                entry.unlink()
        except OSError:
            continue


class InitServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, address, handler, data_dir: Path, ui_dir: Path):
        super().__init__(address, handler)
        self.data_dir = Path(data_dir)
        self.ui_dir = Path(ui_dir)
        self.store_lock = threading.RLock()


class Handler(BaseHTTPRequestHandler):
    server_version = "XArticleDraftInitializer/1"
    sys_version = ""

    def log_message(self, format_string, *args):
        # Never log request bodies or user copy. Paths are limited to local fixed routes.
        super().log_message(format_string, *args)

    def _send(self, status: int, body: bytes = b"", content_type: str = "application/json; charset=utf-8", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "clipboard-read=(), clipboard-write=(), camera=(), microphone=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
            "connect-src 'self'; font-src 'none'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'",
        )
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)

    def _json(self, status: int, value: dict):
        payload = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(status, payload)

    def _host_ok(self) -> bool:
        expected = "127.0.0.1:%d" % self.server.server_address[1]
        return self.headers.get("Host", "").lower() == expected

    def _write_origin_ok(self) -> bool:
        expected = "http://127.0.0.1:%d" % self.server.server_address[1]
        return self._host_ok() and self.headers.get("Origin") == expected

    def _read_body(self, limit: int) -> bytes:
        if self.headers.get("Transfer-Encoding"):
            raise HookConfigError("不接受分块上传。")
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else -1
        except ValueError as exc:
            raise HookConfigError("请求长度无效。") from exc
        if length <= 0 or length > limit:
            raise HookConfigError("上传大小不符合限制。")
        data = self.rfile.read(length)
        if len(data) != length:
            raise HookConfigError("上传未完整接收。")
        return data

    def do_GET(self):
        if not self._host_ok():
            self._json(403, {"error": "只接受本机初始化页面的请求。", "code": "host_rejected"})
            return
        route = urlsplit(self.path).path
        if route == "/":
            self._serve_ui("index.html", "text/html; charset=utf-8")
        elif route == "/styles.css":
            self._serve_ui("styles.css", "text/css; charset=utf-8")
        elif route == "/app.js":
            self._serve_ui("app.js", "text/javascript; charset=utf-8")
        elif route == "/api/config":
            with self.server.store_lock:
                try:
                    config = read_config(self.server.data_dir)
                except HookConfigError as exc:
                    self._json(409, {"error": str(exc), "code": "settings_invalid"})
                    return
            self._json(200, {"saved": (self.server.data_dir / "engagement-hook.json").exists(), **config})
        elif route == "/api/image/current":
            with self.server.store_lock:
                try:
                    config = read_config(self.server.data_dir)
                    image = config["image"]
                    if image is None:
                        self._json(404, {"error": "尚未配置配图。", "code": "no_image"})
                        return
                    path = self.server.data_dir / image["filename"]
                    data = path.read_bytes()
                except (HookConfigError, OSError) as exc:
                    self._json(409, {"error": str(exc), "code": "image_unavailable"})
                    return
            self._send(200, data, image["mime_type"], {"Content-Disposition": "inline"})
        else:
            self._json(404, {"error": "未找到本地资源。", "code": "not_found"})

    def _serve_ui(self, filename: str, mime: str):
        path = self.server.ui_dir / filename
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_size > 1024 * 1024:
                raise OSError("invalid static file")
            data = path.read_bytes()
        except OSError:
            self._json(500, {"error": "本地初始化页面资源不可用。", "code": "ui_unavailable"})
            return
        self._send(200, data, mime)

    def do_POST(self):
        route = urlsplit(self.path).path
        if not route.startswith("/api/"):
            self._json(404, {"error": "未找到本地接口。", "code": "not_found"})
            return
        if not self._write_origin_ok():
            self._json(403, {"error": "只接受来自本地初始化页面的写入请求。", "code": "origin_rejected"})
            return
        try:
            if route == "/api/stage":
                self._stage_image()
            elif route == "/api/save":
                self._save_settings()
            else:
                self._json(404, {"error": "未找到本地接口。", "code": "not_found"})
        except HookConfigError as exc:
            self._json(400, {"error": str(exc), "code": "invalid_request"})
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self._json(500, {"error": "本地写入失败；现有设置保持不变。", "code": "local_write_failed"})
            self.log_error("local write failed: %s", type(exc).__name__)

    def do_DELETE(self):
        route = urlsplit(self.path).path
        match = re.fullmatch(r"/api/stage/([a-f0-9]{32})", route)
        if not match:
            self._json(404, {"error": "未找到本地接口。", "code": "not_found"})
            return
        if not self._write_origin_ok():
            self._json(403, {"error": "只接受来自本地初始化页面的写入请求。", "code": "origin_rejected"})
            return
        with self.server.store_lock:
            try:
                stage_dir = _safe_stage_dir(self.server.data_dir, create=False)
                path = stage_dir / (match.group(1) + ".stage")
                if path.exists():
                    info = path.lstat()
                    if stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode):
                        path.unlink()
                self._json(200, {"deleted": True})
            except (OSError, HookConfigError):
                self._json(200, {"deleted": False})

    def _stage_image(self):
        content_type = self.headers.get("Content-Type", "")
        if content_type.lower().split(";", 1)[0].strip() not in MIME_TO_EXT:
            raise HookConfigError("只接受 PNG、JPEG 或 WebP 图片。")
        data = self._read_body(MAX_IMAGE_BYTES)
        mime, _ = inspect_image_bytes(data, content_type)
        with self.server.store_lock:
            data_dir = ensure_data_dir(self.server.data_dir)
            stage_dir = _safe_stage_dir(data_dir, create=True)
            _remove_old_stages(stage_dir)
            token = secrets.token_hex(16)
            final = stage_dir / (token + ".stage")
            temp = stage_dir / ("." + token + ".tmp")
            _write_stage_file(temp, data)
            os.replace(str(temp), str(final))
        self._json(201, {"token": token, "mime_type": mime, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

    def _save_settings(self):
        if self.headers.get("Content-Type", "").lower().split(";", 1)[0].strip() != "application/json":
            raise HookConfigError("设置请求必须是 JSON。")
        raw = self._read_body(JSON_MAX_BYTES)
        try:
            request = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_pairs)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise HookConfigError("设置请求不是有效 JSON。") from exc
        expected_keys = {"enabled", "copy", "image_token", "remove_image"}
        if not isinstance(request, dict) or set(request) != expected_keys:
            raise HookConfigError("设置请求字段不完整或包含未知字段。")
        if type(request["enabled"]) is not bool or type(request["remove_image"]) is not bool:
            raise HookConfigError("设置开关格式无效。")
        copy = validate_copy(request["copy"])
        token = request["image_token"]
        if token is not None and (not isinstance(token, str) or not TOKEN_RE.fullmatch(token)):
            raise HookConfigError("图片暂存凭证格式无效。")
        if token is not None and request["remove_image"]:
            raise HookConfigError("不能同时替换和移除配图。")

        with self.server.store_lock:
            data_dir = ensure_data_dir(self.server.data_dir)
            # Refuse to overwrite a malformed existing configuration.
            previous = read_config(data_dir)
            previous_filename = previous["image"]["filename"] if previous["image"] else None
            next_image = None if request["remove_image"] else previous["image"]
            new_image_path = None
            stage_path = None
            if token is not None:
                stage_dir = _safe_stage_dir(data_dir, create=False)
                stage_path = stage_dir / (token + ".stage")
                staged = _read_staged_file(stage_path)
                mime, ext = inspect_image_bytes(staged)
                filename = "engagement-hook-%s.%s" % (secrets.token_hex(16), ext)
                new_image_path = data_dir / filename
                # Unique destination names make the prior image recoverable until config commit.
                _write_stage_file(new_image_path, staged)
                next_image = {
                    "filename": filename,
                    "mime_type": mime,
                    "bytes": len(staged),
                    "sha256": hashlib.sha256(staged).hexdigest(),
                }
            next_config = {
                "schema_version": 1,
                "enabled": request["enabled"],
                "copy": copy,
                "image": next_image,
            }
            try:
                atomic_write_config(data_dir, next_config)
            except Exception:
                if new_image_path is not None:
                    try:
                        new_image_path.unlink()
                    except OSError:
                        pass
                raise
            if stage_path is not None:
                try:
                    stage_path.unlink()
                except OSError:
                    pass
            if previous_filename and previous_filename != (next_image or {}).get("filename") and is_managed_image_filename(previous_filename):
                try:
                    old_path = data_dir / previous_filename
                    old_info = old_path.lstat()
                    if stat.S_ISREG(old_info.st_mode) and not stat.S_ISLNK(old_info.st_mode):
                        old_path.unlink()
                except OSError:
                    pass
        self._json(200, {"saved": True, **next_config})

    def log_error(self, format_string, *args):
        # Keep errors terse and do not print user-provided request fields.
        super().log_error(format_string, *args)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="loopback port (0 selects a free port; default)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    server = InitServer(("127.0.0.1", args.port), Handler, DATA_ROOT, UI_ROOT)
    host, port = server.server_address[:2]
    print("Local initializer ready: http://%s:%d/" % (host, port), flush=True)
    print("Only this local process can write settings; press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
