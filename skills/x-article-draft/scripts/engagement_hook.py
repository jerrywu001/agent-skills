#!/usr/bin/env python3
"""Strict local storage helpers for the optional X Article engagement hook."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_COPY_UTF16 = 1000
MIME_TO_EXT = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
}
FILENAME_RE = re.compile(r"^engagement-hook-([a-f0-9]{32})\.(png|jpg|webp)$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
TOKEN_RE = re.compile(r"^[a-f0-9]{32}$")


class HookConfigError(ValueError):
    """Stored hook settings or upload bytes failed strict validation."""


def utf16_length(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2


def default_config() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "enabled": False, "copy": "", "image": None}


def validate_copy(value: Any) -> str:
    if not isinstance(value, str):
        raise HookConfigError("引导文案必须是文本。")
    if utf16_length(value) > MAX_COPY_UTF16:
        raise HookConfigError("引导文案过长；请控制在 1000 个 UTF-16 字符以内。")
    if any((ord(ch) < 32 and ch not in "\t\n\r") or ord(ch) == 127 for ch in value):
        raise HookConfigError("引导文案包含不支持的控制字符。")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def inspect_image_bytes(data: bytes, declared_mime: str | None = None) -> tuple[str, str]:
    if not isinstance(data, bytes) or not data:
        raise HookConfigError("图片文件为空。")
    if len(data) > MAX_IMAGE_BYTES:
        raise HookConfigError("图片超过 10 MiB 限制。")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime, ext = "image/png", "png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime, ext = "image/jpeg", "jpg"
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        mime, ext = "image/webp", "webp"
    else:
        raise HookConfigError("文件内容不是有效的 PNG、JPEG 或 WebP 图片。")
    if declared_mime and declared_mime.lower().split(";", 1)[0].strip() != mime:
        raise HookConfigError("图片内容与浏览器报告的格式不一致。")
    return mime, ext


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise HookConfigError("设置 JSON 包含重复字段。")
        result[key] = value
    return result


def ensure_data_dir(data_dir: Path) -> Path:
    data_dir = Path(data_dir)
    if data_dir.exists() and data_dir.is_symlink():
        raise HookConfigError("设置目录不能是符号链接。")
    try:
        data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError as exc:
        raise HookConfigError("无法创建本地设置目录。") from exc
    info = data_dir.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise HookConfigError("设置路径必须是普通目录。")
    return data_dir


def _read_regular_file(path: Path, max_bytes: int) -> bytes:
    try:
        info = path.lstat()
    except OSError as exc:
        raise HookConfigError("本地图片文件不存在或不可读取。") from exc
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_size > max_bytes:
        raise HookConfigError("本地设置文件类型或大小不符合要求。")
    try:
        return path.read_bytes()
    except OSError as exc:
        raise HookConfigError("本地设置文件不可读取。") from exc


def validate_config(config: Any, data_dir: Path, *, verify_image: bool = True) -> dict[str, Any]:
    if not isinstance(config, dict) or set(config) != {"schema_version", "enabled", "copy", "image"}:
        raise HookConfigError("设置文件结构不受支持；为避免覆盖，请先检查本地配置。")
    if type(config["schema_version"]) is not int or config["schema_version"] != SCHEMA_VERSION:
        raise HookConfigError("设置文件版本不受支持；未修改现有配置。")
    if type(config["enabled"]) is not bool:
        raise HookConfigError("设置开关格式无效。")
    copy = validate_copy(config["copy"])
    image = config["image"]
    if image is not None:
        if not isinstance(image, dict) or set(image) != {"filename", "mime_type", "bytes", "sha256"}:
            raise HookConfigError("配图设置格式无效。")
        filename = image["filename"]
        match = FILENAME_RE.fullmatch(filename) if isinstance(filename, str) else None
        if not match or image["mime_type"] not in MIME_TO_EXT or MIME_TO_EXT[image["mime_type"]] != match[2]:
            raise HookConfigError("配图路径或格式不受支持。")
        if type(image["bytes"]) is not int or not 0 < image["bytes"] <= MAX_IMAGE_BYTES:
            raise HookConfigError("配图大小记录无效。")
        if not isinstance(image["sha256"], str) or not SHA256_RE.fullmatch(image["sha256"]):
            raise HookConfigError("配图摘要格式无效。")
        if verify_image:
            path = Path(data_dir) / filename
            data = _read_regular_file(path, MAX_IMAGE_BYTES)
            mime, ext = inspect_image_bytes(data)
            if mime != image["mime_type"] or ext != match[2] or len(data) != image["bytes"] or hashlib.sha256(data).hexdigest() != image["sha256"]:
                raise HookConfigError("配图与设置摘要不匹配；未覆盖任何设置。")
    if config["enabled"] and not copy.strip() and image is None:
        raise HookConfigError("启用状态至少需要一段文案或一张配图。")
    return {"schema_version": SCHEMA_VERSION, "enabled": config["enabled"], "copy": copy, "image": image}


def read_config(data_dir: Path, *, verify_image: bool = True) -> dict[str, Any]:
    data_dir = Path(data_dir)
    if not data_dir.exists():
        if data_dir.is_symlink():
            raise HookConfigError("设置目录不能是符号链接。")
        return default_config()
    data_dir = ensure_data_dir(data_dir)
    path = data_dir / "engagement-hook.json"
    if not path.exists():
        return default_config()
    raw = _read_regular_file(path, 16 * 1024)
    try:
        parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HookConfigError("设置文件不是有效 UTF-8 JSON；未修改现有配置。") from exc
    return validate_config(parsed, data_dir, verify_image=verify_image)


def atomic_write_config(data_dir: Path, config: dict[str, Any]) -> None:
    data_dir = ensure_data_dir(data_dir)
    normalized = validate_config(config, data_dir, verify_image=True)
    payload = (json.dumps(normalized, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    fd, temp_name = tempfile.mkstemp(prefix=".engagement-hook-", suffix=".tmp", dir=str(data_dir))
    temp_path = Path(temp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(str(temp_path), str(data_dir / "engagement-hook.json"))
        try:
            dir_fd = os.open(str(data_dir), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            # Atomic rename already succeeded; directory fsync is best-effort on some filesystems.
            pass
    except Exception:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def is_managed_image_filename(filename: Any) -> bool:
    return isinstance(filename, str) and FILENAME_RE.fullmatch(filename) is not None
