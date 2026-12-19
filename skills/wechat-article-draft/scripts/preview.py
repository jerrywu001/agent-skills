"""把 content.json 渲染成可切换主题的预览页（含底部确认按钮）。

预览页只做本地展示：点主题即时换样式，点底部按钮把选择回传给本地服务，
由终端侧决定是否真正调整排版。这里不做任何公众号写入。
"""

import colorsys
import html
import json
import os
import re
from html.parser import HTMLParser

import themes
import rich


# ---------- 深色模式：按官方公众号深色规则近似转换内联颜色 ----------
_COLOR_TOKEN_RE = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)')


def _parse_color(tok):
    t = tok.strip()
    try:
        if t.startswith('#'):
            h = t[1:]
            if len(h) == 3:
                r, g, b = (int(c * 2, 16) / 255 for c in h)
                a = 1.0
            elif len(h) == 6:
                r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
                a = 1.0
            elif len(h) == 8:
                r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
                a = int(h[6:8], 16) / 255
            else:
                return None
        else:
            m = re.match(r'rgba?\(([^)]*)\)', t)
            if not m:
                return None
            parts = [x.strip() for x in m.group(1).split(',')]
            if len(parts) < 3:
                return None
            def chan(x):
                return float(x[:-1]) / 100 if x.endswith('%') else float(x) / 255
            r, g, b = chan(parts[0]), chan(parts[1]), chan(parts[2])
            a = float(parts[3]) if len(parts) > 3 else 1.0
    except Exception:
        return None
    return r, g, b, a


def _fmt_color(h, l, s, a):
    r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    r8, g8, b8 = (max(0, min(255, round(x * 255))) for x in (r, g, b))
    if a >= 0.999:
        return '#%02x%02x%02x' % (r8, g8, b8)
    a = round(a, 3)
    return 'rgba(%d,%d,%d,%s)' % (r8, g8, b8, ('%g' % a))


def _dark_map(tok, role):
    p = _parse_color(tok)
    if not p:
        return tok
    r, g, b, a = p
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if role == 'text':
        if s < 0.18:
            if l < 0.55:
                nl = max(0.52, min(0.72, 0.64 - l * 0.18))
                return _fmt_color(h, nl, s * 0.5, a)
            return tok
        nl = min(0.78, max(l, 0.66))
        return _fmt_color(h, nl, min(s, 0.82), a)
    if role == 'bg':
        if s < 0.12:
            if l > 0.72:
                return _fmt_color(h, 0.17, min(s, 0.1), a)
            if l < 0.22:
                return _fmt_color(h, 0.22, min(s, 0.4), a)
            return tok
        if l > 0.78:
            # 微信夜间对浅色块是压暗+降饱和，不是提到近黑高饱和。
            # 米色/淡紫等 l≈0.8 的软底，夜间实际接近灰褐/灰紫（l≈0.4）。
            return _fmt_color(h, 0.40, min(s, 0.24), a)
        if l > 0.5:
            # 橙色表头等中等亮度块，夜间压成深灰褐。
            return _fmt_color(h, 0.26, min(s, 0.24), a)
        if l < 0.3:
            return _fmt_color(h, 0.26, min(s, 0.6), a)
        return tok
    if role == 'border':
        # 微信夜间对边框不是简单提亮，暖色边框基本压暗成深灰；
        # 模拟预览按官方观感统一降亮降饱和，避免金/橙线在深色下过亮。
        if s < 0.12:
            if l > 0.3:
                return _fmt_color(h, 0.26, min(s, 0.12), a)
            return tok
        return _fmt_color(h, min(0.26, l * 0.45), min(s, 0.28), a)
    if role == 'shadow':
        if s < 0.15 and l > 0.7:
            return _fmt_color(h, 0.12, 0, a)
        return tok
    return tok


def _style_bg_token(style):
    """返回元素自身声明的背景色 token（无则 None）。"""
    for decl in style.split(';'):
        if ':' not in decl:
            continue
        k, v = decl.split(':', 1)
        if k.strip().lower() in ('background', 'background-color'):
            m = _COLOR_TOKEN_RE.search(v)
            if m:
                return m.group(0)
    return None


def _bg_is_dark(tok):
    """映射后的背景是否偏暗（决定其上的文字要不要转浅）。"""
    if not tok:
        return True
    p = _parse_color(tok)
    if not p:
        return True
    r, g, b, a = p
    if a < 0.5:
        return True
    _, l, _ = colorsys.rgb_to_hls(r, g, b)
    return l < 0.5


