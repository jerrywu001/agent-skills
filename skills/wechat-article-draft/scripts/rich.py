"""统一的文章内联渲染器：预览页与真实落地共用同一份 HTML 输出。

所有视觉细节（胶带、硬投影、旋转、渐变、彩色圆点、相框等）都写成
元素自身的 inline style / 真实装饰节点，不再依赖 class、伪元素或外链 CSS。
预览页直接展示这里生成的 HTML；apply.py 把同一份 HTML 粘贴进公众号编辑器。
"""

import html
import re

import themes

CLOSER_RE = re.compile(r'^(最后|结语|写在最后|总结)')
DISCLAIMER_RE = re.compile(r'^(创作声明|声明|说明|免责声明)')
NUM_RE = re.compile(r'^(\d{1,2}|[一二三四五六七八九十]{1,2})\s*[｜|、.．]\s*')

MONO = "'SF Mono',Menlo,monospace"
SONGTI = "'Songti SC',Georgia,serif"
SANS = "-apple-system,'PingFang SC',sans-serif"


def esc(s):
    return html.escape(s, quote=False)


def _mix(*parts):
    out = []
    for p in parts:
        if not p:
            continue
        p = p.strip().strip(';')
        if p:
            out.append(p)
    return ';'.join(out) + ';'


def _safe(style):
    return (style or '').replace('"', "'")


def _dedupe(style):
    """同一元素只保留每个属性的最后一个值（CSS 语义），避免重复声明被平台丢弃。"""
    decls = [d.strip() for d in (style or '').split(';') if ':' in d]
    last = {}
    order = []
    for d in decls:
        prop = d.split(':', 1)[0].strip().lower()
        if prop not in last:
            order.append(prop)
        last[prop] = d
    return ';'.join(last[p] for p in order)


def _radius_px(style):
    """平台会丢掉 border-radius:50%，按同元素宽度换成等值 px 圆角。"""
    if 'border-radius:50%' not in (style or ''):
        return style
    m = re.search(r'(?:^|;)width:\s*(\d+(?:\.\d+)?)px', style)
    if not m:
        return style
    half = float(m.group(1)) / 2
    half = int(half) if half == int(half) else half
    return style.replace('border-radius:50%', f'border-radius:{half}px')


def _attr(style):
    return _safe(_radius_px(_dedupe(style))).rstrip(';')


def _code_line(line):
    """代码行：前导空格与连续空格转 &nbsp;，避免平台丢 white-space 后缩进塌掉。"""
    m = re.match(r'^[ \t]*', line)
    lead = len(m.group(0).replace('\t', '    '))
    rest = line[m.end():]
    rest = re.sub(r' {2,}', lambda mm: '&nbsp;' * len(mm.group(0)), esc(rest))
    rest = re.sub(r'\t', '&nbsp;' * 4, rest)
    return '&nbsp;' * lead + rest


def _is_label(text, nxt):
    return bool(nxt and nxt.get('t') == 'code' and len(text) <= 26
                and not re.search(r'[。！？；]$', text))


