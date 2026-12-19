"""从二维码图片（PNG 路径，或含 data:image/...;base64,... 的文本文件）解出内容。

用于 Chrome DevTools 的 BarcodeDetector 不可用时，解码公众号「预览」弹框里
`img.preview_qrcode_img` 的 data URL。依赖本机 OpenCV（cv2）。
用法：python3 decode_qr.py <png-or-dataurl-file>
"""
import base64
import sys


def main():
    if len(sys.argv) < 2:
        print('usage: decode_qr.py <png-or-dataurl-file>', file=sys.stderr)
        sys.exit(1)
    try:
        import cv2
        import numpy as np
    except Exception as e:  # pragma: no cover
        print('decode_qr needs opencv-python + numpy: %s' % e, file=sys.stderr)
        sys.exit(3)
    raw = open(sys.argv[1], 'rb').read()
    text = raw.decode('utf-8', 'ignore').strip()
    if text.startswith('data:'):
        payload = text.split(',', 1)[1]
        img = cv2.imdecode(np.frombuffer(base64.b64decode(payload), np.uint8), cv2.IMREAD_COLOR)
    else:
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        print('cannot read image', file=sys.stderr)
        sys.exit(2)
    det = cv2.QRCodeDetector()
    val, pts, _ = det.detectAndDecode(img)
    if not val:
        print('qr decode failed', file=sys.stderr)
        sys.exit(4)
    print(val)


if __name__ == '__main__':
    main()