def _darken_style(style, inherited_bg=None):
    own = _style_bg_token(style)
    eff_bg = _dark_map(own, 'bg') if own else inherited_bg
    light_text = not _bg_is_dark(eff_bg)
    out = []
    for decl in style.split(';'):
        if ':' not in decl:
            out.append(decl)
            continue
        k, v = decl.split(':', 1)
        kl = k.strip().lower()
        if kl == 'color':
            role = 'text'
        elif kl in ('background', 'background-color'):
            role = 'bg'
        elif kl.startswith('border') or kl.startswith('outline'):
            role = 'border'
        elif kl in ('box-shadow', 'text-shadow'):
            role = 'shadow'
        else:
            role = None
        if role == 'text' and light_text:
            # 微信夜间对文字会统一转浅，即使背景仍是浅色块；
            # 这就是为什么真实夜间里淡紫/米色块上的文字看着更灰/更亮。
            v = _COLOR_TOKEN_RE.sub(lambda m: _dark_map(m.group(0), 'text'), v)
            out.append(k + ':' + v)
            continue
        if role:
            v = _COLOR_TOKEN_RE.sub(lambda m: _dark_map(m.group(0), role), v)
        out.append(k + ':' + v)
    return ';'.join(out)


class _DarkWalker(HTMLParser):
    """按元素自身的背景判断文字是否转浅，并把有效背景传给子元素。"""

    VOID = {'img', 'br', 'hr', 'input', 'meta', 'link', 'source'}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.stack = []

    def _emit(self, tag, attrs, close=False):
        parts = [tag]
        for k, v in attrs:
            if v is None:
                parts.append(k)
            else:
                parts.append('%s="%s"' % (k, html.escape(v, quote=True)))
        return '<' + ('/' if close else '') + ' '.join(parts) + '>'

    def handle_starttag(self, tag, attrs):
        style = dict(attrs).get('style')
        inherited = self.stack[-1] if self.stack else None
        eff = inherited
        if style:
            own = _style_bg_token(style)
            style = _darken_style(style, inherited)
            eff = _dark_map(own, 'bg') if own else inherited
            attrs = [(k, style if k == 'style' else v) for k, v in attrs]
        self.out.append(self._emit(tag, attrs))
        if tag not in self.VOID:
            self.stack.append(eff)


    def handle_startendtag(self, tag, attrs):
        style = dict(attrs).get('style')
        if style:
            style = _darken_style(style, self.stack[-1] if self.stack else None)
            attrs = [(k, style if k == 'style' else v) for k, v in attrs]
        self.out.append(self._emit(tag, attrs))

    def handle_endtag(self, tag):
        if tag not in self.VOID and self.stack:
            self.stack.pop()
        self.out.append('</%s>' % tag)

    def handle_data(self, data):
        self.out.append(data)

    def handle_entityref(self, name):
        self.out.append('&%s;' % name)

    def handle_charref(self, name):
        self.out.append('&#%s;' % name)

    def handle_comment(self, data):
        self.out.append('<!--%s-->' % data)


def darken_html(h):
    w = _DarkWalker()
    w.feed(h)
    w.close()
    return ''.join(w.out)

HERE = os.path.dirname(os.path.abspath(__file__))
_RAW_CSS = open(os.path.join(HERE, 'base.css'), encoding='utf-8').read()
CHROME_CSS = _RAW_CSS.split('/* ---------- 文章 ---------- */')[0] + """
/* ---------- 官方颜色变量（浅色 / 深色，取自微信公众号网页版实测） ---------- */
:root{
  --wx-bg:#ffffff;
  --wx-fg:rgba(0,0,0,0.9);
  --wx-meta:rgba(0,0,0,0.35);
  --wx-acct:#576b95;
  --wx-rule:#f0f2f5;
  --ui-fg:#14181f;
  --ui-sub:#6b7480;
  --ui-soft:#f3f5f8;
  --ui-border:#e3e8ee;
}
html[data-mode="dark"]{
  --wx-bg:#191919;
  --wx-fg:rgba(255,255,255,0.8);
  --wx-meta:rgba(255,255,255,0.45);
  --wx-acct:#7d90ad;
  --wx-rule:#2c2c2c;
  --ui-fg:#e6e6e6;
  --ui-sub:#9a9a9a;
  --ui-soft:#2a2a2a;
  --ui-border:#333333;
}
/* ---------- 微信文章外框（平台控件：标题/账号/底部） ---------- */
.screen{background:var(--wx-bg);}
.article{padding-bottom:34px;background:var(--wx-bg);}
.head{padding:26px 22px 0;}
.title{margin:0 0 14px;font-size:22px;line-height:1.5;font-weight:700;
  color:var(--wx-fg);font-family:-apple-system,"PingFang SC",sans-serif;letter-spacing:0;}
.meta{display:flex;align-items:center;gap:10px;font-size:12.5px;color:var(--wx-meta);padding-bottom:18px;
  font-family:-apple-system,"PingFang SC",sans-serif;}
.meta .acct{color:var(--wx-acct);font-weight:500;}
.body{padding:0 22px;}
.foot{display:flex;gap:22px;padding:22px 22px 0;margin-top:26px;border-top:1px solid var(--wx-rule);
  font-size:12px;color:var(--wx-meta);font-family:-apple-system,"PingFang SC",sans-serif;}
@media (max-width:960px){
  .stage{flex-direction:column;align-items:center;gap:28px;padding:26px 14px 60px;}
  .panel{position:static;width:100%;max-width:414px;flex:none;}
  .phone{width:100%;max-width:414px;flex:none;border-radius:0;box-shadow:none;}
  .phone-top{display:none;}
}
"""

