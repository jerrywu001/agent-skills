"""生成一篇自拟的示例文章，供 `/wechat-article-draft init` 预览排版样式。

刻意不使用任何用户真实文章：主题、标题、正文、配图都是临时编的，配图用
PIL 现场画的占位图，跑完即可删。
"""

import json
import os
import sys


def _placeholder(path, w, h, top, bottom, label):
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line(
            [(0, y), (w, y)],
            fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)),
        )
    d.rectangle([w * 0.12, h * 0.28, w * 0.88, h * 0.72], outline=(255, 255, 255), width=3)
    d.text((w * 0.16, h * 0.44), label, fill=(255, 255, 255))
    img.save(path, quality=88)


def build(out_dir):
    assets = os.path.join(out_dir, 'assets')
    os.makedirs(assets, exist_ok=True)

    _placeholder(os.path.join(assets, 'cover.jpg'), 1200, 511,
                 (36, 48, 66), (92, 118, 152), 'SAMPLE COVER')
    _placeholder(os.path.join(assets, 'fig1.jpg'), 1000, 620,
                 (58, 74, 96), (146, 168, 196), 'FIGURE 01')
    _placeholder(os.path.join(assets, 'fig2.jpg'), 1000, 620,
                 (96, 78, 62), (196, 168, 138), 'FIGURE 02')
    _placeholder(os.path.join(assets, 'fig3.jpg'), 1000, 620,
                 (60, 96, 82), (150, 196, 172), 'FIGURE 03')
    _placeholder(os.path.join(assets, 'video.jpg'), 1000, 620,
                 (44, 44, 52), (110, 110, 128), 'VIDEO')

    blocks = [
        {'t': 'p', 'text': '这是一个用来挑排版的示例页面。文字是临时编的，图片是现场画的，'
                           '和你自己的稿子没有关系——你在这里选中的样式，会成为以后每篇文章的默认排版。'},
        {'t': 'p', 'text': '往下滑到底，点一下按钮就定了。不想换就保持「官方默认」，直接确认。'},

        {'t': 'h', 'text': '一｜先看标题层级'},
        {'t': 'p', 'text': '一篇长文通常有两级标题：章标题负责分段，小节标题负责推进。'
                           '不同样式在这两级的处理差别最大——有的加色块编号，有的加下划线，有的靠字重和留白。'},
        {'t': 'p', 'text': '下面这段是普通正文。正常阅读时，行高比字号更影响观感：'
                           '行距太紧会累，太松会散。所以每套样式都调过行高和段间距，'
                           '而不是简单套一个统一的 1.75。'},
        {'t': 'p', 'text': '这一段测试的是换行后的节奏。中文长段落在手机上的实际宽度大约 340 像素，'
                           '一行 18 到 22 个字最舒服。超过这个宽度，视线回扫容易串行。'},

        {'t': 'img', 'src': 'assets/fig1.jpg'},
        {'t': 'p', 'text': '图片上下留白、圆角、描边，是各套样式差异最明显的地方之一。'
                           '有的样式把图做成圆角卡片，有的保持直角贴边。'},

        {'t': 'h', 'text': '二｜再看列表和引用'},
        {'t': 'ul', 'items': [
            '无序列表：适合并列的要点，一般不超过五项',
            '列表项之间要留出间距，否则会糊成一团',
            '项目符号的颜色，通常跟主题强调色一致',
        ]},
        {'t': 'p', 'text': '有序列表用在有先后顺序的步骤上：'},
        {'t': 'ol', 'items': [
            '先确认这篇稿子的标题和结构',
            '再挑一套读起来舒服的样式',
            '最后统一套到后面所有文章上',
        ]},
        {'t': 'quote', 'text': '排版的目的不是让人注意到排版，而是让人读完。',
         'cite': '示例引用'},

        {'t': 'h', 'text': '三｜代码块和表格'},
        {'t': 'p', 'text': '写工具教程难免贴命令。下面是代码块的示例：'},
        {'t': 'code', 'label': '示例代码', 'lang': 'bash', 'lines': [
            '# 把本地文章同步到公众号草稿',
            'wechat-draft sync article.md \\',
            '  --account "示例账号" \\',
            '  --theme official',
            '',
            'echo "done"',
        ]},
        {'t': 'p', 'text': '表格用来做对照，两列最稳，三列就开始挤了：'},
        {'t': 'table', 'rows': [
            ['样式', '适合的内容'],
            ['画报风', '长文、随笔、有观点的稿子'],
            ['手账风', '生活、随感、轻松的内容'],
            ['极简风', '信息密度高的说明文'],
        ]},

        {'t': 'h', 'text': '四｜图片和视频'},
        {'t': 'img', 'src': 'assets/fig2.jpg'},
        {'t': 'p', 'text': '视频在正文里是一个播放器组件，预览时用封面图代替：'},
        {'t': 'video', 'cover': 'assets/video.jpg', 'label': '示例视频 · 12s'},
        {'t': 'img', 'src': 'assets/fig3.jpg'},

        {'t': 'h', 'text': '最后'},
        {'t': 'p', 'text': '看到这里，你已经把这套样式的标题、正文、列表、引用、代码、表格、'
                           '图片和视频都过了一遍。翻回顶部或者直接点底部的按钮，选一套就行。'},
        {'t': 'p', 'text': '创作声明：本文为排版样式示例，内容与配图均为虚构。'},
    ]

    content = {
        'title': '排版样式示例：这篇只是给你挑样子用的',
        'account': '示例账号',
        'date': '2026-01-01',
        'cover': 'assets/cover.jpg',
        'blocks': blocks,
    }
    json.dump(content, open(os.path.join(out_dir, 'content.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return content


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else '.'
    os.makedirs(out_dir, exist_ok=True)
    c = build(out_dir)
    print(json.dumps({'content': os.path.join(out_dir, 'content.json'),
                      'title': c['title'], 'blocks': len(c['blocks'])},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
