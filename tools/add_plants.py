#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""빈 잔디에 야자수·나무·수풀을 더하고 레스토랑 안 가구를 막음 (2026-12-25 사용자 요청).

맵 도구(build_v13.py → build_v13_occ.py)로 맵을 처음부터 다시 만들면 마지막에 한 번 더 돌릴 것.
이미 심은 맵에 다시 돌리면 멈춤. 자리 목록은 tools/v13_plants.json.
 - 그림: 원본보관/WHALES_Resort_V1.3.zip 의 맵 SVG 안 식물 PNG·그림자(원래 맵과 같은 그림·같은 그림자 방식)
 - 고치는 것: m13/tiles(바뀐 조각만), m13/overview.webp, m13/occ/p_*.webp, m13/objects.json, m13/walk.json(걷기 칸만)
   → index.html 의 tiles·overview·walk.json·objects.json 번호를 올릴 것
쓰는 법: Pillow 가 있는 파이썬으로  python3 -I tools/add_plants.py
"""
import base64, io, json, math, os, re, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = lambda *p: os.path.join(ROOT, 'm13', *p)
D = json.load(open(os.path.join(ROOT, 'tools', 'v13_plants.json'), encoding='utf-8'))
OB = json.load(open(M('objects.json'), encoding='utf-8'))
if any(o['el'].startswith('add-') for o in OB['objects']):
    sys.exit('이미 심은 맵입니다')
raw = open(M('walk.json'), encoding='utf-8').read(); W = json.loads(raw)
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
assert dump(W) == raw.rstrip('\n'), 'walk.json 형식이 다름'
P = lambda x, y: ((x - y) * 16 + 2052, (x + y) * 8 + 4)     # 게임 좌표 → 맵 1배 px

svg = zipfile.ZipFile(os.path.join(ROOT, '원본보관', 'WHALES_Resort_V1.3.zip')).read('WHALES_Resort_Final/01_Final_Map/WHALES_Resort_V1.3.svg').decode()
def pic(i):
    k = svg.index(f'id="{i}"'); m = re.compile(r'base64,([^"]+)"').search(svg, k)
    return Image.open(io.BytesIO(base64.b64decode(m[1]))).convert('RGBA')
ART, SHA = {}, {}

# 맵 전체를 2배 그림 한 장으로
TR, TC = W['proj']['trows'], W['proj']['tcols']
FW, FH = W['proj']['W'] * 2, W['proj']['H'] * 2      # 맨 오른쪽·맨 아래 조각은 1024보다 작음
full = Image.new('RGB', (FW, FH))
for r in range(TR):
    for c in range(TC):
        full.paste(Image.open(M('tiles', f'{r}_{c}.webp')).convert('RGB'), (c * 1024, r * 1024))
hit = set()
def mark(x, y, w, h):
    for r in range(max(0, y // 1024), min(TR - 1, (y + h) // 1024) + 1):
        for c in range(max(0, x // 1024), min(TC - 1, (x + w) // 1024) + 1): hit.add((r, c))

new = []
for n, (kind, gx, gy, asset, sc) in enumerate(sorted(D['plants'], key=lambda p: p[1] + p[2])):
    tx, ty, ts = D['assets'][asset]; bx, by = P(gx, gy)
    if asset not in ART: ART[asset] = pic('outline-png-' + asset)
    a = ART[asset]; k = sc * ts
    x, y = round(bx + tx * sc), round(by + ty * sc); w, h = round(a.width * k), round(a.height * k)
    # 그림자 (원래 맵과 같음: 큰 나무는 눕힌 모양, 수풀은 타원, 진하기 17%)
    fam = re.sub(r'_\d+$', '', asset)
    if kind in ('palm', 'twin', 'tree'):
        if fam not in SHA: SHA[fam] = pic('selected-shadow-' + fam)
        s = SHA[fam]; x0, y0 = bx - 40, by - 110; X, Y = 330, 130
        # 화면(2배) → 그림자 그림 좌표: sx = u - .72 v, sy = -.36 v (u, v = 밑동 기준 원래 그림 좌표)
        # u, v 는 (그림 좌표 * ts + t) → 거꾸로 풀어 affine 으로
        # X' = (px/2 + x0 - bx)/sc = u - .72v ; Y' = (py/2 + y0 - by)/sc = -.36v
        iv = -1 / .36; q = 1 / (2 * sc); ox, oy = (x0 - bx) / sc, (y0 - by) / sc
        co = (q / ts, .72 * iv * q / ts, (ox + .72 * iv * oy - tx) / ts, 0, iv * q / ts, (iv * oy - ty) / ts)
        sh = s.transform((X * 2, Y * 2), Image.AFFINE, co, Image.BICUBIC)
        sx, sy = round(x0 * 2), round(y0 * 2)
        sh.putalpha(sh.getchannel('A').point(lambda v: round(v * .17)))
    else:
        from PIL import ImageDraw
        rx, ry = w * .335, w * .125; X, Y = round(rx * 2 + 8), round(ry * 2 + 8)
        big = Image.new('L', (X * 8, Y * 8), 0); ImageDraw.Draw(big).ellipse([16, 16, X * 8 - 16, Y * 8 - 16], fill=round(255 * .17))
        sh = Image.new('RGBA', (X * 2, Y * 2), (41, 64, 45, 0)); sh.putalpha(big.resize((X * 2, Y * 2), Image.LANCZOS))
        sx, sy = round((bx + w * .125 - X / 2) * 2), round((by + w * .06 - Y / 2) * 2)
    full.paste(sh, (sx, sy), sh); mark(sx, sy, sh.width, sh.height)
    name = f'p_{asset}_{round(sc * 1000)}.webp'
    im = a.resize((w * 2, h * 2), Image.LANCZOS)
    if not os.path.exists(M('occ', name)): im.save(M('occ', name), quality=90, method=6)
    o = {'el': f'add-{kind}-{n:03d}', 'k': 'tree', 'x': x, 'y': y, 'w': w, 'h': h,
         'box': [round(gx - .6, 3), round(gx + .6, 3), round(gy - .6, 3), round(gy + .6, 3)], 'src': 'm13/occ/' + name, 'i': 10500 + n}
    new.append((o, im))
key = lambda o: o['box'][1] + o['box'][3]
for o, im in new:
    full.paste(im, (o['x'] * 2, o['y'] * 2), im); mark(o['x'] * 2, o['y'] * 2, im.width, im.height)
    for p in OB['objects']:      # 앞에 있는 원래 물체는 다시 위에
        if p['k'] != 'roof' and not p['el'].startswith(('add-', 'boat-')) and key(p) > key(o) and p['x'] < o['x'] + o['w'] and o['x'] < p['x'] + p['w'] and p['y'] < o['y'] + o['h'] and o['y'] < p['y'] + p['h']:
            q = Image.open(os.path.join(ROOT, p['src'])).convert('RGBA'); full.paste(q, (round(p['x'] * 2), round(p['y'] * 2)), q); mark(round(p['x'] * 2), round(p['y'] * 2), *q.size)
def cut(rc):
    r, c = rc; f = M('tiles', f'{r}_{c}.webp'); n = full.crop((c * 1024, r * 1024, min(FW, c * 1024 + 1024), min(FH, r * 1024 + 1024)))
    assert n.size == Image.open(f).size, (rc, n.size)
    n.save(f, quality=90, method=6)
full.load()
with ThreadPoolExecutor(6) as ex: list(ex.map(cut, sorted(hit)))
ov = Image.open(M('overview.webp')).convert('RGB')           # 전체 지도: 심은 자리만 덮음 (지붕 덮개 등은 그대로)
for o, im in new:
    X, Y = o['x'] // 4 - 2, o['y'] // 4 - 2; w4, h4 = o['w'] // 4 + 5, o['h'] // 4 + 5
    lay = Image.new('RGBA', (w4 * 8, h4 * 8), (0, 0, 0, 0)); lay.paste(im, (o['x'] * 2 - X * 8, o['y'] * 2 - Y * 8), im)
    for p in OB['objects']:
        if p['k'] != 'roof' and not p['el'].startswith('boat-') and key(p) > key(o):
            q = Image.open(os.path.join(ROOT, p['src'])).convert('RGBA')
            px, py = round(p['x'] * 2) - X * 8, round(p['y'] * 2) - Y * 8
            if px < lay.width and py < lay.height and px + q.width > 0 and py + q.height > 0: lay.paste((0, 0, 0, 0), (px, py), q.getchannel('A'))
    lay = lay.resize((w4, h4), Image.LANCZOS); ov.paste(lay, (X, Y), lay)
ov.save(M('overview.webp'), quality=88, method=6)

L = OB['objects']
for o, _ in new:
    i = next((j for j, p in enumerate(L) if key(p) > key(o)), len(L)); L.insert(i, o)

# 레스토랑 주방·뒤기둥: 앞에 선 사람이 냉장고·싱크대에 가려지지 않게 실제 땅 자리로 고치고, 탁자·의자보다 먼저(뒤에) 그림
def rest_back(L):
    a = [next(o for o in L if o['el'] == e) for e in ('restaurant-rear_posts', 'restaurant-kitchen')]
    a[0]['box'] = [241.5, 262.5, 315.5, 316.5]; a[1]['box'] = [243, 260, 315.5, 319]
    for o in a: L.remove(o)
    i = min(j for j, o in enumerate(L) if o['el'].startswith(('restaurant-table_', 'restaurant-stool_')))
    L[i:i] = a
rest_back(L)

# 걷기 칸
g = [list(r) for r in W['grid']]; X0, Y0 = W['origin']; nb = 0
def block(x, y):
    global nb
    c, r = int(x - X0), int(y - Y0)
    if g[r][c] == '0': g[r][c] = '4'; nb += 1
def disc(cx, cy, rad):
    for y in range(int(cy - rad) - 1, int(cy + rad) + 2):
        for x in range(int(cx - rad) - 1, int(cx + rad) + 2):
            if math.hypot(x + .5 - cx, y + .5 - cy) < rad: block(x, y)
for o, _ in new:
    rad = {'palm': 1.1, 'twin': 1.7, 'tree': 1.6}.get(o['el'].split('-')[1])
    if rad: disc((o['box'][0] + o['box'][1]) / 2, (o['box'][2] + o['box'][3]) / 2, rad)
# 레스토랑: 주방(싱크대·냉장고)·탁자 4·의자 16·기둥 6 (낮은 수풀은 지나갈 수 있음)
for y in range(315, 319):
    for x in range(243, 260): block(x, y)
for o in L:
    if o['el'].startswith('restaurant-table_'): disc((o['box'][0] + o['box'][1]) / 2, (o['box'][2] + o['box'][3]) / 2, 1.5)
    if o['el'].startswith('restaurant-stool_'): disc((o['box'][0] + o['box'][1]) / 2, (o['box'][2] + o['box'][3]) / 2, .75)
for x, y in ((242, 316), (261, 316), (242, 328), (261, 328), (242, 339), (261, 339)): block(x, y)
W['grid'] = [''.join(r) for r in g]
open(M('walk.json'), 'w', encoding='utf-8').write(dump(W))
open(M('objects.json'), 'w', encoding='utf-8').write(dump(OB))
print('심은 것', len(new), '· 바뀐 조각', len(hit), '· 막은 칸', nb)