VIEW_SWITCH = """
<div id="viewSwitch" role="group" aria-label="预览视图">
  <button type="button" data-view="pc" class="on" title="电脑视图">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <rect x="2.5" y="4" width="19" height="12.5" rx="1.6"/><path d="M8.5 20h7M12 16.5V20"/>
    </svg><span>电脑</span>
  </button>
  <button type="button" data-view="phone" title="手机视图">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <rect x="6.5" y="2.5" width="11" height="19" rx="2.2"/><path d="M10.6 5.4h2.8"/>
    </svg><span>手机</span>
  </button>
</div>
"""

MODE_SWITCH = """
<div id="modeSwitch" role="group" aria-label="预览深浅色">
  <button type="button" data-mode="light" class="on" title="浅色模式（官方日间）">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/>
    </svg><span>浅色</span>
  </button>
  <button type="button" data-mode="dark" title="深色模式（官方夜间）">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M20.2 14.2A8.2 8.2 0 1 1 9.8 3.8a6.6 6.6 0 0 0 10.4 10.4z"/>
    </svg><span>深色</span>
  </button>
</div>
"""

PC_CSS = """
/* ---------- PC 预览：模拟公众号网页版阅读页（左侧样式面板 + 右侧 677px 正文列） ---------- */
body.pc{background:var(--wx-bg);}
body.pc .stage{
  display:flex;align-items:flex-start;justify-content:flex-start;
  gap:0;padding:0;min-height:100vh;background:var(--wx-bg);
}
body.pc .panel{
  position:sticky;top:0;flex:0 0 336px;width:336px;height:100vh;overflow:auto;
  padding:26px 22px 40px;border-right:1px solid var(--ui-border);background:transparent;
}
body.pc .panel-title{font-size:18px;}
body.pc .phone{
  flex:1 1 auto;width:auto;max-width:none;border-radius:0;box-shadow:none;overflow:visible;background:var(--wx-bg);
}
body.pc .phone-top{display:none;}
body.pc .screen{background:var(--wx-bg);}
body.pc .article{max-width:677px;margin:0 auto;padding:56px 0 72px;background:var(--wx-bg);}
body.pc .head{padding:0;}
body.pc .body{padding:0;}
body.pc .title{font-size:25px;line-height:1.42;margin:0 0 16px;}
body.pc .meta{font-size:14px;padding-bottom:26px;}
body.pc .foot{padding:22px 0 0;margin-top:32px;}
body.pc .stage{padding-bottom:96px;}
@media (max-width:1100px){
  body.pc .panel{flex:0 0 300px;width:300px;padding:22px 16px 36px;}
  body.pc .article{padding:44px 24px 64px;}
}
@media (max-width:960px){
  body.pc .stage{display:block;}
  body.pc .panel{
    position:static;width:100%;height:auto;overflow:visible;
    border-right:0;border-bottom:1px solid var(--ui-border);
  }
  body.pc .article{padding:30px 20px 56px;}
  body.pc .title{font-size:22px;}
}

"""

