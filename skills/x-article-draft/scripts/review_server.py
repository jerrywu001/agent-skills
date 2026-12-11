#!/usr/bin/env python3
"""Token-scoped LAN article review. Never opens a browser or connects to X."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import urlsplit
import urllib.request

from prepare_article import Tree, Node, digest, markdown

UI = Path(__file__).resolve().parents[1] / "ui" / "review"
MAX_FILE = 20 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
PRIVATE_V4 = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


class ReviewError(ValueError):
    pass


def strict_json(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ReviewError("JSON 出现重复字段。")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs)


def atomic_json(path, value):
    temporary = path.with_name("." + path.name + "-" + secrets.token_hex(6))
    try:
        fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_file(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ReviewError("预览文件不存在、过大或不是普通文件。")
    raw = path.read_bytes()
    if len(raw) > limit:
        raise ReviewError("预览文件超过大小限制。")
    return raw


def image_mime(raw):
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    raise ReviewError("预览只接受 PNG、JPEG、WebP 或 GIF 图片，不向手机暴露其他本地文件。")


def local_host(value):
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as exc:
        raise ReviewError("请使用本机实际的局域网 IPv4 地址。") from exc
    if not any(address in n for n in PRIVATE_V4):
        raise ReviewError("只允许明确的局域网 IPv4，不允许 0.0.0.0、回环地址或公网地址。")
    return str(address)


class Snapshot:
    def __init__(self, manifest_path):
        self.path = Path(manifest_path).expanduser().resolve()
        raw = read_file(self.path, 4 * 1024 * 1024)
        self.manifest_sha = hashlib.sha256(raw).hexdigest()
        self.manifest = m = strict_json(raw)
        if m.get("schema_version") != 1 or m.get("mode") != "draft-only" or m.get("ready") is not True:
            raise ReviewError("必须先编译出 ready=true 的 draft-only 清单。")
        if any(i.get("severity") == "error" for i in m.get("issues", [])):
            raise ReviewError("清单有未处理错误，不能开放预览。")
        if digest(m["body_html"]) != m["body_html_sha256"]:
            raise ReviewError("正文与清单摘要不匹配。")
        self.files = [(self.path, self.manifest_sha)]
        source = Path(m["source"])
        if hashlib.sha256(read_file(source, 2 * 1024 * 1024)).hexdigest() != m["source_sha256"]:
            raise ReviewError("文章已改动，请重新编译后预览。")
        self.files.append((source, m["source_sha256"]))
        self.assets = {}
        self.asset_paths = {}
        self.total = 0
        self.cover = self.add_asset(m["cover"]) if m.get("cover") else None
        tree = Tree()
        tree.feed(m["body_html"])
        self.components = {c["anchor"]: c for c in m["components"]}
        if len(self.components) != len(m["components"]):
            raise ReviewError("清单组件锚点不唯一。")
        self.seen = []
        self.body = "".join(self.render(n) for n in tree.root.children)
        if self.seen != list(self.components):
            raise ReviewError("组件顺序或锚点与正文不匹配。")
        closure = self.manifest_sha + "".join(sha for _, sha in self.files[1:])
        self.review_id = digest(closure)

    def add_asset(self, asset):
        if asset.get("kind") != "local" or not asset.get("exists"):
            raise ReviewError("图片尚未在本地就绪。")
        path = Path(asset["path"])
        raw = read_file(path, MAX_FILE)
        sha = hashlib.sha256(raw).hexdigest()
        if asset.get("sha256") and asset["sha256"] != sha:
            raise ReviewError("图片已变更，请重新编译。")
        if sha not in self.assets:
            self.total += len(raw)
            if self.total > MAX_TOTAL:
                raise ReviewError("预览图片总大小超过 64 MiB。")
            self.assets[sha] = (raw, image_mime(raw))
        if str(path) not in self.asset_paths:
            self.files.append((path, sha))
            self.asset_paths[str(path)] = sha
        return sha

    def current(self):
        try:
            return all(hashlib.sha256(read_file(p, MAX_FILE)).hexdigest() == sha for p, sha in self.files)
        except (OSError, ReviewError):
            return False

    def render(self, n):
        if isinstance(n, str):
            return html.escape(n)
        if n.tag == "p" and n.text() in self.components:
            c = self.components[n.text()]
            if n.text() in self.seen:
                raise ReviewError("重复组件锚点。")
            self.seen.append(n.text())
            kind = c["kind"]
            if kind == "code":
                return '<figure class="code"><figcaption>' + html.escape(c.get("language") or "代码") + '</figcaption><pre><code>' + html.escape(c["text"]) + '</code></pre></figure>'
            if kind == "table":
                t = Tree()
                t.feed(markdown.markdown(c["markdown"], extensions=["tables"]))
                return '<div class="table-scroll" tabindex="0" aria-label="文章表格，可横向滚动">' + "".join(self.render(x) for x in t.root.children) + '</div>'
            if kind == "image":
                asset = self.add_asset(c["asset"])
                return '<figure><img src="assets/' + asset + '" alt="' + html.escape(c.get("alt", ""), quote=True) + '" loading="lazy"></figure>'
            if kind == "divider":
                return "<hr>"
            if kind in {"posts", "link-preview"}:
                url = c["url"]
                if urlsplit(url).scheme not in {"http", "https"}:
                    raise ReviewError("卡片链接无效。")
                return '<aside class="external">X 草稿中的原生卡片将在同步时创建。<a href="' + html.escape(url, quote=True) + '" target="_blank" rel="noopener noreferrer">查看原链接</a></aside>'
            raise ReviewError("尚未支持的预览组件，停止而非省略。")
        allowed = {"p", "h1", "h2", "h3", "ul", "ol", "li", "blockquote", "strong", "em", "code", "a", "br", "del", "s", "table", "thead", "tbody", "tr", "td", "th"}
        if n.tag not in allowed:
            raise ReviewError("正文含不支持的 HTML，不能安全预览：" + n.tag)
        attrs = ""
        if n.tag == "a":
            href = n.attrs.get("href", "")
            if urlsplit(href).scheme not in {"https", "http", "mailto"}:
                raise ReviewError("正文链接无效。")
            attrs = ' href="' + html.escape(href, quote=True) + '" rel="noopener noreferrer" target="_blank"'
        if n.tag == "ol" and n.attrs.get("start", "").isdigit():
            attrs = ' start="' + n.attrs["start"] + '"'
        tag = "h2" if n.tag == "h1" else "h3" if n.tag == "h2" else n.tag
        return "<" + tag + attrs + ">" + "".join(self.render(c) for c in n.children) + ("" if tag == "br" else "</" + tag + ">")


def qr_png(url):
    # Use an installed encoder, never a remote QR service or an improvised pattern.
    try:
        import qrcode
        image = qrcode.make(url, border=4)
    except ImportError:
        try:
            from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
            from PIL import Image, ImageDraw
        except ImportError as exc:
            raise ReviewError("缺少本地二维码组件。需要 qrcode（含 Pillow）或 reportlab + Pillow；先征得用户同意再安装。") from exc
        code = QRCode(None, QRErrorCorrectLevel.M)
        code.addData(url)
        code.make()
        scale, quiet = 10, 4
        image = Image.new("RGB", ((code.moduleCount + quiet * 2) * scale,) * 2, "white")
        draw = ImageDraw.Draw(image)
        for row in range(code.moduleCount):
            for col in range(code.moduleCount):
                if code.isDark(row, col):
                    x, y = (col + quiet) * scale, (row + quiet) * scale
                    draw.rectangle((x, y, x + scale - 1, y + scale - 1), fill="black")
    import io
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


class ReviewServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, snapshot, ttl=3600, session=None):
        self.snapshot = snapshot
        self.token = urlsplit(session["url"]).path.split("/")[2] if session else secrets.token_urlsafe(24)
        self.event = threading.Event()
        self.lock = threading.Lock()
        self.expires = session["expires_at"] if session else time.time() + ttl
        super().__init__(address, Handler)
        self.host = f"{self.server_address[0]}:{self.server_address[1]}"
        self.prefix = "/r/" + self.token + "/"
        self.url = "http://" + self.host + self.prefix
        self.qr = qr_png(self.url)
        self.approval_path = snapshot.path.parent / "review-approval.json"
        template = (UI / "index.html").read_text(encoding="utf-8")
        cover = '<img class="cover" src="assets/' + snapshot.cover + '" alt="文章封面">' if snapshot.cover else ""
        thumbnail = '<img src="assets/' + snapshot.cover + '" alt="">' if snapshot.cover else ""
        scene = '<img class="scene-photo" src="assets/' + snapshot.cover + '" alt="" decoding="async">' if snapshot.cover else ""
        fields = {"TITLE": html.escape(snapshot.manifest["title"]), "COVER": cover,
                  "BODY": snapshot.body, "REVIEW_ID": snapshot.review_id, "THUMB": thumbnail, "SCENE": scene}
        self.page = re.sub(r"\{\{(TITLE|COVER|BODY|REVIEW_ID|THUMB|SCENE)\}\}", lambda m: fields[m[1]], template).encode()

    def get_request(self):
        request, address = super().get_request()
        request.settimeout(25)
        return request, address

    def status(self):
        current = self.snapshot.current()
        expired = time.time() >= self.expires
        receipt, _ = approval_info(self.snapshot)
        approved = receipt["approved"] and current and not expired
        result = {"mode": "draft-only", "review_id": self.snapshot.review_id, "current": current,
                  "expired": expired, "approved": approved,
                  "status": "expired" if expired else "stale" if not current else "approved" if approved else "waiting",
                  "sync_phase": "pending" if approved else None}
        if approved:
            try:
                progress = read_progress(self.snapshot)
                if progress:
                    result.update({k: progress[k] for k in ("sync_phase", "message", "draft_url", "updated_at") if k in progress})
            except (OSError, ReviewError, ValueError, TypeError):
                result.update(sync_phase="unknown", message="确认已保存，但同步进度暂时无法读取。请回到原对话检查，不要重复确认。")
        return result


class Handler(BaseHTTPRequestHandler):
    server_version = "XArticleLocalReview/1"
    sys_version = ""

    def log_message(self, *args):
        pass  # Never log the bearer URL, content, or phone address.

    def send(self, status, body=b"", mime="application/json; charset=utf-8"):
        self.send_response(status)
        for key, value in {"Content-Type": mime, "Content-Length": str(len(body)), "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Cross-Origin-Resource-Policy": "same-origin", "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"}.items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def send_json(self, status, value):
        self.send(status, json.dumps(value, ensure_ascii=False).encode())

    def route(self):
        if self.headers.get("Host") != self.server.host or self.path.find("?") >= 0 or self.path.find("#") >= 0:
            return None
        if not self.path.startswith(self.server.prefix):
            return None
        return self.path[len(self.server.prefix):]

    def do_GET(self):
        route = self.route()
        if route is None:
            self.send_json(404, {"error": "预览地址无效。"})
            return
        s = self.server
        status = s.status()
        if route in {"status", "wait"}:
            if route == "wait" and status["status"] == "waiting":
                s.event.wait(20)
            self.send_json(200, s.status())
        elif status["expired"]:
            self.send_json(410, {"error": "预览已到期，请重新生成二维码。"})
        elif route == "":
            self.send(200, s.page, "text/html; charset=utf-8")
        elif route in {"review.css", "review.js", "interaction.js", "theme.js"}:
            mime = "text/css; charset=utf-8" if route.endswith("css") else "text/javascript; charset=utf-8"
            path = UI.parent / "shared" / route if route == "interaction.js" else UI / route
            self.send(200, path.read_bytes(), mime)
        elif route == "qr.png":
            self.send(200, s.qr, "image/png")
        elif route.startswith("assets/") and route[7:] in s.snapshot.assets:
            raw, mime = s.snapshot.assets[route[7:]]
            self.send(200, raw, mime)
        else:
            self.send_json(404, {"error": "未找到预览资源。"})

    def do_POST(self):
        s = self.server
        if self.route() != "approve" or self.headers.get("Origin") != "http://" + s.host:
            self.send_json(403, {"error": "只接受当前预览页的确认操作。"})
            return
        try:
            if self.headers.get("Transfer-Encoding") or self.headers.get_content_type() != "application/json":
                raise ReviewError("请求格式无效。")
            length = int(self.headers.get("Content-Length", "-1"))
            if not 0 < length <= 1024:
                raise ReviewError("请求长度无效。")
            value = strict_json(self.rfile.read(length))
            if value != {"action": "approve-draft-only", "review_id": s.snapshot.review_id}:
                raise ReviewError("确认内容与预览版本不匹配。")
            with s.lock:
                status = s.status()
                if not status["current"] or status["expired"]:
                    self.send_json(409, {"error": "文章、配图或清单已变更／过期。请重新扫码确认。", **status})
                    return
                if not status["approved"]:
                    atomic_json(s.approval_path, {"schema_version": 1, "mode": "draft-only", "review_id": s.snapshot.review_id,
                                               "manifest_sha256": s.snapshot.manifest_sha, "confirmed_at": int(time.time()),
                                               "expires_at": int(s.expires), "approved": True})
                s.event.set()
                self.send_json(200, s.status())
        except (ReviewError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            self.send_json(400, {"error": "确认请求无效，未授予同步权限。"})
        except OSError:
            self.send_json(500, {"error": "未能保存确认结果，请稍后重试。"})


def approval_info(snap):
    result = {"approved": False, "mode": "draft-only", "status": "waiting", "review_id": snap.review_id}
    try:
        raw = read_file(snap.path.parent / "review-approval.json", 4096)
        receipt = strict_json(raw)
        valid = (receipt.get("schema_version") == 1 and receipt.get("approved") is True and receipt.get("mode") == "draft-only"
                 and receipt.get("review_id") == snap.review_id and receipt.get("manifest_sha256") == snap.manifest_sha
                 and type(receipt.get("expires_at")) in (int, float) and time.time() < receipt["expires_at"])
    except (OSError, ReviewError, ValueError, TypeError, AttributeError):
        return result, None
    result.update(approved=valid, status="approved" if valid else "stale-or-expired")
    return result, hashlib.sha256(raw).hexdigest() if valid else None


def check_approval(manifest):
    return approval_info(Snapshot(manifest))[0]


def valid_draft_url(value):
    if not isinstance(value, str) or not re.fullmatch(r"https://x\.com/compose/articles/edit/[0-9]+", value):
        raise ReviewError("只能记录本次已核验的 X 草稿编辑链接，不能记录发布或其他网站链接。")
    return value


def read_progress(snap):
    path = snap.path.parent / "review-sync.json"
    if not path.exists():
        return None
    value = strict_json(read_file(path, 8192))
    if (not isinstance(value, dict) or value.get("schema_version") != 1 or value.get("mode") != "draft-only"
            or value.get("sync_phase") not in {"received", "syncing", "completed", "failed"}):
        raise ReviewError("同步进度记录损坏，停止而非重置。")
    _, approval_sha = approval_info(snap)
    if value.get("review_id") != snap.review_id or value.get("approval_sha256") != approval_sha:
        return None
    if value.get("draft_url"):
        valid_draft_url(value["draft_url"])
    return value


@contextmanager
def progress_lock(snap):
    path = snap.path.parent / "review-sync.lock"
    try:
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ReviewError("另一个进度命令正在处理本次确认。不要重复同步；若进程已中断，先核实锁和草稿状态。") from exc
    try:
        os.close(fd)
        yield
    finally:
        path.unlink(missing_ok=True)


def record_progress(manifest, phase, attempt_id=None, draft_url=None, message=None, retry=False):
    snap = Snapshot(manifest)
    with progress_lock(snap):
        approval, approval_sha = approval_info(snap)
        if not snap.current():
            raise ReviewError("文章或配图刚刚变更，不能继续同步本版。")
        if not approval["approved"]:
            raise ReviewError("本版尚未有效确认，不能接收或同步。")
        previous = read_progress(snap)
        if phase == "received" and previous:
            return {**approval, **previous}
        if phase == "syncing":
            if previous and previous["sync_phase"] in {"syncing", "completed"}:
                raise ReviewError("本版已经在同步或已完成，不重复创建草稿。请先核对现有进度。")
            if previous and previous["sync_phase"] == "failed" and not retry:
                raise ReviewError("上次同步失败。先核对是否已有部分草稿，再显式 --retry；不得盲目重试。")
            attempt_id = secrets.token_hex(16)
        elif phase in {"completed", "failed"}:
            if not previous or previous["sync_phase"] != "syncing" or not attempt_id or attempt_id != previous.get("attempt_id"):
                raise ReviewError("只能由本次同步任务记录结果；旧任务不能覆盖新进度。")
        elif phase != "received":
            raise ReviewError("无效的同步阶段。")
        if phase == "completed" and not draft_url:
            raise ReviewError("完成前必须提供已刷新核验的草稿编辑链接。")
        if draft_url:
            valid_draft_url(draft_url)
        if phase == "failed" and not message:
            raise ReviewError("同步失败须说明用户能理解的原因。")
        if message and (len(message) > 400 or any(ord(c) < 32 and c not in "\n\t" for c in message)):
            raise ReviewError("状态说明应为 400 字以内的普通文本。")
        value = {"schema_version": 1, "mode": "draft-only", "review_id": snap.review_id,
                 "approval_sha256": approval_sha, "sync_phase": phase, "updated_at": int(time.time())}
        if attempt_id:
            value["attempt_id"] = attempt_id
        if draft_url or previous and previous.get("draft_url"):
            value["draft_url"] = draft_url or previous["draft_url"]
        if message:
            value["message"] = message
        atomic_json(snap.path.parent / "review-sync.json", value)
        return {**approval, **value}


def receive_confirmation(manifest):
    return record_progress(manifest, "received")


def resume_session(snap, host, port):
    session = strict_json(read_file(snap.path.parent / "review-session.json", 4096))
    parsed = urlsplit(session["url"])
    if (parsed.scheme != "http" or parsed.hostname != host or not parsed.port or parsed.query or parsed.fragment
            or parsed.username or not re.fullmatch(r"/r/[A-Za-z0-9_-]{24,128}/", parsed.path)
            or port not in (0, parsed.port) or session.get("review_id") != snap.review_id
            or type(session.get("expires_at")) not in (int, float) or time.time() >= session["expires_at"]):
        raise ReviewError("原预览会话已失效或与本版不符，不能复用二维码。")
    return session, parsed.port


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("--manifest", type=Path, required=True)
    serve.add_argument("--host", required=True, help="Explicit local RFC1918 IPv4; never 0.0.0.0")
    serve.add_argument("--port", type=int, default=0)
    serve.add_argument("--ttl", type=int, default=3600)
    serve.add_argument("--resume", action="store_true", help="Restore this exact session without clearing approval or changing its URL/expiry")
    sync = sub.add_parser("sync")
    sync.add_argument("--manifest", type=Path, required=True)
    sync.add_argument("--state", choices=("received", "syncing", "completed", "failed"), required=True)
    sync.add_argument("--attempt-id")
    sync.add_argument("--draft-url")
    sync.add_argument("--message")
    sync.add_argument("--retry", action="store_true")
    for name in ("check", "wait"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--manifest", type=Path, required=True)
        if name == "wait":
            cmd.add_argument("--timeout", type=int, default=3600)
    args = p.parse_args()
    try:
        if args.command == "serve":
            host = local_host(args.host)
            if not 60 <= args.ttl <= 86400 or not 0 <= args.port <= 65535:
                raise ReviewError("预览有效期为 60 至 86400 秒，端口为 0 至 65535。")
            snap = Snapshot(args.manifest)
            session, port = resume_session(snap, host, args.port) if args.resume else (None, args.port)
            server = ReviewServer((host, port), snap, ttl=args.ttl, session=session)
            # Bind first: a port/startup failure must not erase a valid approval.
            if not args.resume:
                snap.path.parent.joinpath("review-approval.json").unlink(missing_ok=True)
            qr = snap.path.parent / "review-qr.png"
            qr.write_bytes(server.qr)
            qr.chmod(0o600)
            session = {"pid": os.getpid(), "url": server.url, "review_id": snap.review_id, "expires_at": server.expires}
            atomic_json(snap.path.parent / "review-session.json", session)
            print(json.dumps({"status": "waiting", "mode": "draft-only", "review_url": server.url, "qr_path": str(qr), "pid": os.getpid(), "expires_at": int(server.expires)}, ensure_ascii=False), flush=True)
            expiry = threading.Timer(max(0, server.expires - time.time()), server.shutdown)
            expiry.daemon = True
            expiry.start()
            try:
                server.serve_forever(poll_interval=0.25)
            finally:
                expiry.cancel()
                server.server_close()
            return 0
        if args.command == "sync":
            result = record_progress(args.manifest, args.state, args.attempt_id, args.draft_url, args.message, args.retry)
            print(json.dumps(result, ensure_ascii=False))
            return 0
        if args.command == "check":
            result = check_approval(args.manifest)
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["approved"] else 3
        if not 1 <= args.timeout <= 86400:
            raise ReviewError("等待超时必须为 1 至 86400 秒。")
        # Approval is durable state, not a one-shot notification. A phone may
        # confirm before the agent starts waiting or after a previous wait ends.
        checked = check_approval(args.manifest)
        if checked["approved"]:
            print(json.dumps(receive_confirmation(args.manifest), ensure_ascii=False))
            return 0
        snap = Snapshot(args.manifest)
        session = strict_json(read_file(snap.path.parent / "review-session.json", 4096))
        parsed = urlsplit(session["url"])
        if parsed.scheme != "http" or not parsed.port or parsed.query or parsed.fragment or parsed.username:
            raise ReviewError("预览会话地址无效。")
        local_host(parsed.hostname)
        if session.get("review_id") != snap.review_id or not parsed.path.startswith("/r/") or not parsed.path.endswith("/"):
            raise ReviewError("会话与文章不匹配。")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline:
            try:
                with opener.open(session["url"] + "wait", timeout=min(25, max(1, deadline-time.monotonic()))) as response:
                    result = strict_json(response.read(8192))
            except OSError:
                checked = check_approval(args.manifest)
                if checked["approved"]:
                    print(json.dumps(receive_confirmation(args.manifest), ensure_ascii=False))
                    return 0
                if time.monotonic() >= deadline:
                    break
                raise
            if result.get("status") != "waiting":
                checked = check_approval(args.manifest)
                print(json.dumps(receive_confirmation(args.manifest) if checked["approved"] else checked, ensure_ascii=False))
                return 0 if checked["approved"] else 3
        checked = check_approval(args.manifest)
        if checked["approved"]:
            print(json.dumps(receive_confirmation(args.manifest), ensure_ascii=False))
            return 0
        print(json.dumps({"approved": False, "status": "timeout", "mode": "draft-only"}))
        return 3
    except (ReviewError, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"approved": False, "status": "blocked", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