def _spec(key, S, v):
    """每套主题相对基础样式的增量（全部为可内联 CSS / 真实节点）。"""
    T = {}
    if key == 'official':
        T.update(
            lead='border-left:none;padding-left:0;font-size:16px;font-weight:400;color:#333',
            label='background:none;padding:0;font-weight:600;color:#333;letter-spacing:0',
            num='background:none;color:inherit;padding:0;margin-right:0;border-radius:0;'
                'font-size:inherit;font-weight:inherit;letter-spacing:0',
            num_suffix='｜',
            ct='font-size:18px;font-weight:700;color:#333',
            closer='color:#333;font-size:19px;font-weight:700;letter-spacing:.1em',
            closer_before='', closer_after='',
        )
        return T

    if key == 'minimal':
        T.update(
            lead='border-left:none;padding-left:0;font-size:17px;color:#111;font-weight:400;'
                 'padding-bottom:22px;border-bottom:1px solid #ededed',
            label='background:none;padding:0;margin-bottom:8px;font-size:12px;'
                  'letter-spacing:.14em;color:#a0a0a0',
            chapter='margin:52px 0 22px;font-size:18px;font-weight:600;padding-top:22px;'
                    'border-top:1px solid #ededed;border-bottom:none;padding-bottom:0',
            num='background:none;padding:0;color:#b8b8b8;font-size:12px;letter-spacing:.1em;font-weight:500',
            closer='color:#111;letter-spacing:.3em;font-size:15px;font-weight:500',
            bullet='width:10px;height:1px;border-radius:0;background:#999;opacity:.8;margin-top:13px',
            olnum='background:none;color:#b0b0b0;width:auto;height:auto;line-height:inherit;'
                  'font-weight:500;font-size:12px;text-align:left;margin:2px 10px 0 0',
            quote='padding:4px 0 4px 18px;border-left:1px solid #d8d8d8',
            quote_p='font-size:15px;line-height:1.9',
            cite='letter-spacing:.1em',
            code_wrap='border:1px solid #ededed',
            code_head='border-bottom:1px solid #ededed;font-size:11px;letter-spacing:.1em',
            dot='width:5px;height:5px',
            code_code='font-size:11px;line-height:1.85',
            th='font-size:12px;letter-spacing:.06em;border-bottom:1px solid #d8d8d8',
        )
    elif key == 'magazine':
        T.update(
            top=['<section style="text-align:center;margin:0 0 14px;">'
                 '<span style="display:inline-block;font-size:10px;font-weight:600;letter-spacing:.44em;'
                 'padding-left:.44em;color:#9c3d2e;">FEATURE</span></section>',
                 '<section style="height:0;border-bottom:1px solid #1d1a16;margin:0 0 18px;"></section>'],
            lead='border-left:none;padding:0 2px 22px;border-bottom:1px solid #e2d6c4;'
                 'font-family:"Songti SC","STSong",Georgia,serif;font-size:17px;line-height:1.95;'
                 'color:#1d1a16;text-align:justify',
            dropcap='float:left;font-family:"Songti SC","STSong",Georgia,serif;font-size:3.3em;'
                    'line-height:.86;padding:3px 8px 0 0;color:#9c3d2e;font-weight:700;',
            label='background:none;padding:0 0 3px;border-radius:0;border-bottom:1px solid #9c3d2e;'
                  'color:#9c3d2e;font-size:11.5px;letter-spacing:.14em;font-weight:600',
            chapter='justify-content:center;text-align:center;padding-top:18px;'
                    'border-top:1px solid #1d1a16;letter-spacing:.03em',
            num='background:none;color:#9c3d2e;padding:0;font-size:11px;letter-spacing:.2em;'
                f'font-family:{SANS};transform:translateY(-3px)',
            ct='flex:0 1 auto',
            closer='font-size:16px;font-weight:400;letter-spacing:.32em;color:#1d1a16',
            bullet='width:7px;height:7px;border-radius:0;transform:rotate(45deg);margin:9px 10px 0 2px;opacity:1',
            olnum='background:none;color:#9c3d2e;font-family:"Songti SC",Georgia,serif;font-size:15px;'
                  'font-weight:700;width:auto;height:auto;line-height:1.8;text-align:left;margin:2px 8px 0 0',
            quote='margin:30px 0;padding:18px 6px;border-left:none;border-top:1px solid #d9ccb8;'
                  'border-bottom:1px solid #d9ccb8;background:none;text-align:center',
            quote_p='font-family:"Songti SC","STSong",Georgia,serif;font-size:17px;line-height:1.9;'
                    'color:#2b241c;letter-spacing:.02em',
            quote_open='<span style="display:block;font-family:Georgia,serif;font-size:34px;line-height:.55;'
                       'color:#9c3d2e;margin-bottom:10px;">“</span>',
            cite='font-size:10px;letter-spacing:.2em;color:#9c3d2e',
            th='font-size:11px;letter-spacing:.12em',
            code_head='font-size:10.5px;letter-spacing:.16em',
            disclaimer='margin-bottom:0',
        )
    elif key == 'notebook':
        T.update(
            lead='border-left:none;padding:14px 16px;border:1px dashed #e0d3b5;border-radius:8px;'
                 'background:#fbf6e8;color:#4a4234',
            label='border:1px solid #f0dcc2;border-radius:20px',
            chapter='padding-bottom:8px;border-bottom:1px dashed #ddd2b8',
            num='border-radius:50%;width:24px;height:24px;padding:0;display:inline-flex;'
                'align-items:center;justify-content:center;font-size:11px;line-height:24px;'
                'text-align:center;transform:translateY(-1px)',
            closer='color:#c8763a;letter-spacing:.2em;font-size:17px',
            fig='box-shadow:2px 3px 0 #ece3ce',
            code_wrap='border:1px solid #e7dfc9;box-shadow:2px 3px 0 #ece3ce',
            th='border-bottom:1px dashed #ddd2b8',
            td='border-bottom:1px dashed #eee5d0',
            disclaimer='border-top:1px dashed #e7dfc9',
        )
    elif key == 'business':
        T.update(
            top=['<section style="width:24px;height:3px;background:#b8894a;margin:0 0 12px;"></section>',
                 '<section style="height:0;border-bottom:2px solid #123a67;margin:0 0 18px;"></section>'],
            lead='border-left:3px solid #b8894a;border-radius:0 4px 4px 0;padding:14px 16px;'
                 'background:#f3f6fa;color:#22344a;font-weight:500',
            label='background:#123a67;color:#fff;border-radius:2px;font-size:11px;letter-spacing:.06em',
            chapter='padding-bottom:10px;border-bottom:2px solid #b8894a',
            num='border-radius:2px;padding:3px 8px',
            closer='color:#123a67;font-size:15px;letter-spacing:.22em',
            table='border-collapse:separate;border-spacing:0;border:1px solid #d5dfea;border-radius:6px;overflow:hidden',
            th='border-bottom:none;letter-spacing:.06em',
            td='border-bottom:1px solid #e7edf4',
            td_even='background:#f7f9fc',
            td_last='border-bottom:none',
            quote='border-left-width:3px',
            code_head='font-size:11px;letter-spacing:.05em',
            disclaimer='border-top:1px solid #dde5ee',
        )
    elif key == 'morandi':
        T.update(
            lead='border-left:none;padding:16px 18px;border-radius:12px;background:#f0eee9;'
                 'color:#454845;font-family:"Songti SC",Georgia,serif',
            label='background:#e8ede7;color:#6d7d6e;border-radius:20px;padding:4px 12px',
            chapter='padding-left:14px;border-left:3px solid #8a9a8b',
            num='background:#e8ede7;color:#6d7d6e',
            closer='color:#8a9a8b;letter-spacing:.18em;font-size:17px',
            quote='padding:16px 18px 14px',
            cite='color:#a3a49f',
            disclaimer='border-top:1px solid #e9e7e2',
        )
    elif key == 'aurora':
        T.update(
            top=['<section style="width:56px;height:3px;border-radius:2px;'
                 'background:#8b5cf6;margin:0 0 16px;"></section>'],
            lead='border-left:none;padding:15px 17px;border-radius:16px;background:#f7f4ff;'
                 'box-shadow:0 14px 34px -22px rgba(91,75,255,.45),inset 0 0 0 1px #ece6ff;'
                 'color:#2e2a55',
            label='background:#f0eaff;color:#5646e0;border-radius:20px;'
                  'padding:4px 12px;letter-spacing:.04em',
            num='width:28px;height:28px;line-height:28px;padding:0;text-align:center;font-size:11.5px;'
                'border-radius:50%;transform:none;background:#7c62f5;'
                'color:#fff;box-shadow:0 6px 14px -4px rgba(109,93,252,.55)',
            ct='color:#2a2540',
            closer='color:#5646e0;font-size:15px;letter-spacing:.2em',
            closer_before='<span style="color:#b9a8ff;font-size:11px;margin:0 10px;vertical-align:2px;">✦</span>',
            closer_after='<span style="color:#b9a8ff;font-size:11px;margin:0 10px;vertical-align:2px;">✦</span>',
            fig='box-shadow:0 20px 42px -26px rgba(76,60,200,.4)',
            quote='background:#f7f4ff;border-left:3px solid #a79bff;border-radius:14px;'
                  'box-shadow:inset 0 0 0 1px #ece6ff',
            th='letter-spacing:.04em',
            td='border-bottom:1px solid #ebe7fb',
            code_wrap='box-shadow:0 20px 40px -24px rgba(46,42,92,.6)',
            code_head='letter-spacing:.03em',
            disclaimer='border-top:1px solid #e6e1f5',
        )
    elif key == 'newsprint':
        T.update(
            top=['<section style="height:0;border-bottom:3px double #1c1a17;margin:0 0 18px;"></section>'],
            lead='border-left:none;padding:0 0 18px;border-bottom:1px solid #d6cfbe;font-size:16.5px;'
                 'color:#26231e;font-weight:400',
            dropcap='float:left;font-size:2.6em;line-height:.92;padding:2px 6px 0 0;font-weight:700;color:#8c2f22;',
            label='background:none;padding:0;border-radius:0;color:#8c2f22;font-size:11px;'
                  'letter-spacing:.16em;font-family:"Songti SC",Georgia,serif;font-weight:700',
            chapter='margin:46px 0 18px;padding-top:12px;border-top:3px double #1c1a17;'
                    'font-size:20px;line-height:1.4;border-bottom:none',
            num='background:none;color:#8c2f22;padding:0;font-size:12px;letter-spacing:.14em;'
                'font-family:"Songti SC",Georgia,serif',
            closer='font-size:17px;letter-spacing:.28em;color:#1c1a17;padding-top:14px;border-top:1px solid #1c1a17',
            bullet='width:9px;height:1px;border-radius:0;background:#1c1a17;opacity:.8;margin-top:13px;margin-right:10px',
            olnum='background:none;color:#8c2f22;width:auto;height:auto;line-height:inherit;'
                  'font-family:"Songti SC",Georgia,serif;text-align:left;margin:2px 8px 0 0',
            quote='padding:12px 0 12px 18px;border-left:3px double #8c2f22',
            quote_p='font-size:15.5px',
            cite=f'letter-spacing:.16em;font-size:10px;font-family:{SANS}',
            code_wrap='border:1px solid #d6cfbe;border-top:3px double #1c1a17',
            th='border-bottom:2px solid #1c1a17;font-size:11.5px;letter-spacing:.1em;'
               f'font-family:{SANS}',
            disclaimer='border-top:1px solid #d6cfbe',
        )
    elif key == 'fresh':
        T.update(
            top=['<section style="width:34px;height:3px;border-radius:2px;'
                 'background:#0f9f6e;margin:0 0 16px;"></section>'],
            lead='border-left:none;padding:15px 16px 15px 18px;border-radius:14px;'
                 'background:#eef9f4;color:#17392d;'
                 'box-shadow:inset 0 0 0 1px #d2f0e3',
            label='background:#e3f5ec;color:#0c7f58;border-radius:20px;padding:3px 12px;letter-spacing:.04em',
            chapter='padding:9px 14px;border-radius:12px;align-items:center;'
                    'border-left:4px solid #0f9f6e;background:#eef9f4',
            num=f'background:#0f9f6e;color:#fff;border-radius:7px;transform:none;padding:2px 8px;'
                f'font-family:{MONO};font-size:11.5px;letter-spacing:.02em;'
                'box-shadow:0 5px 10px -4px rgba(15,159,110,.5)',
            closer='color:#0c7f58;font-size:16px;letter-spacing:.18em',
            quote='border-left:3px solid #0f9f6e;padding:16px 18px 14px',
            quote_p='color:#27443a',
            th='letter-spacing:.04em',
            td='border-bottom:1px solid #e6f2ec',
            code_wrap='box-shadow:0 18px 32px -22px rgba(15,35,28,.6)',
            fig='box-shadow:0 12px 26px -20px rgba(15,60,45,.25)',
            disclaimer='border-top:1px solid #e0f0e8',
        )
    elif key == 'watercolor':
        T.update(
            top=['<section style="height:0;border-bottom:2px dashed #e2d5bd;margin:0 0 18px;"></section>'],
            lead='border-left:none;padding:15px 17px;border-radius:18px 24px 16px 26px / 22px 16px 24px 18px;'
                 'background:#fdf6e9;'
                 'box-shadow:0 12px 24px -20px rgba(120,95,60,.35);color:#3b3029',
            label='background:#ffe9a8;color:#6b4b1f;border-radius:3px;padding:3px 12px;'
                  'transform:rotate(-1.6deg);box-shadow:0 2px 0 rgba(120,95,60,.12);letter-spacing:.04em',
            chapter='align-items:center',
            num='background:#ffe27a;color:#3a332a;border-radius:6px;transform:rotate(-3deg);'
                'box-shadow:2px 2px 0 rgba(120,95,60,.14);padding:2px 7px',
            ct='flex:0 1 auto;padding:1px 4px;background:#ffecb0',
            closer='color:#c0432f;letter-spacing:.18em;font-size:16px',
            closer_before='<span style="color:#e0a15a;font-size:11px;margin:0 10px;vertical-align:2px;">✦</span>',
            closer_after='<span style="color:#e0a15a;font-size:11px;margin:0 10px;vertical-align:2px;">✦</span>',
            fig='box-shadow:0 10px 20px -14px rgba(110,85,45,.35)',
            quote='border-left:3px dashed #e0533d;border-radius:14px;background:#fff5ec',
            olnum='background:#fff3df;color:#c0432f;box-shadow:inset 0 0 0 1.5px #e0533d;border-radius:50%',
            th='border-bottom:2px dashed #e2d5bd;background:#fbf0e6;font-weight:700',
            code_wrap='border:1px dashed #d9cdb9',
            code_head='border-bottom:1px dashed #d9cdb9',
            disclaimer='border-top:1px dashed #e2d5bd',
        )
    elif key == 'bauhaus':
        T.update(
            top=['<section style="width:42px;height:8px;background:#e63a2e;box-shadow:6px 6px 0 #ffd84d;'
                 'margin:0 0 14px;"></section>',
                 '<section style="height:0;border-bottom:4px solid #141414;margin:0 0 20px;"></section>'],
            lead='border-left:none;padding:14px 16px;border-radius:0;background:#ffd84d;'
                 'border:2px solid #141414;box-shadow:6px 6px 0 #141414;color:#141414;font-weight:600',
            label='background:#1d4ed8;color:#fff;border:2px solid #141414;border-radius:0;'
                  'padding:2px 9px;box-shadow:3px 3px 0 #141414;font-size:11.5px;letter-spacing:.06em',
            chapter='align-items:center;border-top:3px solid #141414;padding-top:14px;border-bottom:none',
            num='background:#e63a2e;color:#fff;border:2px solid #141414;border-radius:0;padding:3px 9px;'
                'font-size:12px;transform:none;box-shadow:4px 4px 0 #141414;letter-spacing:.02em',
            ct='color:#141414',
            closer='color:#141414;letter-spacing:.08em;font-weight:800',
            closer_span='display:inline-block;background:#ffd84d;padding:5px 14px;'
                        'border:2px solid #141414;box-shadow:5px 5px 0 #141414',
            fig='border:2px solid #141414;border-radius:0;box-shadow:6px 6px 0 #ffd84d',
            play='background:#ffd84d;border:2px solid #141414;box-shadow:3px 3px 0 #141414',
            play_fill='#141414',
            vtag='background:#141414;color:#ffd84d;border-radius:0',
            quote='background:#fff9e6;border:2px solid #141414;border-left:8px solid #e63a2e;'
                  'border-radius:0;box-shadow:5px 5px 0 #1d4ed8',
            quote_p='color:#141414;font-weight:600',
            olnum='background:#1d4ed8;border-radius:0;box-shadow:2px 2px 0 #141414',
            table='border:2px solid #141414;border-collapse:collapse',
            th='border-bottom:2px solid #141414;letter-spacing:.06em',
            td='border-bottom:1.5px solid #141414;color:#222',
            td_even='background:#fff0bf',
            code_wrap='border:2px solid #141414;border-radius:0;box-shadow:6px 6px 0 #e63a2e',
            code_head='border-bottom:2px solid #141414;font-weight:800;letter-spacing:.04em',
            disclaimer='border-top:2px solid #141414;color:#555',
        )
    elif key == 'botanical':
        T.update(
            top=['<section style="display:flex;height:3px;margin:0 0 18px;">'
                 '<span style="flex:0 0 26%;background:#4f6b3a;">&nbsp;</span>'
                 '<span style="flex:0 0 14%;background:#c0764f;">&nbsp;</span>'
                 '<span style="flex:1 1 auto;background:#d9d8c0;">&nbsp;</span></section>'],
            lead='padding:15px 16px;border-left:3px solid #4f6b3a;border-radius:0 10px 10px 0;'
                 'background:#eef0dc;color:#2f3d25',
            label='background:#e2e8cf;color:#3d552c;border-radius:2px;letter-spacing:.06em;'
                  'border:1px solid #c9d2ac',
            chapter='align-items:center',
            num='width:26px;height:26px;line-height:24px;padding:0;text-align:center;font-size:11px;'
                'background:none;color:#4f6b3a;border:1px solid #4f6b3a;border-radius:50%;'
                'font-family:Georgia,serif;letter-spacing:0;transform:translateY(-1px)',
            ct='flex:0 1 auto',
            chapter_after='<span style="display:inline-block;flex:0 0 auto;width:8px;height:8px;'
                          'background:#c0764f;border-radius:50% 0 50% 50%;transform:rotate(-45deg);'
                          'margin-left:2px;"></span>',
            closer='color:#3d552c;font-size:17px;letter-spacing:.18em',
            closer_before='<span style="display:inline-block;width:7px;height:7px;background:#c0764f;'
                          'border-radius:50% 0 50% 50%;transform:rotate(45deg);margin:0 12px;'
                          'vertical-align:middle;"></span>',
            closer_after='<span style="display:inline-block;width:7px;height:7px;background:#c0764f;'
                         'border-radius:50% 0 50% 50%;transform:rotate(45deg);margin:0 12px;'
                         'vertical-align:middle;"></span>',
            fig='padding:8px;background:#fffdf6;box-shadow:0 12px 24px -18px rgba(50,60,30,.4)',
            quote='border-left:3px solid #c0764f;background:#eff1de;border-radius:6px',
            quote_p='font-family:"Songti SC","STSong",Georgia,serif;font-size:15.5px',
            th='border-bottom:1.5px solid #c3cba8;letter-spacing:.08em',
            td='border-bottom:1px solid #dcdfc6',
            code_wrap='box-shadow:0 16px 30px -22px rgba(30,40,20,.5)',
            disclaimer='border-top:1px solid #d9d8c0',
        )
    elif key == 'memphis':
        T.update(
            top=['<section style="display:flex;width:72px;height:8px;margin:0 0 16px;">'
                 '<span style="flex:1 1 25%;background:#ff4d8d;">&nbsp;</span>'
                 '<span style="flex:1 1 25%;background:#ffc93c;">&nbsp;</span>'
                 '<span style="flex:1 1 25%;background:#2ec4b6;">&nbsp;</span>'
                 '<span style="flex:1 1 25%;background:#7c6cf0;">&nbsp;</span></section>'],
            lead='border-left:none;padding:15px 16px;border-radius:16px;background:#fffbe8;'
                 'border:2px solid #1f2140;box-shadow:5px 5px 0 #ffc93c;color:#1f2140;font-weight:500',
            label='background:#2ec4b6;color:#fff;border-radius:20px;padding:3px 12px;'
                  'letter-spacing:.05em;box-shadow:2px 2px 0 #1f2140',
            chapter='align-items:center',
            num='width:28px;height:28px;line-height:28px;padding:0;text-align:center;font-size:11.5px;'
                'border-radius:50%;transform:none;background:#ff4d8d;box-shadow:3px 3px 0 #1f2140;letter-spacing:0',
            closer='color:#ff4d8d;font-weight:800;letter-spacing:.12em;font-size:16px',
            closer_before='<span style="color:#2ec4b6;font-size:12px;margin:0 10px;vertical-align:2px;">✦</span>',
            closer_after='<span style="color:#2ec4b6;font-size:12px;margin:0 10px;vertical-align:2px;">✦</span>',
            fig='box-shadow:6px 6px 0 rgba(46,196,182,.9)',
            play='background:#ffc93c;box-shadow:3px 3px 0 #1f2140',
            play_fill='#1f2140',
            vtag='background:#1f2140;color:#fff',
            quote='border-left:3px solid #7c6cf0;border-radius:14px;background:#f5f2ff',
            bullet='opacity:1',
            bullet_colors=['#ff4d8d', '#ffc93c', '#2ec4b6', '#7c6cf0'],
            olnum='background:#7c6cf0;box-shadow:2px 2px 0 #1f2140',
            table='border-collapse:separate;border-spacing:0;border:2px solid #1f2140;border-radius:12px;overflow:hidden',
            th='border-bottom:none;letter-spacing:.05em',
            td='border-bottom:1px solid #e8e4d8',
            td_even='background:#fff6d9',
            td_last='border-bottom:none',
            code_wrap='border:2px solid #1f2140;box-shadow:6px 6px 0 #ff4d8d',
            code_head='border-bottom:1.5px solid rgba(255,255,255,.14)',
            disclaimer='border-top:2px dashed #d8d3c4',
        )
    elif key == 'film':
        T.update(
            top=['<section style="display:flex;width:58px;height:6px;margin:0 0 16px;">'
                 '<span style="flex:0 0 22px;background:#c4562a;">&nbsp;</span>'
                 '<span style="flex:0 0 16px;background:#e2a13e;">&nbsp;</span>'
                 '<span style="flex:0 0 8px;background:#4d6b53;">&nbsp;</span>'
                 '<span style="flex:1 1 auto;background:#c4562a;">&nbsp;</span></section>',
                 '<section style="height:0;border-bottom:3px double #c4562a;margin:0 0 18px;"></section>'],
            lead='border-left:none;padding:14px 16px;border-radius:8px;background:#f1e3cc;'
                 'color:#4a3322;box-shadow:inset 0 0 0 1px #e3cfae',
            label='background:#2f4a3e;color:#f6e7c8;border-radius:2px;letter-spacing:.12em;'
                  'padding:2px 10px;font-size:11px',
            chapter='align-items:center',
            num='background:#e2a13e;color:#2f2218;border-radius:2px;transform:translateY(-1px);'
                'font-family:Georgia,serif;letter-spacing:.02em;padding:2px 7px',
            closer='color:#c4562a;letter-spacing:.24em;font-size:15px',
            closer_before='<span style="color:#e2a13e;font-size:8px;margin:0 12px;vertical-align:2px;">◆</span>',
            closer_after='<span style="color:#e2a13e;font-size:8px;margin:0 12px;vertical-align:2px;">◆</span>',
            fig='padding:6px;background:#fff8ec;box-shadow:0 10px 22px -16px rgba(70,45,20,.5)',
            play='background:#fff8ec;box-shadow:0 4px 14px rgba(46,35,24,.35)',
            play_fill='#c4562a',
            quote='border-left:3px solid #c4562a;background:#f1e3cc;border-radius:2px',
            th='letter-spacing:.08em',
            td='border-bottom:1px solid #ead9bd',
            code_wrap='box-shadow:0 16px 30px -22px rgba(46,35,24,.6)',
            disclaimer='border-top:1px solid #e2d0b4',
        )
    elif key == 'sakura':
        T.update(
            top=['<section style="width:38px;height:2px;margin:0 0 16px;border-radius:2px;'
                 'background:#d96b8a;"></section>'],
            lead='border-left:3px solid #e9a0b5;padding:14px 16px;border-radius:16px;background:#fdf1f6;'
                 'box-shadow:0 14px 30px -22px rgba(180,90,120,.45),inset 0 0 0 1px #f8e3e9;color:#4a3039',
            label='background:#fbe3ea;color:#b84a6c;border-radius:20px;padding:3px 12px;letter-spacing:.05em',
            chapter='align-items:center',
            num='width:27px;height:27px;line-height:27px;padding:0;text-align:center;font-size:11px;'
                'border-radius:50%;transform:none;background:#d96b8a;'
                'box-shadow:0 6px 12px -5px rgba(201,88,124,.55);letter-spacing:0',
            closer='color:#b84a6c;font-size:16px;letter-spacing:.24em',
            closer_before='<span style="color:#e9a0b5;font-size:13px;margin:0 10px;vertical-align:1px;">✿</span>',
            closer_after='<span style="color:#e9a0b5;font-size:13px;margin:0 10px;vertical-align:1px;">✿</span>',
            fig='box-shadow:0 18px 36px -24px rgba(170,90,115,.45)',
            play='background:rgba(255,255,255,.9);box-shadow:0 6px 18px rgba(150,70,95,.3)',
            play_fill='#b84a6c',
            quote='border-left:3px solid #e9a0b5;background:#fdeef2;border-radius:16px',
            th='letter-spacing:.04em',
            td='border-bottom:1px solid #f5dfe6',
            code_wrap='box-shadow:0 18px 34px -24px rgba(58,43,51,.55)',
            disclaimer='border-top:1px solid #f2dde4',
        )
    elif key == 'blueprint':
        T.update(
            top=['<section style="width:56px;height:0;border-top:2px solid #1273c4;'
                 'border-bottom:1px solid #1273c4;padding-top:3px;margin:0 0 14px;"></section>'],
            lead='border:none;border-left:3px solid #0b6bcb;border-radius:0;padding:14px 16px;'
                 'background:#f6fbff;color:#12385c;box-shadow:inset 0 0 0 1px rgba(18,115,196,.28)',
            label=f'font-family:{MONO};font-size:10.5px;background:#1273c4;color:#fff;border-radius:0;'
                  'padding:2px 8px;letter-spacing:.08em',
            chapter='align-items:center;padding-bottom:10px;border-bottom:1px dashed #8fb8dc',
            num=f'background:transparent;color:#0b6bcb;border:1px solid #0b6bcb;border-radius:0;'
                f'font-family:{MONO};font-size:11.5px;letter-spacing:.05em;padding:1px 6px;'
                'transform:translateY(-1px)',
            closer=f'color:#0b6bcb;font-size:15px;letter-spacing:.18em;font-family:{MONO}',
            closer_before='<span style="display:inline-block;vertical-align:middle;width:28px;height:1px;'
                          'background:#6ea8d8;margin:0 12px;"></span>',
            closer_after='<span style="display:inline-block;vertical-align:middle;width:28px;height:1px;'
                         'background:#6ea8d8;margin:0 12px;"></span>',
            fig='padding:6px;background:#f7fbff;box-shadow:6px 6px 0 rgba(18,115,196,.14)',
            quote='border:1px dashed #1273c4;border-left:3px solid #0b6bcb;border-radius:0;'
                  'background:#f6fbff',
            th=f'font-family:{MONO};font-size:11px;letter-spacing:.06em;border-bottom:1px solid #7fb0da',
            td='border-bottom:1px dashed #b9d4ea',
            code_wrap='border:1px solid #1273c4;border-radius:0;box-shadow:6px 6px 0 rgba(18,115,196,.18)',
            code_head=f'font-family:{MONO};font-size:11px;letter-spacing:.05em',
            disclaimer='border-top:1px dashed #8fb8dc',
        )
    elif key == 'collage':
        T.update(
            top=['<section style="margin:0 0 14px;">'
                 f'<span style="display:inline-block;font-family:{MONO};font-size:10px;font-weight:700;'
                 'letter-spacing:.22em;background:#1c1b1a;color:#fff;padding:4px 10px;border-radius:2px;'
                 'transform:rotate(-2deg);">ZINE / 手作</span></section>'],
            lead='border-left:none;padding:20px 16px 14px;border-radius:2px;background:#fdf3e4;'
                 'border:1px solid #e2ddd0;box-shadow:5px 5px 0 #c9b8f0;transform:rotate(-.5deg);'
                 'color:#2a2724;margin-top:0',
            lead_prefix='<section style="text-align:center;margin:28px 0 -10px;position:relative;z-index:2;">'
                        '<span style="display:inline-block;width:74px;height:20px;background:#ffe07a;'
                        'transform:rotate(-3deg);box-shadow:0 1px 2px rgba(0,0,0,.08);"></span></section>',
            label=f'font-family:{MONO};font-size:10.5px;background:#b9a7f5;color:#1c1b1a;border-radius:2px;'
                  'padding:2px 8px;transform:rotate(-1.5deg);letter-spacing:.06em;box-shadow:2px 2px 0 #1c1b1a',
            chapter='align-items:center',
            num=f'background:#1c1b1a;color:#fff;border-radius:2px;padding:2px 7px;'
                f'transform:rotate(-3deg) translateY(-1px);font-family:{MONO};letter-spacing:.02em;'
                'box-shadow:3px 3px 0 #ff5a3c',
            closer='color:#1c1b1a;font-weight:800;letter-spacing:.12em;font-size:17px',
            closer_span='display:inline-block;background:#ff5a3c;color:#fff;padding:4px 12px;'
                        'border-radius:2px;transform:rotate(-1.5deg)',
            fig='padding:5px;background:#fdf3e4;border-radius:2px;'
                'box-shadow:0 0 0 1px #e2ddd0,0 12px 22px -16px rgba(40,30,20,.4)',
            fig_rot=True,
            play='background:#ffe07a;border:1.5px solid #1c1b1a;box-shadow:2px 2px 0 #1c1b1a',
            play_fill='#1c1b1a',
            vtag='background:#1c1b1a;color:#fff;border-radius:2px',
            quote='border-left:4px solid #ff5a3c;border-radius:2px;background:#fff3df;padding:16px 18px 14px;'
                  'transform:rotate(-.4deg);box-shadow:4px 4px 0 rgba(185,167,245,.7)',
            bullet='opacity:1',
            bullet_colors=['#ff5a3c', '#7c6cf0'],
            olnum='background:#1c1b1a;color:#ffe07a;border-radius:2px;box-shadow:2px 2px 0 #ff5a3c',
            th=f'font-family:{MONO};font-size:11px;letter-spacing:.06em;border-bottom:none',
            td='border-bottom:1px dashed #d8d2c2',
            code_wrap='border:2px solid #1c1b1a;box-shadow:5px 5px 0 #b9a7f5',
            code_head=f'font-family:{MONO};font-size:11px;letter-spacing:.06em',
            disclaimer='border-top:1px dashed #cfc8b8',
        )
    elif key == 'macaron':
        T.update(
            top=['<section style="display:flex;align-items:center;height:12px;margin:0 0 14px;">'
                 '<span style="width:12px;height:12px;border-radius:50%;background:#f06f9c;margin-right:10px;">&nbsp;</span>'
                 '<span style="width:12px;height:12px;border-radius:50%;background:#3d8fe0;margin-right:10px;">&nbsp;</span>'
                 '<span style="width:12px;height:12px;border-radius:50%;background:#2fa97a;">&nbsp;</span></section>'],
            lead='border-left:none;padding:15px 17px;border-radius:18px;'
                 'background:#fff2f6;'
                 'color:#4a3b47;font-weight:500;'
                 'box-shadow:inset 0 0 0 1px #fff,0 12px 26px -20px rgba(180,120,150,.45)',
            label='background:#fdeaf2;color:#c94f7f;border:1px solid #f9cfdd;border-radius:20px;'
                  'padding:3px 12px;box-shadow:0 3px 8px -5px rgba(200,120,150,.5)',
            chapter='align-items:center;padding:9px 13px;border-radius:14px;font-weight:700',
            chapter_cycle=['#ffe4ec', '#fff1c4', '#d9f5e7', '#dbefff', '#ebe0ff', '#ffe6d2'],
            num='width:26px;height:26px;line-height:26px;padding:0;text-align:center;font-size:11px;'
                'border-radius:50%;color:#fff;transform:none;letter-spacing:0',
            num_cycle=['#f06f9c', '#e8a91b', '#2fa97a', '#3d8fe0', '#8a6be0', '#f08a45'],
            closer='color:#c94f7f;font-size:16px;letter-spacing:.16em',
            closer_before='<span style="color:#f6b0c8;font-size:8px;vertical-align:2px;margin:0 10px;">●</span>',
            closer_after='<span style="color:#f6b0c8;font-size:8px;vertical-align:2px;margin:0 10px;">●</span>',
            fig='box-shadow:0 18px 34px -24px rgba(180,120,150,.5);border:3px solid #fff',
            play='background:#fdeaf2;box-shadow:0 6px 16px rgba(0,0,0,.18)',
            play_fill='#e66a9a',
            quote='background:#fdf0f6;border:1.5px solid #f7dbe6;border-left:5px solid #ffb3c7;'
                  'border-radius:16px;box-shadow:0 10px 24px -18px rgba(200,120,150,.45)',
            bullet='opacity:1',
            bullet_colors=['#f06f9c', '#e8a91b', '#2fa97a', '#3d8fe0', '#8a6be0'],
            olnum='background:#f06f9c',
            th='border-bottom:none;letter-spacing:.04em',
            td='border-bottom:1px solid #f8e6ec',
            td_even='background:#fffafc',
            code_wrap='box-shadow:0 18px 34px -24px rgba(120,80,110,.5)',
            disclaimer='border-top:1px solid #f3e3ea',
        )
    elif key == 'guochao':
        T.update(
            top=['<section style="display:flex;height:1px;margin:2px 0 18px;">'
                 '<span style="flex:0 0 46px;background:#c9a14a;">&nbsp;</span>'
                 '<span style="flex:1 1 auto;background:#e8cfae;">&nbsp;</span></section>'],
            lead='border-left:3px solid #1f7a76;border-radius:0 8px 8px 0;padding:14px 16px;'
                 'background:#f6ecdc;color:#3a221d;font-weight:500;box-shadow:inset 0 0 0 1px #ead6b8',
            label='background:#cc3a2e;color:#fff7e8;border-radius:2px;letter-spacing:.14em;'
                  'padding:2px 10px;font-size:11px;font-weight:600',
            chapter='align-items:center',
            num='background:#cc3a2e;color:#fff7e8;border-radius:2px;font-family:"Songti SC",Georgia,serif;'
                'font-weight:700;letter-spacing:.02em;padding:2px 7px;transform:translateY(-1px);'
                'box-shadow:2px 2px 0 #c9a14a',
            ct='flex:0 1 auto',
            chapter_after='<span style="display:inline-block;flex:0 0 auto;width:36px;height:1px;'
                          'background:#c9a14a;margin-left:8px;">&nbsp;</span>',
            closer='color:#cc3a2e;font-size:17px;letter-spacing:.24em;font-weight:700',
            closer_before='<span style="color:#c9a14a;font-size:8px;margin:0 12px;vertical-align:2px;">◆</span>',
            closer_after='<span style="color:#c9a14a;font-size:8px;margin:0 12px;vertical-align:2px;">◆</span>',
            fig='padding:5px;background:#fffaf0;box-shadow:4px 4px 0 #eddcc0',
            play='background:#cc3a2e;border:2px solid #fff7e8;box-shadow:0 4px 12px rgba(80,20,10,.3)',
            play_fill='#fff7e8',
            vtag='background:#cc3a2e;color:#fff7e8',
            quote='background:#f9edd9;border:1px solid #e8cfae;border-left:3px solid #cc3a2e;border-radius:2px',
            bullet='opacity:1;border-radius:0;transform:rotate(45deg);margin-top:9px;margin-right:12px',
            olnum='background:#cc3a2e;color:#fff7e8;border-radius:2px;box-shadow:2px 2px 0 #c9a14a',
            th='letter-spacing:.1em;border-bottom:none',
            td='border-bottom:1px solid #e9d7bf',
            code_wrap='border:1px solid #c9a14a;box-shadow:4px 4px 0 #eddcc0',
            code_head='letter-spacing:.12em;border-bottom:1px solid rgba(224,180,90,.3)',
            disclaimer='border-top:1px solid #e8cfae',
        )
    elif key == 'acid':
        T.update(
            top=['<section style="margin:0 0 12px;">'
                 f'<span style="display:inline-block;padding:3px 8px;background:#111;color:#c6f432;'
                 f'font-family:{MONO};font-size:10px;font-weight:700;letter-spacing:.2em;'
                 'transform:skewX(-8deg);">ACID / 01</span></section>',
                 '<section style="height:0;border-bottom:3px solid #111;margin:0 0 18px;"></section>'],
            lead='border-left:none;border:1.5px solid #111;border-radius:0;padding:14px 16px;'
                 'background:#c6f432;color:#111;font-weight:600;box-shadow:6px 6px 0 #111',
            label=f'background:#111;color:#c6f432;border-radius:0;font-family:{MONO};'
                  'font-size:10.5px;letter-spacing:.1em;padding:2px 8px',
            chapter='align-items:center',
            num=f'background:#c6f432;color:#111;border:1.5px solid #111;border-radius:0;padding:2px 7px;'
                f'font-family:{MONO};font-size:11.5px;transform:none;box-shadow:3px 3px 0 #111;letter-spacing:.02em',
            ct='flex:0 1 auto',
            chapter_after='<span style="display:inline-block;flex:1 1 20px;border-bottom:2px dotted #b6c98a;'
                          'margin-left:8px;"></span>',
            closer='color:#111;font-weight:800;letter-spacing:.08em',
            closer_span='display:inline-block;background:#c6f432;padding:4px 10px;'
                        'border:1.5px solid #111;box-shadow:4px 4px 0 #111',
            fig='border:2px solid #111;border-radius:0;box-shadow:6px 6px 0 #c6f432',
            play='background:#c6f432;border:2px solid #111;box-shadow:3px 3px 0 #111',
            play_fill='#111',
            vtag='background:#111;color:#c6f432',
            quote='background:#f2ffc4;border:1.5px solid #111;border-left:8px solid #c6f432;'
                  'border-radius:0;box-shadow:5px 5px 0 #111',
            quote_p='color:#111;font-weight:600',
            olnum='background:#111;color:#c6f432;border-radius:0',
            table='border:2px solid #111;border-collapse:collapse',
            th='border-bottom:2px solid #111;letter-spacing:.06em',
            td='border-bottom:1px solid #bfd08b;color:#222',
            td_even='background:#f3ffc9',
            code_wrap='border:2px solid #111;border-radius:0;box-shadow:6px 6px 0 #c6f432',
            code_head=f'border-bottom:2px solid #111;font-family:{MONO};font-weight:800;letter-spacing:.08em',
            disclaimer='border-top:2px solid #111',
        )
    elif key == 'clay':
        T.update(
            lead='border-left:none;padding:16px 18px;border-radius:20px;background:#f2eefb;'
                 'box-shadow:8px 8px 18px rgba(150,135,190,.28),-8px -8px 16px rgba(255,255,255,.95),'
                 'inset 0 0 0 1px rgba(255,255,255,.7);color:#3c3654;font-weight:500',
            label='background:#e9e2ff;color:#5f47e0;border-radius:20px;padding:4px 12px;'
                  'letter-spacing:.04em;font-weight:700;'
                  'box-shadow:3px 3px 8px rgba(150,135,190,.25),-2px -2px 6px rgba(255,255,255,.9),'
                  'inset 0 0 0 1px rgba(255,255,255,.6)',
            chapter='align-items:center',
            num='width:30px;height:30px;line-height:30px;padding:0;text-align:center;font-size:11.5px;'
                'border-radius:50%;transform:none;background:#7c62f5;'
                'color:#fff;letter-spacing:0;'
                'box-shadow:4px 4px 10px rgba(110,90,200,.4),-2px -2px 6px rgba(255,255,255,.6)',
            closer='color:#5f47e0;font-size:16px;letter-spacing:.18em;font-weight:800',
            closer_before='<span style="color:#ffa3c2;font-size:7px;vertical-align:2px;margin:0 10px;">●</span>',
            closer_after='<span style="color:#ffa3c2;font-size:7px;vertical-align:2px;margin:0 10px;">●</span>',
            fig='padding:8px;background:#f2eefb;'
                'box-shadow:10px 10px 22px rgba(150,135,190,.3),-8px -8px 18px rgba(255,255,255,.95)',
            img='border-radius:16px',
            play='background:#f4f0ff;box-shadow:5px 5px 12px rgba(120,100,170,.4),-3px -3px 8px rgba(255,255,255,.9)',
            play_fill='#6b52f0',
            vtag='background:rgba(124,92,255,.85)',
            quote='border-left:none;border-radius:20px;background:#f2eefb;padding:18px 20px 16px;'
                  'box-shadow:8px 8px 18px rgba(150,135,190,.26),-8px -8px 16px rgba(255,255,255,.95)',
            table='border-collapse:separate;border-spacing:0;border-radius:14px;overflow:hidden;'
                  'box-shadow:6px 6px 14px rgba(150,135,190,.22),-4px -4px 12px rgba(255,255,255,.8)',
            th='letter-spacing:.04em;border-bottom:none;',
            td='border-bottom:none;',
            code_wrap='border-radius:20px;'
                      'box-shadow:10px 10px 22px rgba(90,75,140,.35),-6px -6px 16px rgba(255,255,255,.8)',
            disclaimer='border-top:1px solid #e4ddf3',
        )
    else:
        raise KeyError(key)
    return T