COMMON_CSS = """
/* ---------- 右上角工具：电脑 / 手机 + 浅色 / 深色 ---------- */
#topTools{
  position:fixed;top:18px;right:22px;z-index:26;
  display:flex;gap:8px;align-items:center;
}
#viewSwitch,#modeSwitch{
  display:flex;gap:2px;padding:3px;border-radius:11px;
  border:1px solid var(--ui-border);background:var(--ui-bg,rgba(255,255,255,.92));
  box-shadow:0 6px 18px rgba(20,26,36,.1);
  -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);
}
#viewSwitch button,#modeSwitch button{
  display:flex;align-items:center;justify-content:center;gap:6px;
  height:30px;padding:0 11px;border:0;border-radius:8px;background:transparent;
  color:var(--ui-sub);font-family:inherit;font-size:12.5px;font-weight:600;
  cursor:pointer;transition:.14s ease;
}
#viewSwitch button:hover,#modeSwitch button:hover{background:var(--ui-soft);color:var(--ui-fg);}
#viewSwitch button.on,#modeSwitch button.on{background:var(--ui-fg);color:var(--wx-bg);}
#viewSwitch svg,#modeSwitch svg{width:15px;height:15px;flex:0 0 auto;}
@media (max-width:720px){
  #topTools{top:10px;right:10px;}
  #viewSwitch button span,#modeSwitch button span{display:none;}
  #viewSwitch button,#modeSwitch button{padding:0 9px;}
}

/* ---------- 手机视图：真实移动端阅读页（整页官方背景，无手机壳） ---------- */
body.pc.phone-view .stage{
  display:flex;align-items:flex-start;justify-content:center;
  gap:36px;padding:0;min-height:100vh;background:var(--wx-bg);
}
body.pc.phone-view .panel{
  position:sticky;top:0;width:330px;flex:0 0 330px;height:100vh;overflow:auto;
  padding:26px 22px 40px;border-right:1px solid var(--ui-border);background:transparent;
}
body.pc.phone-view .phone{
  flex:0 1 414px;width:414px;max-width:100%;border-radius:0;overflow:visible;box-shadow:none;
  background:var(--wx-bg);
}
body.pc.phone-view .phone-top{display:none;}
body.pc.phone-view .article{max-width:414px;margin:0 auto;padding:0 0 34px;background:var(--wx-bg);}
body.pc.phone-view .head{padding:26px 22px 0;}
body.pc.phone-view .body{padding:0 22px;}
body.pc.phone-view .title{font-size:22px;line-height:1.5;margin:0 0 14px;}
body.pc.phone-view .meta{font-size:12.5px;padding-bottom:18px;}
body.pc.phone-view .foot{padding:22px 22px 0;margin-top:26px;}
@media (max-width:960px){
  body.pc.phone-view .stage{display:block;}
  body.pc.phone-view .panel{
    position:static;width:100%;height:auto;overflow:visible;
    border-right:0;border-bottom:1px solid var(--ui-border);padding:20px 16px;
  }
  body.pc.phone-view .phone{width:100%;max-width:414px;margin:0 auto;}
}

/* ---------- 整页背景：浅色 #fff / 深色 #191919，和官方一致；移除灰色画布与手机壳 ---------- */
html,body{background:var(--wx-bg);}
body{color:var(--wx-fg);}
.stage{background:var(--wx-bg);}
.phone{background:var(--wx-bg);box-shadow:none;border-radius:0;}
.phone-top{display:none;}
.screen{background:var(--wx-bg);}
.article{background:var(--wx-bg);}
body.pc .stage{padding-bottom:96px;}

/* ---------- 深色模式下的预览面板 / 控件（官方深色：#191919 底 + 白 80%/55%） ---------- */
html[data-mode="dark"]{--ui-bg:rgba(30,30,30,.92);}
html[data-mode="dark"] .panel-title{color:var(--ui-fg);}
html[data-mode="dark"] .panel-sub{color:var(--ui-sub);}
html[data-mode="dark"] .panel-note{background:var(--ui-soft);border-left-color:#4a4a4a;}
html[data-mode="dark"] .panel-note p{color:var(--ui-sub);}
html[data-mode="dark"] .panel-note b{color:#c9c9c9;}
html[data-mode="dark"] .theme-label{color:var(--ui-sub);}
html[data-mode="dark"] .tp-trigger{background:#242424;border-color:#3a3a3a;color:var(--ui-fg);}
html[data-mode="dark"] .tp-trigger:hover{border-color:#555;}
html[data-mode="dark"] .tp-txt b,html[data-mode="dark"] .tp-opt.on .tp-txt b{color:var(--ui-fg);}
html[data-mode="dark"] .tp-txt span{color:var(--ui-sub);}
html[data-mode="dark"] .tp-menu{background:#242424;border-color:#3a3a3a;box-shadow:0 18px 44px rgba(0,0,0,.5);}
html[data-mode="dark"] .tp-opt:hover{background:#2f2f2f;}
html[data-mode="dark"] .tp-opt.on{background:#333;}
html[data-mode="dark"] .tp-chev{color:var(--ui-sub);}
html[data-mode="dark"] .theme-pick.open .tp-trigger{border-color:#8a8a8a;box-shadow:0 0 0 3px rgba(255,255,255,.06);}
html[data-mode="dark"] .confirm-bar{background:rgba(25,25,25,.94);border-top-color:#2e2e2e;}
html[data-mode="dark"] .cb-text b{color:var(--ui-fg);}
html[data-mode="dark"] .cb-text span{color:var(--ui-sub);}
html[data-mode="dark"] #confirm{background:#e6e6e6;color:#191919;}
html[data-mode="dark"] #confirm:hover{background:#fff;}
html[data-mode="dark"] .done-mask{background:rgba(0,0,0,.65);}
html[data-mode="dark"] .done-card{background:#242424;}
html[data-mode="dark"] .done-card h2{color:var(--ui-fg);}
html[data-mode="dark"] .done-card p{color:var(--ui-sub);}
html[data-mode="dark"] .done-card .tick{background:#1c3a2c;color:#4fd39a;}
html[data-mode="dark"] #toTop{background:rgba(36,36,36,.94);border-color:#3a3a3a;color:var(--ui-fg);box-shadow:0 10px 24px rgba(0,0,0,.4);}
html[data-mode="dark"] #toTop:hover{background:#e6e6e6;color:#191919;border-color:#e6e6e6;}
"""

