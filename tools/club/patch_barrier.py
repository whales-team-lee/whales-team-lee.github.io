"""메인 맵 레스토랑 앞 길 끝(동호회 거리 입구)의 '공사중' 표지판·라바콘 2개·그림자를 뺌 (2026-12-27 대표님 결정). patch_road.py 다음에 한 번만 돌림
사용: python patch_barrier.py C.png D.png 저장소/m13
C = V1.3 원본 SVG의 그 자리(viewBox 40 4755 200 120, 2배, 나무와 바닥 글씨는 뺌), D = 거기서 표지판 묶음(exit-south-west)과 그림자까지 뺀 것
표지판 뒤의 막힌 칸(x 229~242, y 356~367)도 걷는 길로 풂"""
import sys, json
from PIL import Image, ImageChops, ImageDraw, ImageFilter
X, Y, W, H = 40, 4755, 200, 120
c, d = [Image.open(p).convert('RGB') for p in sys.argv[1:3]]; M = sys.argv[3]; assert c.size == d.size == (W * 2, H * 2)
m = ImageChops.difference(c, d).convert('L').point(lambda v: 255 if v > 2 else 0).filter(ImageFilter.MaxFilter(25))
r, k = Y // 512, X // 512; f = f'{M}/tiles/{r}_{k}.webp'; t = Image.open(f).convert('RGB'); at = ((X - k * 512) * 2, (Y - r * 512) * 2)
reg = t.crop((*at, at[0] + W * 2, at[1] + H * 2)); o = Image.composite(d, reg, m.filter(ImageFilter.GaussianBlur(1))); t.paste(o, at); t.save(f, quality=90, method=6)
ov = Image.open(M + '/overview.webp').convert('RGB'); q = 4104 / ov.width; ov.paste(o.resize((round(W / q), round(H / q)), Image.LANCZOS), (round(X / q), round(Y / q))); ov.save(M + '/overview.webp', quality=88, method=6)
p = M + '/walk.json'; w = json.load(open(p, encoding='utf-8')); g = w['grid']; ox, oy = w['origin']; n = 0
for y in range(356, 368):
    s = list(g[int(y - oy)])
    for x in range(229, 243):
        if s[int(x - ox)] == '4': s[int(x - ox)] = '0'; n += 1
    g[int(y - oy)] = ''.join(s)
json.dump(w, open(p, 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False); print('바뀐 곳', m.getbbox(), '푼 칸', n)
# 입구 옆 가로등(streetlamp-22) 가림 그림의 기둥에 라바콘 조각이 섞여 있어 기둥 색으로 메움. 다른 가림 그림을 다시 받지 않게 새 이름으로
import os
f, n = M + '/occ/o232.webp', M + '/occ/o232b.webp'
if os.path.exists(f):
    i = Image.open(f).convert('RGBA'); row = i.crop((0, 150, i.width, 151))
    for y in range(158, 188): i.paste(row, (0, y))
    i.save(n, quality=95, method=6); os.remove(f); p = M + '/objects.json'; t = open(p, encoding='utf-8').read(); assert t.count('occ/o232.webp') == 1; open(p, 'w', encoding='utf-8').write(t.replace('occ/o232.webp', 'occ/o232b.webp')); print('가로등')
