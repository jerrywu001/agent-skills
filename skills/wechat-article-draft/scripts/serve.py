"""本地预览服务：起一个 HTTP 服务给手机扫码看排版，等用户点底部确认后返回选择。

用法：
  python3 serve.py <workdir> [--mode article|init] [--port 8765] [--timeout 1800] [--pc] [--no-open]

--pc：PC 场景，不打印/不写二维码，改为直接在本机浏览器后台标签页打开
      预览页（http://127.0.0.1:<port>/），模板选择与确认逻辑不变。

workdir 里需要 content.json（由 md_content.py 或 init 模拟文章生成）。
确认结果写到 <workdir>/selection.json，服务随后退出。
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview  # noqa: E402
import themes  # noqa: E402

CONFIG = os.path.expanduser('~/.claude/skills/wechat-article-draft/config.json')


def load_config():
    try:
        return json.load(open(CONFIG, encoding='utf-8'))
    except Exception:
        return {}


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    json.dump(cfg, open(CONFIG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def lan_ip():
    """优先取 Wi-Fi / 以太网网卡的地址，避免拿到 VPN / 虚拟网卡的 198.18.x.x。"""
    for dev in ('en0', 'en1'):
        try:
            ip = subprocess.run(['ipconfig', 'getifaddr', dev], capture_output=True,
                                text=True, timeout=3).stdout.strip()
            if ip and ip.count('.') == 3 and not ip.startswith(('169.254.', '198.18.')):
                return ip
        except Exception:
            pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('223.5.5.5', 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith('198.18.'):
            return ip
    except Exception:
        pass
    return '127.0.0.1'


def make_handler(workdir, page_bytes, done, mode):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split('?')[0]
            if path in ('/', '/index.html'):
                self._send(200, page_bytes, 'text/html; charset=utf-8')
                return
            rel = path.lstrip('/')
            full = os.path.normpath(os.path.join(workdir, rel))
            if not full.startswith(os.path.abspath(workdir)):
                self._send(403, b'forbidden', 'text/plain')
                return
            if os.path.isfile(full):
                ctype = 'application/octet-stream'
                low = full.lower()
                if low.endswith(('.jpg', '.jpeg')):
                    ctype = 'image/jpeg'
                elif low.endswith('.png'):
                    ctype = 'image/png'
                elif low.endswith('.webp'):
                    ctype = 'image/webp'
                elif low.endswith('.gif'):
                    ctype = 'image/gif'
                elif low.endswith('.svg'):
                    ctype = 'image/svg+xml'
                elif low.endswith('.mp4'):
                    ctype = 'video/mp4'
                self._send(200, open(full, 'rb').read(), ctype)
            else:
                self._send(404, b'not found', 'text/plain')

        def do_POST(self):
            if self.path.split('?')[0] != '/api/confirm':
                self._send(404, b'not found', 'text/plain')
                return
            length = int(self.headers.get('Content-Length') or 0)
            raw = self.rfile.read(length) if length else b'{}'
            try:
                data = json.loads(raw or b'{}')
            except Exception:
                data = {}
            key = data.get('theme') or 'official'
            if key not in themes.BY_KEY:
                key = 'official'
            result = {
                'theme': key,
                'name': themes.BY_KEY[key]['name'],
                'mode': mode,
                'at': time.strftime('%Y-%m-%d %H:%M:%S'),
            }
            json.dump(result, open(os.path.join(workdir, 'selection.json'), 'w',
                                   encoding='utf-8'), ensure_ascii=False, indent=1)
            if mode == 'init':
                cfg = load_config()
                cfg['default_theme'] = key
                cfg['updated_at'] = result['at']
                save_config(cfg)
            self._send(200, b'{"ok":true}', 'application/json')
            done.set()

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('workdir')
    ap.add_argument('--mode', default='article', choices=['article', 'init'])
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--timeout', type=int, default=1800)
    ap.add_argument('--initial', default=None)
    ap.add_argument('--pc', action='store_true',
                    help='PC 预览：跳过二维码输出，直接在浏览器后台打开预览标签页')
    ap.add_argument('--no-open', action='store_true',
                    help='配合 --pc：只跳过二维码，不自动打开浏览器标签页')
    args = ap.parse_args()

    workdir = os.path.abspath(args.workdir)
    content = json.load(open(os.path.join(workdir, 'content.json'), encoding='utf-8'))

    if args.initial:
        initial = args.initial
    elif args.mode == 'init':
        initial = load_config().get('default_theme', 'official')
    else:
        initial = load_config().get('default_theme', 'official')
    if initial not in themes.BY_KEY:
        initial = 'official'

    html_text = preview.build(
        content,
        initial=initial,
        mode=args.mode,
        account=content.get('account', ''),
        date=content.get('date', ''),
        pc=args.pc,
    )
    page_bytes = html_text.encode('utf-8')

    done = threading.Event()
    handler = make_handler(workdir, page_bytes, done, args.mode)
    httpd = ThreadingHTTPServer(('0.0.0.0', args.port), handler)

    if args.pc:
        url = f'http://127.0.0.1:{args.port}/'
        print('', flush=True)
        print('  PC 预览已启动：' + url, flush=True)
        print('  当前默认：' + themes.BY_KEY[initial]['name']
              + ('（点确认就是保持这套）' if args.mode == 'init' else '（点确认就是不调整）'), flush=True)
        print('  等待确认中…（Ctrl+C 取消，超时 ' + str(args.timeout) + 's）', flush=True)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        if not args.no_open:
            try:
                if sys.platform == 'darwin':
                    subprocess.Popen(['open', '-g', url], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                elif sys.platform.startswith('linux'):
                    subprocess.Popen(['xdg-open', url], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                else:
                    import webbrowser
                    webbrowser.open(url, new=2, autoraise=False)
                print('  已在浏览器后台标签页打开预览页。', flush=True)
            except Exception as exc:
                print('  （自动打开浏览器失败：%s；请手动打开上面的地址）' % exc, flush=True)
    else:
        url = f'http://{lan_ip()}:{args.port}/'
        import qrterm
        # 纯文本二维码（无 ANSI、半块字符），供对话界面的文字回复直接贴出
        qr_plain = qrterm.render_plain(url)
        qr_path = os.path.join(workdir, 'qr.txt')
        with open(qr_path, 'w', encoding='utf-8') as fh:
            fh.write(url + '\n\n' + qr_plain + '\n')
        print('', flush=True)
        print('  用手机扫码，或直接打开： ' + url, flush=True)
        print('  纯文本二维码已写入：' + qr_path, flush=True)
        print('', flush=True)
        print(qr_plain, flush=True)
        print('', flush=True)
        print('  当前默认：' + themes.BY_KEY[initial]['name']
              + ('（点确认就是保持这套）' if args.mode == 'init' else '（点确认就是不调整）'), flush=True)
        print('  等待确认中…（Ctrl+C 取消，超时 ' + str(args.timeout) + 's）', flush=True)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

    ok = done.wait(timeout=args.timeout)
    httpd.shutdown()

    sel_path = os.path.join(workdir, 'selection.json')
    if ok and os.path.exists(sel_path):
        sel = json.load(open(sel_path, encoding='utf-8'))
        print('', flush=True)
        print('  已确认：' + sel['name'] + '（' + sel['theme'] + '）', flush=True)
        print('  ' + sel_path, flush=True)
        if args.mode == 'init':
            print('  已写入全局默认排版：' + sel['theme'], flush=True)
    else:
        print('', flush=True)
        print('  超时未确认，按「官方默认样式不变」处理。', flush=True)
        json.dump({'theme': initial, 'name': themes.BY_KEY[initial]['name'],
                   'mode': args.mode, 'timeout': True,
                   'at': time.strftime('%Y-%m-%d %H:%M:%S')},
                  open(sel_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