CLOSER_RE = re.compile(r'^(最后|结语|写在最后|总结)')
DISCLAIMER_RE = re.compile(r'^(创作声明|声明|说明|免责声明)')
NUM_RE = re.compile(r'^(\d{1,2}|[一二三四五六七八九十]{1,2})\s*[｜|、.．]\s*')


def esc(s):
    return html.escape(s, quote=False)


def _is_label(text, next_block):
    if next_block is None or next_block.get('t') != 'code':
        return False
    return len(text) <= 26 and not re.search(r'[。！？；]$', text)


def render_blocks(blocks):
    out = []
    n = len(blocks)
    for i, b in enumerate(blocks):
        t = b['t']
        nxt = blocks[i + 1] if i + 1 < n else None
        if t == 'p':
            text = b['text']
            if i == 0:
                out.append(f'<p class="lead">{esc(text)}</p>')
            elif DISCLAIMER_RE.match(text):
                out.append(f'<p class="disclaimer">{esc(text)}</p>')
            elif CLOSER_RE.match(text) and len(text) <= 30:
                out.append(f'<h2 class="closer"><span>{esc(text)}</span></h2>')
            elif _is_label(text, nxt):
                out.append(f'<p class="label-line">{esc(text)}</p>')
            else:
                out.append(f'<p>{esc(text)}</p>')
        elif t == 'h':
            text = b['text']
            m = NUM_RE.match(text)
            if m:
                num = m.group(1)
                rest = text[m.end():]
                out.append(
                    f'<h2 class="chapter"><span class="num">{esc(num)}</span>'
                    f'<span class="ct">{esc(rest)}</span></h2>'
                )
            else:
                out.append(f'<h2 class="chapter"><span class="ct">{esc(text)}</span></h2>')
        elif t == 'img':
            src = b.get('src', '')
            out.append(f'<figure class="fig"><img src="{esc(src)}" alt="" loading="lazy"></figure>')
        elif t == 'video':
            cover = b.get('cover', '')
            tag = b.get('label', '视频')
            img = f'<img src="{esc(cover)}" alt="">' if cover else ''
            out.append(
                '<figure class="fig video">' + img +
                '<span class="play"><svg viewBox="0 0 24 24" aria-hidden="true">'
                '<path d="M8 5v14l11-7z"/></svg></span>'
                f'<span class="vtag">{esc(tag)}</span></figure>'
            )
        elif t in ('ul', 'ol'):
            tag = t
            items = ''.join(f'<li>{esc(x)}</li>' for x in b['items'])
            out.append(f'<{tag}>{items}</{tag}>')
        elif t == 'quote':
            cite = b.get('cite')
            c = f'<cite>{esc(cite)}</cite>' if cite else ''
            out.append(f'<blockquote><p>{esc(b["text"])}</p>{c}</blockquote>')
        elif t == 'code':
            lines = list(b['lines'])
            while lines and not lines[-1].strip():
                lines.pop()
            label = b.get('label') or '代码'
            body = '\n'.join(x.rstrip() for x in lines)
            out.append(
                f'<div class="code"><div class="code-head"><span class="dot"></span>{esc(label)}'
                f'<em>{len(lines)} 行</em></div><pre><code>{esc(body)}</code></pre></div>'
            )
        elif t == 'table':
            rows = b['rows']
            if not rows:
                continue
            thead = ''.join(f'<th>{esc(c)}</th>' for c in rows[0])
            tbody = ''.join(
                '<tr>' + ''.join(f'<td>{esc(c)}</td>' for c in r) + '</tr>'
                for r in rows[1:]
            )
            out.append(f'<table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>')
    return '\n'.join(out)


def _swatch(colors):
    return ''.join(f'<i style="background:{c}"></i>' for c in colors)


def theme_picker(initial):
    cur = themes.BY_KEY.get(initial) or themes.THEMES[0]
    opts = []
    for t in themes.THEMES:
        key = t['key']
        on = ' on' if key == initial else ''
        opts.append(
            f'<button type="button" class="tp-opt{on}" role="option" aria-selected="'
            f'{"true" if key == initial else "false"}" data-set="{key}">'
            f'<span class="tp-sw">{_swatch(t["swatch"])}</span>'
            f'<span class="tp-txt"><b>{esc(t["name"])}</b><span>{esc(t["desc"])}</span></span>'
            f'<svg class="tp-check" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">'
            f'<path d="M20 6L9 17l-5-5" fill="none" stroke="currentColor" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-linejoin="round"/></svg></button>'
        )
    return (
        '<div class="theme-pick" id="themePick">'
        '<button type="button" class="tp-trigger" aria-haspopup="listbox" aria-expanded="false">'
        f'<span class="tp-sw">{_swatch(cur["swatch"])}</span>'
        f'<span class="tp-txt"><b class="tp-name">{esc(cur["name"])}</b>'
        f'<span class="tp-desc">{esc(cur["desc"])}</span></span>'
        '<svg class="tp-chev" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">'
        '<path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
        '</button>'
        '<div class="tp-menu" role="listbox">' + '\n'.join(opts) + '</div>'
        '</div>'
    )


