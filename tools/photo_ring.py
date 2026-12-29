"""사진 스팟 바닥 점선을 새 크기로 다시 그림 (2026-12-29 대표: 입장존 2.25 m, 점선도 새 크기로).
옛 점선(타일 2배 크기로 가로 반지름 96)을 둘레 모래색으로 메우고, 게임 walk.json photo의 r과 같은 크기로 새로 그림.
  python3 tools/photo_ring.py     → m13/tiles/4_4 · 5_4 , m13/overview.webp , m13/walk.json 의 photo.r
한 번만 돌릴 것: 두 번 돌리면 새 점선 위에 또 그림. 맵을 build_v13.py로 다시 만들면 옛 점선으로 돌아가므로 이 파일을 다시 돌림. index.html의 tiles·overview·walk.json 번호도 올릴 것."""
import os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
M = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'm13')
R = 4.5                                   # 게임 단위(1 = 0.5 m) → 2.25 m
CX, CY = 2436, 2516                       # 맵 그림에서 가운데 (169, 145)
RX = R * 2 ** .5 * 16
SAND, SEA = (201, 166, 128), (246, 253, 248)


def heal(a, cx, cy, rx, w, pole):
    """옛 점선이 지나는 띠를 안쪽·바깥쪽 색을 이어 메움. 깃대는 그대로"""
    h, wd, _ = a.shape
    yy, xx = np.mgrid[0:h, 0:wd].astype(float)
    dx, dy = xx - cx, (yy - cy) * 2
    d = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    out = a.copy()
    # 띠의 두께는 화면에서 같으므로, 위아래에서는 두 배로 벌어짐
    t = w * (1 + np.abs(np.sin(ang)))
    m = (np.abs(d - rx) < t) & ~((np.abs(dx) <= pole) & (dy < 0))
    for y, x in zip(*np.nonzero(m)):
        k = (d[y, x] - (rx - t[y, x])) / (2 * t[y, x])
        c = np.zeros(3)
        for s, q in ((rx - t[y, x] - 1, 1 - k), (rx + t[y, x] + 1, k)):
            X, Y = cx + np.cos(ang[y, x]) * s, cy + np.sin(ang[y, x]) * s / 2
            if abs(X - cx) <= pole + 1 and Y < cy:
                X = cx + (pole + 2) * (1 if x >= cx else -1)
            c += a[int(round(Y)), int(round(X))].astype(float) * q
        out[y, x] = np.clip(np.round(c), 0, 255)
    return out


def ring(im, cx, cy, rx, lw, pole):
    """새 점선: 모래에서는 예전 점선 색, 물에서는 흰 점선"""
    k = 4
    x0, y0, x1, y1 = int(cx - rx - 12), int(cy - rx / 2 - 12), int(cx + rx + 12), int(cy + rx / 2 + 12)
    g = Image.new('L', ((x1 - x0) * k, (y1 - y0) * k))
    dr = ImageDraw.Draw(g)
    n = 28
    for i in range(n):
        a = np.linspace((i - .31) / n * 2 * np.pi, (i + .31) / n * 2 * np.pi, 24)
        p = [((cx - x0 + np.cos(t) * rx) * k, (cy - y0 + np.sin(t) * rx / 2) * k) for t in a]
        dr.line(p, fill=255, width=round(lw * k), joint='curve')
        for q in (p[0], p[-1]):
            e = lw * k / 2
            dr.ellipse((q[0] - e, q[1] - e, q[0] + e, q[1] + e), fill=255)
    g = np.asarray(g.resize((x1 - x0, y1 - y0), Image.LANCZOS)).astype(float) / 255
    a = np.asarray(im).copy()
    c = a[y0:y1, x0:x1].astype(float)
    sea = np.asarray(Image.fromarray(((c[..., 2] > c[..., 0] - 4) * 255).astype('uint8')).filter(ImageFilter.MedianFilter(5))) > 127
    col = np.where(sea[..., None], np.array(SEA, float), np.array(SAND, float))
    xs = np.arange(x0, x1)[None, :]
    ys = np.arange(y0, y1)[:, None]
    g = np.where((np.abs(xs - cx) <= pole) & (ys < cy), 0, g)[..., None] * np.where(sea[..., None], .8, 1)
    a[y0:y1, x0:x1] = np.round(c * (1 - g) + col * g)
    return Image.fromarray(a.astype('uint8'))


if __name__ == '__main__':
    T = [os.path.join(M, 'tiles', f'{r}_4.webp') for r in (4, 5)]
    im = Image.new('RGB', (1024, 2048))
    for i, f in enumerate(T):
        im.paste(Image.open(f).convert('RGB'), (0, i * 1024))
    ox, oy = 4 * 512, 4 * 512
    cx, cy = (CX - ox) * 2, (CY - oy) * 2
    im = Image.fromarray(heal(np.asarray(im), cx, cy, 96, 6, 2))
    im = ring(im, cx, cy, RX * 2, 6, 3)
    for i, f in enumerate(T):
        im.crop((0, i * 1024, 1024, i * 1024 + 1024)).save(f, quality=92, method=6)
    f = os.path.join(M, 'overview.webp')
    o = Image.open(f).convert('RGB')
    k = o.width / 4104
    o = Image.fromarray(heal(np.asarray(o), CX * k, CY * k, 48 * k, 1.6, 1))
    ring(o, CX * k, CY * k, RX * k, 1.2, 1).save(f, quality=90, method=6)
    f = os.path.join(M, 'walk.json')
    s = open(f, encoding='utf-8').read()
    s, n = re.subn(r'("photo":\s*\{"x":\s*169\.0,\s*"y":\s*145\.0,\s*"r":\s*)3\.0', r'\g<1>%s' % R, s)
    assert n == 1, 'photo.r'
    open(f, 'w', encoding='utf-8').write(s)
