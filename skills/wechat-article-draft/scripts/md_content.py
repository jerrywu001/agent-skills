"""把 Markdown 文章解析成预览用的块模型。

只服务预览：不做公众号侧的任何写入。产出 content.json：
{
  "title": "...",
  "blocks": [ {t:"p"|"h"|"ul"|"ol"|"quote"|"code"|"table"|"img"|"video", ...} ]
}
"""

import json
import os
import re
import shutil
import sys

IMG_RE = re.compile(r'!\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
HEAD_RE = re.compile(r'^(#{1,6})\s+(.*)$')
UL_RE = re.compile(r'^\s*[-*+]\s+(.*)$')
OL_RE = re.compile(r'^\s*\d+[.)]\s+(.*)$')
TABLE_SEP_RE = re.compile(r'^\s*\|?[\s:|-]+\|[\s:|-]*$')


def _clean(s):
    s = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', s)
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'\1', s)
    s = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'\1', s)
    s = re.sub(r'`([^`]+)`', r'\1', s)
    s = s.replace('&nbsp;', ' ')
    return s.strip()


def _cells(line):
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|'):
        line = line[:-1]
    return [_clean(c) for c in line.split('|')]


def parse(md_text, base_dir, out_assets):
    os.makedirs(out_assets, exist_ok=True)
    lines = md_text.replace('\r\n', '\n').split('\n')
    blocks = []
    title = None
    i = 0
    n = len(lines)
    img_n = 0
    para = []

    def flush():
        nonlocal para
        if para:
            text = _clean(' '.join(para)).strip()
            if text:
                blocks.append({'t': 'p', 'text': text})
            para = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # fenced code
        if stripped.startswith('```'):
            flush()
            lang = stripped[3:].strip()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith('```'):
                buf.append(lines[i])
                i += 1
            i += 1
            blocks.append({'t': 'code', 'lang': lang, 'lines': buf})
            continue

        # blank
        if not stripped:
            flush()
            i += 1
            continue

        # heading
        m = HEAD_RE.match(stripped)
        if m:
            flush()
            level = len(m.group(1))
            text = _clean(m.group(2))
            if level == 1 and title is None:
                title = text
            else:
                blocks.append({'t': 'h', 'text': text})
            i += 1
            continue

        # table
        if stripped.startswith('|') and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1].strip()):
            flush()
            rows = [_cells(stripped)]
            i += 2
            while i < n and lines[i].strip().startswith('|'):
                rows.append(_cells(lines[i]))
                i += 1
            blocks.append({'t': 'table', 'rows': rows})
            continue

        # blockquote
        if stripped.startswith('>'):
            flush()
            buf = []
            while i < n and lines[i].strip().startswith('>'):
                buf.append(_clean(lines[i].strip().lstrip('>')))
                i += 1
            blocks.append({'t': 'quote', 'text': ' '.join(x for x in buf if x)})
            continue

        # list
        if UL_RE.match(line) or OL_RE.match(line):
            flush()
            ordered = bool(OL_RE.match(line))
            items = []
            while i < n:
                cur = lines[i]
                mm = (OL_RE if ordered else UL_RE).match(cur)
                if mm:
                    items.append(_clean(mm.group(1)))
                    i += 1
                elif cur.strip() and cur.startswith((' ', '\t')) and items:
                    items[-1] = (items[-1] + ' ' + _clean(cur)).strip()
                    i += 1
                else:
                    break
            blocks.append({'t': 'ol' if ordered else 'ul', 'items': items})
            continue

        # image-only line
        imgs = IMG_RE.findall(stripped)
        if imgs and _clean(IMG_RE.sub('', stripped)) == '':
            flush()
            for src in imgs:
                img_n += 1
                local = _stage_image(src, base_dir, out_assets, img_n)
                if local:
                    blocks.append({'t': 'img', 'src': local})
            i += 1
            continue

        para.append(stripped)
        i += 1

    flush()
    return {'title': title or '未命名文章', 'blocks': blocks}


def _stage_image(src, base_dir, out_assets, idx):
    if src.startswith(('http://', 'https://')):
        return src
    path = src if os.path.isabs(src) else os.path.join(base_dir, src)
    if not os.path.exists(path):
        sys.stderr.write(f'[warn] 图片不存在，跳过：{src}\n')
        return None
    ext = os.path.splitext(path)[1] or '.jpg'
    name = f'img{idx:02d}{ext}'
    dst = os.path.join(out_assets, name)
    shutil.copyfile(path, dst)
    return f'assets/{name}'


def main():
    if len(sys.argv) < 3:
        print('usage: md_content.py <article.md> <out-dir>')
        sys.exit(1)
    md_path, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    md = open(md_path, encoding='utf-8').read()
    data = parse(md, os.path.dirname(os.path.abspath(md_path)),
                 os.path.join(out_dir, 'assets'))
    out = os.path.join(out_dir, 'content.json')
    json.dump(data, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({
        'content': out,
        'title': data['title'],
        'blocks': len(data['blocks']),
        'images': sum(1 for b in data['blocks'] if b['t'] == 'img'),
        'codes': sum(1 for b in data['blocks'] if b['t'] == 'code'),
        'tables': sum(1 for b in data['blocks'] if b['t'] == 'table'),
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
