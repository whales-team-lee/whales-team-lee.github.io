"""쓰레기가 생길 수 있는 자리 목록 (2026-12-16 사용자 결정)
- 해변: 모래 위만 (잔디 제외) → walk.json trash.sand
- 리조트 안: 길·광장 돌바닥 위만 (잔디·건물·나무 그림 뒤 제외, 입장 스팟·사진 스팟 4m 밖) → walk.json trash.resort
맵 바닥 그림(m13/tiles)의 색으로 고름. build_v13.py로 walk.json을 다시 만든 뒤 이 파일도 다시 돌릴 것.
"""
import json, os
from PIL import Image
R = os.path.join(os.path.dirname(__file__), '..') + '/'
d = json.load(open(R + 'm13/walk.json')); p = d['proj']; K, Rr, OX, OY = p['K'], p['R'], p['OX'], p['OY']
O = json.load(open(R + 'm13/objects.json'))['objects']
cols, rows = d['cols'], d['rows']; ox, oy = d['origin']; G = d['grid']; CS = d['cell']
def cell(x, y):
    c = int((x - ox) // CS); r = int((y - oy) // CS)
    return G[r][c] if 0 <= r < rows and 0 <= c < cols else '7'
tiles = {}
def scr(x, y): return (x - y) * K + OX, (x + y) * K * Rr + OY
def px(x, y):
    mx, my = scr(x, y); c, r = int(mx // 512), int(my // 512); k = f'{r}_{c}'
    if k not in tiles:
        f = R + f'm13/tiles/{k}.webp'; tiles[k] = Image.open(f).convert('RGB') if os.path.exists(f) else None
    im = tiles[k]
    if im is None: return None
    u, v = int((mx - c * 512) * 2), int((my - r * 512) * 2)
    return im.getpixel((u, v)) if 0 <= u < im.width and 0 <= v < im.height else None
def inpoly(P, x, y):
    c = False; j = len(P) - 1
    for i in range(len(P)):
        xi, yi = P[i]; xj, yj = P[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
def kind(rgb):
    r, g, b = rgb
    if g > r + 12 and g >= b: return 'grass'
    if 175 <= r <= 245 and r >= g >= b and 18 <= r - b <= 42 and 5 <= r - g <= 16: return 'stone'
    if r >= 225 and r - b >= 50 and g >= 200: return 'sand'
    return 'other'
S = {'sand': set(), 'stone': set()}
for y in range(int(oy), int(oy + rows * CS)):
    for x in range(int(ox), int(ox + cols * CS)):
        X, Y = x + .5, y + .5
        if cell(X, Y) != '0': continue
        rgb = px(X, Y)
        if rgb is None: continue
        k = kind(rgb); beach = inpoly(d['trash']['poly'], X, Y)
        if beach and k == 'sand': S['sand'].add((X, Y))
        elif not beach and k == 'stone': S['stone'].add((X, Y))
def ok(k, x, y): return all((x + dx, y + dy) in S[k] for dx in (-1, 0, 1) for dy in (-1, 0, 1))
avoid = [(t[1], t[2]) for t in d['tri']] + [(d['photo']['x'], d['photo']['y'])]
def far(x, y): return all((x - a) ** 2 + (y - b) ** 2 > 16 for a, b in avoid)
def hidden(x, y, pad=6):
    sx, sy = scr(x, y)
    return any(o['x'] - pad <= sx <= o['x'] + o['w'] + pad and o['y'] - pad <= sy <= o['y'] + o['h'] + pad for o in O)
def pick(k, more=lambda x, y: True):
    return sorted([[x, y] for x, y in S[k] if int(x) % 2 == 0 and int(y) % 2 == 0 and ok(k, x, y) and not hidden(x, y) and more(x, y)])
d['trash']['sand'] = pick('sand'); d['trash']['resort'] = pick('stone', far)
print('sand', len(d['trash']['sand']), 'resort', len(d['trash']['resort']))
open(R + 'm13/walk.json', 'w').write(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
