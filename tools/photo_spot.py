"""사진 스팟을 산호 바다 앞 (97, 140)으로 옮김 (2026-12-30 대표). 옛 photo_ring.py(바닥에 점선을 굽던 도구)를 대신함.
이제 점선과 깃발은 바닥에 굽지 않음: 맵에서는 따로 그리고(index.html photoRing·photoFlag), 공식 사진에서는 안 그림.
  python3 tools/photo_spot.py <옛 자리의 깨끗한 바닥.png> <깃발.png>
    → m13/tiles/4_4 · 5_4, m13/overview.webp 에서 옛 깃발·점선 지움
    → m13/occ/photo_ring.webp · photo_flag.webp 만듦
바닥.png = V1.3 원본 svg의 (2226, 2350)에서 420x300을 2배로 그린 것, 깃발.png = 원본 beach-activity-flag의 깃대와 깃발만(원점 20, 80) 2배.
둘 다 원본보관/맵_사진스팟/. 지우기는 한 번만 돌리면 됨(두 번 돌려도 같은 그림). 존을 옮기면 X·Y와 m13/walk.json photo·trash.avoid, 서버 좌표를 함께."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
M = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'm13')
X, Y, R = 97, 140, 4.5
CX, CY = (X - Y) * 16 + 2052, (X + Y) * 8 + 4
RX = R * 2 ** .5 * 16
SAND, SEA = (201, 166, 128), (246, 253, 248)


def region(x0, y0, w, h):
    im = Image.new('RGB', (w * 2, h * 2))
    for r in range(y0 // 512, (y0 + h - 1) // 512 + 1):
        for c in range(x0 // 512, (x0 + w - 1) // 512 + 1):
            im.paste(Image.open(f'{M}/tiles/{r}_{c}.webp').convert('RGB'), ((c * 512 - x0) * 2, (r * 512 - y0) * 2))
    return im


def mask(w, h, cx, cy, k, rx, f):
    """옛 점선 띠와 깃발 자리. k = 맵 1px이 몇 칸인지"""
    m = Image.new('L', (w, h))
    d = ImageDraw.Draw(m)
    for q, v in ((rx + 7, 255), (rx - 7, 0)):
        d.ellipse((cx - q * k, cy - (q / 2 + (2 if v else -2)) * k, cx + q * k, cy + (q / 2 + (2 if v else -2)) * k), fill=v)
    d.rectangle((cx - 4 * k, cy - 77 * k, cx + 31 * k, cy - 48 * k), fill=255)
    d.rectangle((cx - 4 * k, cy - 77 * k, cx + 4 * k, cy + 4 * k), fill=255)
    return m.filter(ImageFilter.GaussianBlur(f))


def clean(base):
    x0, y0, ox, oy = 2226, 2350, 2436, 2516
    old = region(x0, y0, 420, 300)
    new = Image.composite(base, old, mask(840, 600, (ox - x0) * 2, (oy - y0) * 2, 2, RX, 1.5))
    for r in (4, 5):
        f = f'{M}/tiles/{r}_4.webp'
        t = Image.open(f).convert('RGB')
        t.paste(new, ((x0 - 2048) * 2, (y0 - r * 512) * 2))
        t.save(f, quality=92, method=6)
    f = f'{M}/overview.webp'
    o = Image.open(f).convert('RGB')
    k = o.width / 4104
    b = Image.new('RGB', o.size)
    b.paste(new.resize((round(420 * k), round(300 * k)), Image.LANCZOS), (round(x0 * k), round(y0 * k)))
    Image.composite(b, o, mask(*o.size, ox * k, oy * k, k, RX, .5)).save(f, quality=90, method=6)


def ring():
    """모래에서는 갈색, 물에서는 흰 점선"""
    w, h, k = 236, 126, 4
    x0, y0 = CX - w // 2, CY - h // 2
    g = Image.new('L', (w * 2 * k, h * 2 * k))
    d = ImageDraw.Draw(g)
    for i in range(28):
        a = np.linspace((i - .31) / 28 * 2 * np.pi, (i + .31) / 28 * 2 * np.pi, 24)
        p = [((w + np.cos(t) * RX * 2) * k, (h + np.sin(t) * RX) * k) for t in a]
        d.line(p, fill=255, width=6 * k, joint='curve')
        for q in (p[0], p[-1]):
            d.ellipse((q[0] - 3 * k, q[1] - 3 * k, q[0] + 3 * k, q[1] + 3 * k), fill=255)
    g = np.asarray(g.resize((w * 2, h * 2), Image.LANCZOS)).astype(float)
    c = np.asarray(region(x0, y0, w, h)).astype(int)
    sea = np.asarray(Image.fromarray(((c[..., 2] > c[..., 0] - 4) * 255).astype('uint8')).filter(ImageFilter.MedianFilter(5))) > 127
    out = np.dstack([np.where(sea[..., None], SEA, SAND), g * np.where(sea, .8, 1)])
    Image.fromarray(np.round(out).astype('uint8'), 'RGBA').save(f'{M}/occ/photo_ring.webp', quality=92, method=6)
    print('점선', x0, y0, w, h)


if __name__ == '__main__':
    clean(Image.open(sys.argv[1]).convert('RGB'))
    ring()
    fl = Image.open(sys.argv[2]).convert('RGBA').crop((36, 12, 98, 164))
    fl.save(f'{M}/occ/photo_flag.webp', quality=92, method=6)
    print('깃발', CX - 20 + 18, CY - 80 + 6, 31, 76)
