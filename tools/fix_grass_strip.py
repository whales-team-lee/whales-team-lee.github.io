"""공사장(건물 자리 1) 뒤 돌길 두 장 사이에 비친 가는 풀 띠를 돌바닥으로 메움 (2026-12-29 대표: 불필요한 잔디 제거).
돌 무늬가 가로 512(맵 단위)마다 되풀이되므로, 오른쪽 512의 깨끗한 돌바닥을 그대로 옮겨 줄눈까지 이어짐.
  python3 tools/fix_grass_strip.py     → m13/tiles/9_0 · 9_1 · 10_1 , m13/overview.webp
맵을 build_v13.py로 다시 만들면 다시 돌림. index.html의 tiles·overview 번호도 올릴 것."""
import os
import numpy as np
from PIL import Image, ImageFilter
M = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'm13')
X, Y, W, H = 480, 5030, 230, 125          # 풀 띠가 있는 자리 (맵 단위, 그림은 2배)


def cut(x, y, w, h):
    o = Image.new('RGB', (w * 2, h * 2))
    for r in range(y // 512, (y + h - 1) // 512 + 1):
        for k in range(x // 512, (x + w - 1) // 512 + 1):
            o.paste(Image.open(f'{M}/tiles/{r}_{k}.webp').convert('RGB'), ((k * 512 - x) * 2, (r * 512 - y) * 2))
    return o


a, b = cut(X, Y, W, H), cut(X + 512, Y, W, H)
p = np.asarray(a).astype(int)
g = (p[..., 1] - p[..., 0] > 12) & (p[..., 1] - p[..., 2] > 25)      # 풀색
yy, xx = np.mgrid[0:H * 2, 0:W * 2]
wx, wy = X + xx / 2, Y + yy / 2
near = (np.abs((wy - 5040) - (wx - 496) * .49) < 16) & (wx < 694) & (wy < 5143)   # 띠만 (오른쪽 아래 나무·잔디는 뺌)
grow = lambda v, n: np.asarray(Image.fromarray((v * 255).astype('uint8')).filter(ImageFilter.MaxFilter(n))) > 0
dark = p.sum(2) < 330                                                 # 건물·나무 테두리는 그대로
line = (np.abs((wy - 5133.5) - (wx - 692) * .5) < 4) & (wx >= 690) & (wx < 714)   # 띠 끝에서 나무까지 이어진 가는 금
m = ((grow(g & near, 9) & ~((wx < 502) & dark)) | (line & ~grow(dark, 7))) & ~((wx > 694) & grow(dark, 7)) & (wx > 494.5)
edge = (wx < 504) & (wy < 5054) & dark & (p[..., 1] - p[..., 0] > 8)   # 건물 테두리에 번진 풀색은 회색으로
p[edge] = p[edge].min(1)[:, None]
a = Image.fromarray(p.astype('uint8'))
m = (m * 255).astype('uint8')
o = Image.composite(b, a, Image.fromarray(m).filter(ImageFilter.GaussianBlur(.8)))
ys, xs = np.nonzero(m)
print('메운 자리', X + xs.min() / 2, Y + ys.min() / 2, X + xs.max() / 2, Y + ys.max() / 2, len(xs))
for r in range(Y // 512, (Y + H - 1) // 512 + 1):
    for k in range(X // 512, (X + W - 1) // 512 + 1):
        x0, y0 = max(X, k * 512), max(Y, r * 512)
        x1, y1 = min(X + W, k * 512 + 512), min(Y + H, r * 512 + 512)
        if not m[(y0 - Y) * 2:(y1 - Y) * 2, (x0 - X) * 2:(x1 - X) * 2].any():
            continue
        f = f'{M}/tiles/{r}_{k}.webp'
        t = Image.open(f).convert('RGB')
        t.paste(o.crop(((x0 - X) * 2, (y0 - Y) * 2, (x1 - X) * 2, (y1 - Y) * 2)), ((x0 - k * 512) * 2, (y0 - r * 512) * 2))
        t.save(f, quality=90, method=6)
        print('고침', r, k)
v = Image.open(M + '/overview.webp').convert('RGB')
q = 4104 / v.width
v.paste(o.resize((round(W / q), round(H / q)), Image.LANCZOS), (round(X / q), round(Y / q)))
v.save(M + '/overview.webp', quality=88, method=6)
