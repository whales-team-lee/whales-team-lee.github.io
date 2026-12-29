"""레스토랑 앞 돌길(클럽스트리트 글씨 둘레)에 남은 작은 검은 자국 두 개를 돌 색으로 메움 (2026-12-29 대표).
둘 다 돌 한 장 안쪽이라 이음선·글씨·화살표는 건드리지 않음.
  python3 tools/fix_road_dots.py     → m13/tiles/9_0 , m13/overview.webp
맵을 다시 만들면 patch_road.py · fix_grass_strip.py 다음에 돌림. index.html의 tiles·overview 번호도 올릴 것."""
import os
from PIL import Image, ImageDraw, ImageFilter
M = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'm13')
f = M + '/tiles/9_0.webp'
t = Image.open(f).convert('RGB')
n = Image.open(M + '/tiles/9_1.webp').convert('RGB')      # 돌 무늬가 가로 512(맵 단위)마다 되풀이됨
v = Image.open(M + '/overview.webp').convert('RGB')
q = 4104 / v.width
for x0, y0, x1, y1, dy in ((380, 470, 387, 481, 16), (848, 701, 886, 713, 0)):    # 자국 자리(조각 그림점). dy = 같은 돌의 아래쪽에서 가져올 거리, 0이면 무늬가 똑같은 옆 조각에서
    m = Image.new('L', (x1 - x0 + 4, y1 - y0 + 4))
    ImageDraw.Draw(m).rectangle((2, 2, x1 - x0 + 1, y1 - y0 + 1), fill=255)
    t.paste((t if dy else n).crop((x0 - 2, y0 - 2 + dy, x1 + 2, y1 + 2 + dy)), (x0 - 2, y0 - 2), m.filter(ImageFilter.GaussianBlur(.8)))
    # 전체 지도: 자국 둘레만 다시 줄여 넣음
    a, b = int((x0 / 2) / q) - 1, int((9 * 512 + y0 / 2) / q) - 1
    c, d = int((x1 / 2) / q) + 2, int((9 * 512 + y1 / 2) / q) + 2
    v.paste(t.resize((c - a, d - b), Image.LANCZOS, (a * q * 2, (b * q - 4608) * 2, c * q * 2, (d * q - 4608) * 2)), (a, b))
t.save(f, quality=90, method=6)
v.save(M + '/overview.webp', quality=88, method=6)