def build(content, initial='official', mode='article', account='', date='', pc=False):
    title = content.get('title', '未命名文章')
    bodies = {t['key']: rich.render_body(content['blocks'], t['key'], mode='preview') for t in themes.THEMES}
    dark_bodies = {k: darken_html(v) for k, v in bodies.items()}
    body = bodies.get(initial, bodies['official'])
    templates = '\n'.join(
        f'<template id="tpl-{t["key"]}">{bodies[t["key"]]}</template>'
        f'<template id="tpl-dark-{t["key"]}">{dark_bodies[t["key"]]}</template>'
        for t in themes.THEMES)
    meta = ''
    if account or date:
        meta = (f'<div class="meta"><span class="acct">{esc(account)}</span>'
                f'<span>{esc(date)}</span></div>')

    custom_css = _custom_css()

    hint = ('选好之后点底部按钮设为默认排版，以后每篇文章都按这套走。'
            if mode == 'init' else
            '选好之后点底部按钮，我会按这套样式调整这篇文章的排版。')
    confirm_label = '设为默认排版' if mode == 'init' else '就用这套样式'
    mode_name = '默认排版设置' if mode == 'init' else '文章排版预览'

    return f'''<!doctype html>
<html lang="zh-CN" data-mode="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · 排版预览</title>
<style>
{CHROME_CSS}
{custom_css}
{PC_CSS if pc else ''}
{COMMON_CSS}
</style>
</head>
<body data-theme="{esc(initial)}"{' class="pc"' if pc else ''}>
<div class="stage">
  <aside class="panel">
    <h1 class="panel-title">{mode_name}</h1>
    <p class="panel-sub">{esc(hint)}</p>
    <div class="theme-row">
      <span class="theme-label">排版样式</span>
      {theme_picker(initial)}
    </div>
    <div class="panel-note">
      <p><b>说明：</b>公众号会丢掉 class 和外链样式表，只保留内联 <code>style</code>。
      选定后我会把样式压进每个标签再落到编辑器；手机预览按真实阅读宽度展示。</p>
    </div>
  </aside>

  <div class="phone">
    <div class="phone-top"><span></span><span class="bar"></span><span></span></div>
    <div class="screen">
      <div class="article">
        <div class="head">
          <h1 class="title">{esc(title)}</h1>
          {meta}
        </div>
        <div class="body" id="themeBody">
{body}
        </div>
        <div class="foot"><span>阅读 1.2 万</span><span>在看 86</span><span>赞 214</span></div>
      </div>
    </div>
  </div>
</div>

<div id="topTools">
{VIEW_SWITCH if pc else ''}
{MODE_SWITCH}
</div>

<button id="toTop" type="button" aria-label="返回顶部" title="返回顶部">
  <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
</button>

<div class="confirm-bar">
  <div class="cb-inner">
    <div class="cb-text"><b id="curName">官方默认</b><span>{esc(hint)}</span></div>
    <button id="confirm" type="button">{confirm_label}</button>
  </div>
</div>

<div class="done-mask" id="mask">
  <div class="done-card">
    <div class="tick">✓</div>
    <h2>已提交</h2>
    <p id="doneMsg">回到终端等一下就绪。</p>
  </div>
</div>

{templates}

<script>
const pick = document.getElementById('themePick');
const trigger = pick.querySelector('.tp-trigger');
const opts = [...pick.querySelectorAll('.tp-opt')];
const names = {json.dumps({t['key']: t['name'] for t in themes.THEMES}, ensure_ascii=False)};
const descs = {json.dumps({t['key']: t['desc'] for t in themes.THEMES}, ensure_ascii=False)};
const swatches = {json.dumps({t['key']: t['swatch'] for t in themes.THEMES}, ensure_ascii=False)};
let current = document.body.dataset.theme;
let mode = 'light';

function setOpen(open) {{
  pick.classList.toggle('open', open);
  trigger.setAttribute('aria-expanded', open ? 'true' : 'false');
}}
trigger.addEventListener('click', e => {{
  e.stopPropagation();
  setOpen(!pick.classList.contains('open'));
}});
document.addEventListener('click', e => {{
  if (!pick.contains(e.target)) setOpen(false);
}});
document.addEventListener('keydown', e => {{
  if (e.key === 'Escape') setOpen(false);
}});

function paint(key) {{
  current = key;
  document.body.dataset.theme = key;
  const tpl = document.getElementById((mode === 'dark' ? 'tpl-dark-' : 'tpl-') + key);
  const host = document.getElementById('themeBody');
  if (tpl && host) host.innerHTML = tpl.innerHTML;
  opts.forEach(o => {{
    const on = o.dataset.set === key;
    o.classList.toggle('on', on);
    o.setAttribute('aria-selected', on ? 'true' : 'false');
  }});
  trigger.querySelector('.tp-name').textContent = names[key] || key;
  trigger.querySelector('.tp-desc').textContent = descs[key] || '';
  const sw = trigger.querySelector('.tp-sw');
  sw.innerHTML = (swatches[key] || []).map(c => '<i style="background:' + c + '"></i>').join('');
  document.getElementById('curName').textContent = names[key] || key;
}}
opts.forEach(o => o.addEventListener('click', () => {{
  paint(o.dataset.set);
  setOpen(false);
}}));

document.getElementById('confirm').addEventListener('click', async () => {{
  const btn = document.getElementById('confirm');
  btn.disabled = true;
  btn.textContent = '提交中…';
  try {{
    const r = await fetch('/api/confirm', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{theme: current}})
    }});
    if (!r.ok) throw new Error('bad status');
    document.getElementById('doneMsg').textContent = '样式：' + (names[current] || current);
    document.getElementById('mask').classList.add('show');
  }} catch (e) {{
    btn.disabled = false;
    btn.textContent = '{confirm_label}';
    alert('提交失败，请确认终端里的预览服务还在运行。');
  }}
}});
const modeSwitch = document.getElementById('modeSwitch');
function applyMode(m) {{
  mode = m;
  document.documentElement.dataset.mode = m;
  if (modeSwitch) [...modeSwitch.querySelectorAll('button')].forEach(b => {{
    b.classList.toggle('on', b.dataset.mode === m);
  }});
  paint(current);
}}
if (modeSwitch) {{
  [...modeSwitch.querySelectorAll('button')].forEach(b => b.addEventListener('click', () => {{
    applyMode(b.dataset.mode);
    try {{ localStorage.setItem('wxPreviewMode', b.dataset.mode); }} catch (e) {{}}
  }}));
}}
let savedMode = null;
try {{ savedMode = localStorage.getItem('wxPreviewMode'); }} catch (e) {{}}
if (savedMode === 'dark' || (!savedMode && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches)) {{
  applyMode('dark');
}} else {{
  applyMode('light');
}}

const viewSwitch = document.getElementById('viewSwitch');
if (viewSwitch) {{
  const vbtns = [...viewSwitch.querySelectorAll('button')];
  const applyView = v => {{
    document.body.classList.toggle('phone-view', v === 'phone');
    vbtns.forEach(b => b.classList.toggle('on', b.dataset.view === v));
    try {{ localStorage.setItem('wxPreviewView', v); }} catch (e) {{}}
  }};
  vbtns.forEach(b => b.addEventListener('click', () => {{
    applyView(b.dataset.view);
    window.scrollTo({{top: 0, behavior: 'auto'}});
  }}));
  let saved = null;
  try {{ saved = localStorage.getItem('wxPreviewView'); }} catch (e) {{}}
  if (saved === 'phone') applyView('phone');
}}

const toTop = document.getElementById('toTop');
function onScroll() {{ toTop.classList.toggle('show', window.scrollY > 480); }}
window.addEventListener('scroll', onScroll, {{passive: true}});
toTop.addEventListener('click', () => {{
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({{top: 0, behavior: reduce ? 'auto' : 'smooth'}});
}});
onScroll();
</script>
</body>
</html>
'''


