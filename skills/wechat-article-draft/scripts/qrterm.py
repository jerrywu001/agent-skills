"""在终端里打印二维码（纯标准库 + 同目录 qrcodegen.py）。

用 ANSI 黑字白底 + Unicode 半块字符渲染，保证在深色/浅色终端里都能被手机扫出来。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qrcodegen import QrCode  # noqa: E402

RESET = "\x1b[0m"
ON = "\x1b[30;47m"


def render(text, quiet=2):
    """返回可直接 print 的二维码字符串（不含首尾空行）。"""
    qr = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    n = qr.get_size()

    def dark(x, y):
        if x < -quiet or y < -quiet:
            return False
        if x >= n + quiet or y >= n + quiet:
            return False
        if x < 0 or y < 0 or x >= n or y >= n:
            return False
        return qr.get_module(x, y)

    lines = []
    y = -quiet
    while y < n + quiet:
        row = []
        x = -quiet
        while x < n + quiet:
            top = dark(x, y)
            bottom = dark(x, y + 1)
            if top and bottom:
                row.append("█")
            elif top:
                row.append("▀")
            elif bottom:
                row.append("▄")
            else:
                row.append(" ")
            x += 1
        lines.append(ON + "".join(row) + RESET)
        y += 2
    return "\n".join(lines)


def render_plain(text, quiet=1, ecc=None):
    """纯文本二维码（Unicode 半块，不含 ANSI），便于贴进回复代码块。

    半块字符（▀▄█）在常见的 1:2 终端字符格里正好还原正方形模块，
    默认 ECC LOW + quiet=1，尽量压小又保证可扫。
    """
    qr = QrCode.encode_text(text, ecc or QrCode.Ecc.LOW)
    n = qr.get_size()

    def dark(x, y):
        if x < 0 or y < 0 or x >= n or y >= n:
            return False
        return qr.get_module(x, y)

    lines = []
    y = -quiet
    while y < n + quiet:
        row = []
        x = -quiet
        while x < n + quiet:
            top = dark(x, y)
            bottom = dark(x, y + 1) if y + 1 < n + quiet else False
            if top and bottom:
                row.append("█")
            elif top:
                row.append("▀")
            elif bottom:
                row.append("▄")
            else:
                row.append(" ")
            x += 1
        lines.append("".join(row).rstrip())
        y += 2
    return "\n".join(lines)


QUAD = {
    (False, False, False, False): ' ',
    (True, False, False, False): '▘',
    (False, True, False, False): '▝',
    (False, False, True, False): '▖',
    (False, False, False, True): '▗',
    (True, True, False, False): '▀',
    (False, False, True, True): '▄',
    (True, False, True, False): '▌',
    (False, True, False, True): '▐',
    (True, False, False, True): '▚',
    (False, True, True, False): '▞',
    (True, True, True, False): '▛',
    (True, True, False, True): '▜',
    (True, False, True, True): '▙',
    (False, True, True, True): '▟',
    (True, True, True, True): '█',
}


def render_quad(text, quiet=1, ecc=None):
    """更紧凑：2x2 模块压进一个四分之一方块字符。

    仅适用于字符格接近 1:1 的终端；常见 1:2 终端里会被拉成长方形、扫不出来，
    因此不是默认方案，需要时用 --quad 显式选择。
    """
    qr = QrCode.encode_text(text, ecc or QrCode.Ecc.LOW)
    n = qr.get_size()

    def dark(x, y):
        if 0 <= x < n and 0 <= y < n:
            return qr.get_module(x, y)
        return False

    lines = []
    y = -quiet
    while y < n + quiet:
        row = []
        x = -quiet
        while x < n + quiet:
            row.append(QUAD[(dark(x, y), dark(x + 1, y),
                             dark(x, y + 1), dark(x + 1, y + 1))])
            x += 2
        lines.append("".join(row).rstrip())
        y += 2
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    plain = False
    quad = False
    ecc = None
    quiet = 1
    rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--plain':
            plain = True
        elif a == '--quad':
            quad = True
        elif a == '--half':
            quad = False
        elif a == '--ecc' and i + 1 < len(args):
            ecc = {'low': QrCode.Ecc.LOW, 'medium': QrCode.Ecc.MEDIUM,
                   'quartile': QrCode.Ecc.QUARTILE}[args[i + 1].lower()]
            i += 1
        elif a == '--quiet' and i + 1 < len(args):
            quiet = int(args[i + 1])
            i += 1
        else:
            rest.append(a)
        i += 1
    if not rest:
        print("usage: qrterm.py [--plain] [--quad] [--ecc low|medium] [--quiet N] <text>")
        sys.exit(1)
    text = rest[0]
    if not plain:
        print(render(text))
    elif quad:
        print(render_quad(text, quiet=quiet, ecc=ecc))
    else:
        print(render_plain(text, quiet=quiet, ecc=ecc))


if __name__ == "__main__":
    main()
