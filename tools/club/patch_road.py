"""메인 맵 남서쪽 길 끝의 바닥 글씨 'NEW 맵 (준비중)' → '동호회 거리' (2026-12-27). 바뀐 픽셀만 m13 조각·전체 지도에 덮음
사용: python patch_road.py A.png B.png L.png 저장소/m13   (한 번만 돌림)
A = V1.3 원본 SVG의 그 자리(viewBox 100 4700 512 340, 2배)에 옛 글씨를 그린 것, B = 글씨를 뺀 것, L = 흰 바탕에 새 글씨"""
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
X, Y, W, H = 100, 4700, 512, 340
a, b, l = [Image.open(p).convert('RGB') for p in sys.argv[1:4]]; M = sys.argv[4]
assert a.size == b.size == l.size == (W * 2, H * 2)
old = ImageChops.difference(a, b).convert('L').point(lambda v: 255 if v > 1 else 0).filter(ImageFilter.MaxFilter(5))
zone = Image.new('L', a.size); f = lambda x, y: ((316 + 32 * x - 32 * y - X) * 2, (4891.2 + 16 * x + 16 * y - Y) * 2)
ImageDraw.Draw(zone).polygon([f(-4.4, -.8), f(4.4, -.8), f(4.4, .8), f(-4.4, .8)], fill=255); old = ImageChops.multiply(old, zone)      # 글씨가 있던 자리만
new = np.asarray(l.convert('L')).astype(float); al = ((255 - new) / (255 - 0x68)).clip(0, 1)[..., None] * .8      # 원본과 같은 #686868, 80%
print('옛 글씨 자리', old.getbbox())
reg = Image.new('RGB', a.size); T = {}
for r in range(Y // 512, (Y + H - 1) // 512 + 1):
    for c in range(X // 512, (X + W - 1) // 512 + 1): T[r, c] = Image.open(f'{M}/tiles/{r}_{c}.webp').convert('RGB'); reg.paste(T[r, c], ((c * 512 - X) * 2, (r * 512 - Y) * 2))
o = Image.composite(b, reg, old.filter(ImageFilter.GaussianBlur(1))); o = np.asarray(o).astype(float) * (1 - al) + 0x68 * al; o = Image.fromarray(o.round().astype('uint8'))
ch = np.asarray(ImageChops.difference(o, reg).convert('L')) > 0; bx = Image.fromarray(ch).getbbox(); print('바뀐 곳', bx)
for (r, c), t in T.items():
    at = ((X - c * 512) * 2, (Y - r * 512) * 2); n = t.copy(); n.paste(o, at)
    if ImageChops.difference(n, t).getbbox(): n.save(f'{M}/tiles/{r}_{c}.webp', quality=90, method=6); print('조각', r, c)
ov = Image.open(M + '/overview.webp').convert('RGB'); k = 4104 / ov.width; p = [int(v // (2 * k)) for v in bx[:2]] + [int(v // (2 * k)) + 1 for v in bx[2:]]
q = (round((X + bx[0] / 2) / k), round((Y + bx[1] / 2) / k)); s = o.crop(bx).resize((round((bx[2] - bx[0]) / 2 / k), round((bx[3] - bx[1]) / 2 / k)), Image.LANCZOS); ov.paste(s, q); ov.save(M + '/overview.webp', quality=88, method=6)