def _custom_css():
    return '''
/* ---------- 官方默认：保持平台原样，不加任何装饰 ---------- */
[data-theme="official"] .lead{
  padding-left:0;border-left:0;font-size:16px;font-weight:400;color:#333;
}
[data-theme="official"] .chapter .num{
  background:none;color:inherit;padding:0;margin-right:0;
  border-radius:0;font-size:inherit;font-weight:inherit;letter-spacing:0;
}
[data-theme="official"] .chapter .num::after{content:"｜";}
[data-theme="official"] .chapter .ct{font-size:18px;font-weight:700;color:#333;}
[data-theme="official"] .label-line{font-weight:600;color:#333;}
[data-theme="official"] .closer span::before,
[data-theme="official"] .closer span::after{display:none;}
[data-theme="official"] .code-head em{color:#999;}

/* ---------- 主题下拉框（自定义，非原生 select） ---------- */
.theme-row{margin:0 0 18px;}
.theme-label{
  display:block;margin:0 0 7px;font-size:11.5px;font-weight:600;
  letter-spacing:.08em;color:#8b94a0;
}
.theme-pick{position:relative;}
.tp-trigger{
  width:100%;display:flex;align-items:center;gap:10px;padding:10px 12px;
  border:1px solid #dde2e9;border-radius:11px;background:#fff;cursor:pointer;
  font-family:inherit;text-align:left;transition:.16s ease;
}
.tp-trigger:hover{border-color:#c3cad4;}
.tp-trigger:focus-visible{outline:2px solid #14181f;outline-offset:2px;}
.tp-chev{margin-left:auto;flex:0 0 auto;color:#8b94a0;transition:transform .18s ease;}
.theme-pick.open .tp-trigger{border-color:#14181f;box-shadow:0 0 0 3px rgba(20,24,31,.06);}
.theme-pick.open .tp-chev{transform:rotate(180deg);}
.tp-sw{display:flex;gap:3px;flex:0 0 auto;}
.tp-sw i{width:10px;height:10px;border-radius:50%;display:block;box-shadow:inset 0 0 0 1px rgba(0,0,0,.06);}
.tp-txt{flex:1;min-width:0;}
.tp-txt b{display:block;font-size:13.5px;color:#14181f;line-height:1.35;font-weight:600;}
.tp-txt span{
  display:block;font-size:11.5px;color:#6b7480;line-height:1.5;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
}
.tp-menu{
  position:absolute;left:0;right:0;top:calc(100% + 6px);z-index:30;
  max-height:min(430px,58vh);overflow:auto;padding:6px;
  border:1px solid #dfe3ea;border-radius:14px;background:#fff;
  box-shadow:0 18px 44px rgba(20,26,36,.18);
  display:none;
}
.theme-pick.open .tp-menu{display:block;}
.tp-opt{
  width:100%;display:flex;align-items:center;gap:10px;padding:8px 9px;
  border:0;border-radius:9px;background:transparent;cursor:pointer;
  text-align:left;font-family:inherit;transition:background .12s ease;
}
.tp-opt:hover{background:#f3f5f8;}
.tp-opt.on{background:#eef1f5;}
.tp-opt.on .tp-txt b{color:#14181f;}
.tp-opt .tp-txt b{font-size:13px;}
.tp-opt .tp-txt span{font-size:11px;}
.tp-check{margin-left:auto;flex:0 0 auto;color:#14181f;opacity:0;}
.tp-opt.on .tp-check{opacity:1;}

/* ---------- 底部确认条 ---------- */
body{padding-bottom:0;}
.stage{padding-bottom:120px;}
.confirm-bar{
  position:fixed;left:0;right:0;bottom:0;z-index:20;
  background:rgba(255,255,255,.94);backdrop-filter:blur(12px);
  border-top:1px solid #e3e8ee;
}
.cb-inner{
  max-width:1180px;margin:0 auto;padding:12px 20px;
  display:flex;align-items:center;gap:18px;
}
.cb-text{flex:1;min-width:0;}
.cb-text b{display:block;font-size:14px;color:#14181f;margin-bottom:2px;}
.cb-text span{display:block;font-size:12px;color:#6b7480;line-height:1.6;}
#confirm{
  flex:0 0 auto;padding:12px 26px;border:0;border-radius:10px;
  background:#14181f;color:#fff;font-size:14.5px;font-weight:600;
  font-family:inherit;cursor:pointer;transition:.16s ease;
}
#confirm:hover{background:#2b323d;}
#confirm:disabled{opacity:.55;cursor:default;}
.done-mask{
  position:fixed;inset:0;z-index:40;display:none;
  align-items:center;justify-content:center;
  background:rgba(18,22,28,.5);
}
.done-mask.show{display:flex;}
.done-card{
  width:280px;padding:28px 24px 26px;border-radius:16px;background:#fff;
  text-align:center;box-shadow:0 18px 48px rgba(15,20,28,.24);
}
.done-card .tick{
  width:52px;height:52px;margin:0 auto 14px;border-radius:50%;
  background:#e7f7ee;color:#17a673;font-size:26px;line-height:52px;font-weight:700;
}
.done-card h2{margin:0 0 8px;font-size:17px;color:#14181f;}
.done-card p{margin:0;font-size:13px;color:#6b7480;line-height:1.7;}
@media (max-width:960px){
  .stage{padding-bottom:132px;}
  .cb-inner{padding:10px 14px;gap:12px;}
  #confirm{padding:11px 18px;font-size:14px;}
}

/* ---------- 返回顶部 ---------- */
#toTop{
  position:fixed;right:22px;bottom:96px;z-index:19;
  width:44px;height:44px;border-radius:50%;
  display:flex;align-items:center;justify-content:center;
  border:1px solid #dde2e9;background:rgba(255,255,255,.94);
  color:#14181f;box-shadow:0 10px 24px rgba(20,26,36,.14);
  -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);
  cursor:pointer;opacity:0;transform:translateY(10px);pointer-events:none;
  transition:opacity .22s ease,transform .22s ease,background .16s ease,color .16s ease,border-color .16s ease;
}
#toTop.show{opacity:1;transform:translateY(0);pointer-events:auto;}
#toTop:hover{background:#14181f;color:#fff;border-color:#14181f;}
#toTop:active{transform:translateY(1px) scale(.96);}
#toTop:focus-visible{outline:2px solid #14181f;outline-offset:3px;}
@media (max-width:960px){
  #toTop{right:14px;bottom:86px;width:40px;height:40px;}
}
'''