def render_body(blocks, key, mode='preview'):
    """返回整段正文的内联 HTML（外层一个 section，含全部视觉细节）。"""
    theme = themes.BY_KEY[key]
    v = theme['vars']
    S = themes.inline_styles(key)
    T = _spec(key, S, v)
    mono = MONO
    sans = SANS

    parts = []
    top = T.get('top') or []
    parts.extend(top)
    if T.get('lead_prefix'):
        parts.append(T['lead_prefix'])

    fig_n = 0
    chapter_n = 0
    n = len(blocks)
    for i, b in enumerate(blocks):
        t = b['t']
        nxt = blocks[i + 1] if i + 1 < n else None
        if t == 'p':
            text = b['text']
            if i == 0:
                lead_style = _mix(S['lead'], T.get('lead', ''))
                if T.get('dropcap') and text:
                    parts.append(
                        f'<p style="{_attr(lead_style)}"><span style="{_attr(T["dropcap"])}">'
                        f'{esc(text[0])}</span>{esc(text[1:])}</p>')
                else:
                    parts.append(f'<p style="{_attr(lead_style)}">{esc(text)}</p>')
            elif DISCLAIMER_RE.match(text):
                parts.append(f'<p style="{_attr(_mix(S["disclaimer"], T.get("disclaimer", "")))}">{esc(text)}</p>')
            elif CLOSER_RE.match(text) and len(text) <= 30:
                st = _mix(
                    f'margin:46px 0 20px;font-size:19px;font-weight:700;text-align:center;'
                    f'letter-spacing:.12em;color:{v["accent"]};font-family:{v["title_font"]};',
                    T.get('closer', ''))
                span_st = T.get('closer_span', '')
                before = T.get('closer_before', '')
                after = T.get('closer_after', '')
                span = f'<span style="{_attr(span_st)}">{esc(text)}</span>' if span_st else f'<span>{esc(text)}</span>'
                parts.append(f'<section style="{_attr(st)}">{before}{span}{after}</section>')
            elif _is_label(text, nxt):
                lbl = _mix(S['label'], T.get('label', ''))
                parts.append(f'<p style="margin:0 0 10px;"><span style="{_attr(lbl)}">{esc(text)}</span></p>')
            else:
                parts.append(f'<p style="{_attr(_mix(S["p"], T.get("p", "")))}">{esc(text)}</p>')

        elif t == 'h':
            chapter_n += 1
            text = b['text']
            m = NUM_RE.match(text)
            num_st = _mix(S['num'], 'flex:0 0 auto;', T.get('num', ''))
            if 'num_suffix' in T:
                pass
            if T.get('num_cycle'):
                cyc = T['num_cycle']
                num_st = _mix(num_st, f'background:{cyc[(chapter_n - 1) % len(cyc)]}')
            ch_st = _mix(
                S['chapter'], 'display:flex;align-items:center;', T.get('chapter', ''))
            if T.get('chapter_cycle'):
                cyc = T['chapter_cycle']
                ch_st = _mix(ch_st, f'background:{cyc[(chapter_n - 1) % len(cyc)]}')
            ct_st = _mix('flex:1 1 auto;min-width:0;', T.get('ct', ''))
            inner = ''
            if m:
                num, rest = m.group(1), text[m.end():]
                inner += f'<span style="{_attr(num_st)}">{esc(num)}</span>'
                if T.get('num_suffix'):
                    inner += f'<span style="flex:0 0 auto;margin-right:4px;">{esc(T["num_suffix"])}</span>'
            else:
                rest = text
            inner += f'<span style="{_attr(ct_st)}">{esc(rest)}</span>'
            inner += T.get('chapter_after', '')
            parts.append(f'<section style="{_attr(ch_st)}">{inner}</section>')

        elif t == 'img':
            fig_n += 1
            fig_border = v.get('fig_border', 'none')
            fig_border_css = '' if fig_border in ('', 'none', '0') else f'border:{fig_border};'
            fig_override = T.get('fig', '')
            if fig_border in ('', 'none', '0'):
                # 主题明确不要描边时，覆盖 legacy theme 的 fig 阴影/描边。
                fig_override = _mix(fig_override, 'border:none;box-shadow:none;')
            fig_st = _mix(
                f'margin:24px 0 26px;border-radius:{v["fig_radius"]};overflow:hidden;'
                f'{fig_border_css}background:{v["bg_soft"]};',
                fig_override)
            if T.get('fig_rot'):
                deg = '-.6deg' if fig_n % 2 else '.6deg'
                fig_st = _mix(fig_st, f'transform:rotate({deg})')
            if mode == 'preview':
                src = b.get('src', '')
                # 平台会把 img 的圆角重置为 0，所以直接在 img 上写圆角；
                # 默认跟随卡片圆角取 16px，主题可覆盖。
                img_st = _mix(
                f'display:block;width:100%;height:auto;border-radius:{v["fig_radius"]};',
                T.get('img', ''))
                parts.append(
                    f'<section style="{_attr(fig_st)}"><img src="{esc(src)}" alt="" '
                    f'style="{_attr(img_st)}" loading="lazy"></section>')
            else:
                ph = (f'margin:0;padding:16px 0;text-align:center;font-size:13px;'
                      f'letter-spacing:.06em;color:{v["text_mute"]};')
                parts.append(f'<section style="{_attr(fig_st)}"><p style="{_attr(ph)}">［图片 {fig_n:02d}］</p></section>'.replace('］','］'))

        elif t == 'video':
            fig_st = _mix(
                f'margin:24px 0 26px;border-radius:{v["fig_radius"]};overflow:hidden;'
                f'border:{v["fig_border"]};background:{v["bg_soft"]};',
                T.get('fig', ''))
            label = b.get('label', '视频')
            if mode == 'preview':
                cover = b.get('cover', '')
                fill = T.get('play_fill', '#1b2027')
                play_st = _mix(
                    'position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);'
                    'width:58px;height:58px;border-radius:50%;background:rgba(255,255,255,.92);'
                    'display:flex;align-items:center;justify-content:center;'
                    'box-shadow:0 6px 20px rgba(0,0,0,.22);', T.get('play', ''))
                vtag_st = _mix(
                    'position:absolute;left:12px;bottom:12px;padding:3px 9px;border-radius:20px;'
                    'background:rgba(20,24,31,.62);color:#fff;font-size:11px;letter-spacing:.04em;',
                    T.get('vtag', ''))
                img = f'<img src="{esc(cover)}" alt="" style="display:block;width:100%;height:auto;filter:brightness(.94);{_attr(T.get("img", ""))}">' if cover else ''
                parts.append(
                    f'<section style="{_attr(_mix(fig_st, "position:relative;"))}">{img}'
                    f'<span style="{_attr(play_st)}"><svg viewBox="0 0 24 24" width="24" height="24" '
                    f'aria-hidden="true"><path d="M8 5v14l11-7z" fill="{fill}"/></svg></span>'
                    f'<span style="{_attr(vtag_st)}">{esc(label)}</span></section>')
            else:
                ph = f'margin:0;padding:26px 0;text-align:center;color:{v["text_mute"]};'
                parts.append(f'<section style="{_attr(fig_st)}"><p style="{_attr(ph)}">［视频占位：{esc(label)}］</p></section>')

        elif t in ('ul', 'ol'):
            row_base = (
                f'display:flex;align-items:flex-start;margin:0 0 9px;font-size:15.5px;'
                f'line-height:{v["lh"]};color:{v["text_soft"]};font-family:{v["body_font"]};')
            rows = []
            if t == 'ul':
                bstyle = _mix(
                    f'display:inline-block;flex:0 0 auto;width:{v["bullet_size"]};height:{v["bullet_size"]};'
                    f'border-radius:{v["bullet_radius"]};background:{v["bullet_color"]};opacity:.5;'
                    f'margin:10px 10px 0 0;font-size:0;line-height:0;', T.get('bullet', ''))
                colors = T.get('bullet_colors')
                for idx, item in enumerate(b['items']):
                    s = bstyle
                    if colors:
                        s = _mix(s, f'background:{colors[idx % len(colors)]}')
                    rows.append(f'<section style="{_attr(row_base)}"><span style="{_attr(s)}">&nbsp;</span>'
                                f'<span style="flex:1 1 auto;min-width:0;">{esc(item)}</span></section>')
            else:
                nstyle = _mix(
                    'display:inline-block;flex:0 0 auto;width:18px;height:18px;border-radius:50%;'
                    'font-size:11px;font-weight:700;line-height:18px;text-align:center;'
                    f'background:{v["accent"]};color:{v["accent_on"]};font-family:{sans};'
                    'margin:4px 8px 0 0;', T.get('olnum', ''))
                for idx, item in enumerate(b['items']):
                    rows.append(f'<section style="{_attr(row_base)}"><span style="{_attr(nstyle)}">'
                                f'{idx + 1}</span><span style="flex:1 1 auto;min-width:0;">{esc(item)}</span></section>')
            parts.append(f'<section style="margin:0 0 22px;">{"".join(rows)}</section>')

        elif t == 'quote':
            q_st = _mix(S['quote'], T.get('quote', ''))
            qp_st = _mix(S['quote_p'], T.get('quote_p', ''))
            inner = T.get('quote_open', '') + esc(b['text'])
            cite = b.get('cite')
            c = ''
            if cite:
                cite_st = _mix(
                    f'display:block;margin:8px 0 0;font-style:normal;font-size:11.5px;letter-spacing:.06em;'
                    f'color:{v["text_mute"]};font-family:{sans};text-align:right;', T.get('cite', ''))
                c = f'<p style="{_attr(cite_st)}">—— {esc(cite)}</p>'
            parts.append(f'<section style="{_attr(q_st)}"><p style="{_attr(qp_st)}">{inner}</p>{c}</section>')

        elif t == 'code':
            lines = list(b['lines'])
            while lines and not lines[-1].strip():
                lines.pop()
            label = b.get('label') or '代码'
            body_html = '<br>'.join(_code_line(x.rstrip()) for x in lines)
            wrap_st = _mix(S['code_wrap'], T.get('code_wrap', ''))
            head_st = _mix(S['code_head'], 'display:flex;align-items:center;', T.get('code_head', ''))
            dot_st = _mix(
                f'display:inline-block;width:7px;height:7px;border-radius:50%;'
                f'background:{v["code_dot"]};flex:0 0 auto;margin-right:8px;', T.get('dot', ''))
            em_st = _mix('margin-left:auto;font-style:normal;font-size:11px;font-weight:400;'
                         'opacity:.65;color:inherit;letter-spacing:.04em;')
            pre_st = _mix(S['code_text'], T.get('code_text', ''))
            code_st = _mix('font-family:inherit;font-size:inherit;line-height:inherit;color:inherit;'
                           'white-space:pre-wrap;word-break:break-word;background:transparent;',
                           T.get('code_code', ''))
            parts.append(
                f'<section style="{_attr(wrap_st)}">'
                f'<section style="{_attr(head_st)}"><span style="{_attr(dot_st)}"></span>'
                f'<span>{esc(label)}</span><em style="{_attr(em_st)}">{len(lines)} 行</em></section>'
                f'<pre style="{_attr(pre_st)}"><code style="{_attr(code_st)}">{body_html}</code></pre>'
                f'</section>')

        elif t == 'table':
            rows = b['rows']
            if not rows:
                continue
            # 平台深色模式用 !important 给 table/th/td 注入边框，内联写
            # border:none 也打不过。改用 section+flex 模拟表格，完全绕开
            # table 标签，避免被平台样式表改写。
            ncols = max(len(r) for r in rows)
            colw = f'{100/ncols:.4f}%'
            tbl_st = _mix(
                'margin:22px 0 26px;overflow:hidden;'
                'font-size:13.5px;line-height:1.65;'
                'font-family:-apple-system,"PingFang SC",sans-serif;',
                T.get('table', ''))
            th_st = _mix(S['th'], T.get('th', ''))
            td_base = _mix(S['td'], T.get('td', ''))
            # 表头
            head_cells = ''.join(
                f'<section style="{_attr(_mix(th_st, f"flex:0 0 {colw};"))}">{esc(c)}</section>'
                for c in rows[0])
            # 每行底部边框：只加 border-bottom，不加外边框和竖线。
            # 表格用 section+flex 模拟（非 table 标签），平台深色模式对
            # table/th/td 的 !important 边框注入不会命中这些 flex section。
            sep_color = v.get('rule', '#e6dff5')
            row_sep = 'border-bottom:1px solid ' + sep_color + ';'
            head_row = '<section style="display:flex;' + row_sep + '">' + head_cells + '</section>' if head_cells else ''
            table_html = '<section style="' + _attr(tbl_st) + '">' + head_row
            body_rows = []
            total = len(rows) - 1
            for ri, r in enumerate(rows[1:]):
                extra = ''
                if T.get('td_even') and (ri + 1) % 2 == 0:
                    extra = T['td_even']
                if T.get('td_last') and ri == total - 1:
                    extra = _mix(extra, T['td_last'])
                cells = ''.join(
                    f'<section style="{_attr(_mix(td_base, extra, f"flex:0 0 {colw};"))}">{esc(c)}</section>'
                    for c in r)
                sep = '' if ri == total - 1 else row_sep
                body_rows.append('<section style="display:flex;' + sep + '">' + cells + '</section>')
            parts.append(table_html + ''.join(body_rows) + '</section>')
        else:
            parts.append(f'<p style="{_attr(S["p"])}">{esc(b.get("text", ""))}</p>')

    root_st = (
        "box-sizing:border-box;max-width:100%;"
        f"font-family:{v['body_font']};color:{v['text']};font-size:16px;line-height:{v['lh']};"
        f"padding:2px 0 8px;word-break:break-word;")
    body = '\n'.join(parts)
    # 平台会丢弃「没有内容」的装饰节点：空 span 补一个不可见的 &nbsp;
    body = re.sub(r'(<span style="[^"]*")\s*></span>', r'\1>&nbsp;</span>', body)
    # 平台在深色模式会给元素注入阴影/边框；负向白色 box-shadow 会变成亮边
    # 造成两侧被裁、表格出现网格线。这里统一去掉 box-shadow，并显式
    # border-box + max-width:100% 防止 padding 撑破容器。
    def _clean(m):
        decls = [d for d in m.group(1).split(';')
                 if not d.strip().lower().startswith('box-shadow:')]
        return 'style="' + 'box-sizing:border-box;max-width:100%;' + ';'.join(decls) + '"'
    body = re.sub(r'style="([^"]*)"', _clean, body)
    return f'<section style="{_attr(root_st)}">\n' + body + '\n</section>'
