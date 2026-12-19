"""把 content.json 按选定主题渲染成「内联样式」HTML，供粘贴进公众号编辑器。

公众号会丢弃 class 和外链样式表，只保留内联 style。所以落地时要把主题
压进每个标签的 style 属性。输出：
  themed.html  —— 完整可打开的预览 / 复制源
  fragment.html —— 只有正文片段，用于粘贴进编辑器正文区
"""

import html
import json
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import themes  # noqa: E402

CLOSER_RE = re.compile(r'^(最后|结语|写在最后|总结)')
DISCLAIMER_RE = re.compile(r'^(创作声明|声明|说明|免责声明)')
NUM_RE = re.compile(r'^(\d{1,2}|[一二三四五六七八九十]{1,2})\s*[｜|、.．]\s*')


def esc(s):
    return html.escape(s, quote=False)


def _is_label(text, nxt):
    if nxt is None or nxt.get('t') != 'code':
        return False
    return len(text) <= 26 and not re.search(r'[。！？；]$', text)


def render(blocks, key, mode='fragment'):
    import rich
    return rich.render_body(blocks, key, mode=mode)


def main():
    if len(sys.argv) < 3:
        print('usage: apply.py <content.json> <theme-key> [out-dir]')
        sys.exit(1)
    content = json.load(open(sys.argv[1], encoding='utf-8'))
    key = sys.argv[2]
    if key not in themes.BY_KEY:
        print('unknown theme', key)
        sys.exit(2)
    out_dir = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.abspath(sys.argv[1]))
    frag = render(content['blocks'], key, mode='fragment')
    p = os.path.join(out_dir, 'fragment.html')
    open(p, 'w', encoding='utf-8').write(frag)
    preview_html = render(content['blocks'], key, mode='preview')
    bg = themes.BY_KEY[key]['vars']['bg']
    page = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(content.get("title",""))}</title></head>
<body style="margin:0;background:#e9ecf1;">
<div style="max-width:414px;margin:0 auto;background:#fff;min-height:100vh;">
<div style="padding:26px 22px 0;">
<h1 style="margin:0 0 14px;font-size:22px;line-height:1.5;font-weight:700;color:#191919;font-family:-apple-system,'PingFang SC',sans-serif;">{esc(content.get("title",""))}</h1>
</div>
<div style="padding:0 22px 34px;">
{preview_html}
</div>
</div></body></html>'''
    open(os.path.join(out_dir, 'themed.html'), 'w', encoding='utf-8').write(page)
    print(json.dumps({'fragment': p, 'bytes': len(frag)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
