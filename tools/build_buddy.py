#!/usr/bin/env python3
"""버디 매칭방(BUDDY STATION) 건물 그림 — 맵 규격(2:1 디메트릭, 1m = 가로 32·세로 16·높이 40px)으로 코드로 그림 (2026-12-17)
디자인 원본: 채팅에서 확정한 buddy_station_v12.svg (바닥선 22.3도라 맵과 안 맞아, 늘리지 않고 치수를 정해 새로 그림)
  python3 -I tools/build_buddy.py <출력.svg>
좌표: x → 화면 오른쪽 아래, y → 화면 왼쪽 아래, z 위. 원점 = 바닥판 뒤쪽 모서리. 그림 안 원점 픽셀 = (ORX, ORY)
바닥판 6.5×10.4m, 정류장 x 0.9~5.6, y 1.2~9.2. 열린 입구는 +x 면(동호회 1·2와 같은 쪽), 뒤 벽은 x 0.9.
게시판(BOARD)은 바닥판 앞(+x) 땅 위, 화면 오른쪽 끝.
지붕은 불투명 청록(A안), 뒤 벽 창은 없음, 벤치는 가운데보다 앞(입구 쪽) — 2026-12-17 사용자 확정.
"""
import sys, os
GLASS = os.environ.get('GLASS') == '1'   # 지붕은 불투명 청록(2026-12-17 사용자 확정 A안). GLASS=1 이면 반투명 시안
ORX, ORY, VW, VH = 350, 150, 660, 480
INK = '#302F2C'; out = []; defs = []
P = lambda x, y, z=0: (ORX + 32 * (x - y), ORY + 16 * (x + y) - 40 * z)
f = lambda pts: ' '.join('%.2f,%.2f' % P(*p) for p in pts)
def poly(pts, fill, st=INK, w=1.1, extra=''):
    out.append(f'<polygon points="{f(pts)}" fill="{fill}" stroke="{st}" stroke-width="{w}" stroke-linejoin="round" {extra}/>')
def line(pts, st=INK, w=.8):
    out.append(f'<polyline points="{f(pts)}" fill="none" stroke="{st}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
def box(x0, y0, z0, x1, y1, z1, top, left, right, w=1.1, st=INK):
    poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], left, st, w)    # +y 면 (화면 왼쪽)
    poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], right, st, w)   # +x 면 (화면 오른쪽)
    poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], top, st, w)
def xtext(x, y, z, txt, size, length, fill='#fff'):   # +x 면 위 글씨 (y가 줄어드는 쪽으로 읽힘)
    px, py = P(x, y, z)
    out.append(f'<g transform="matrix(1 -0.5 0 1 {px:.2f} {py:.2f})"><text x="0" y="0" text-anchor="middle" dominant-baseline="central" '
               f'font-family="Verdana, Arial, sans-serif" font-weight="900" font-size="{size}" textLength="{length}" lengthAdjust="spacingAndGlyphs" fill="{fill}">{txt}</text></g>')

SX, SY, SZ = 6.5, 10.4, .25                  # 바닥판
X0, X1, Y0, Y1 = .9, 5.6, 1.2, 9.2          # 정류장
WALL = (X0, X0 + .2)                         # 뒤 벽 두께
ZF, ZB = 3.2, 2.7                            # 지붕 아래면 높이: 앞(입구, 높음) · 뒤(낮음)
OV, RT = .3, .14                             # 지붕 처마 · 두께
rz = lambda x: ZF + (ZB - ZF) * (X1 + OV - x) / (X1 - X0 + 2 * OV)   # 지붕 아래면 높이(x)

G = lambda n: out.append(('</g>' if G.on else '') + f'<g id="buddy-{n}">') or setattr(G, 'on', 1)   # 게임에서 따로 그리는 묶음 (tools/build_v13_occ.py)
G.on = 0

# 바닥판 (타일)
G('floor')
box(0, 0, 0, SX, SY, SZ, '#e8e5db', '#c4c0b4', '#b6b4a9')
TC = ['#f4f3ee', '#f0efea', '#f7f6f1', '#edece7', '#e8e8e4']
nx, ny = 4, 8
for i in range(nx):
    for j in range(ny):
        a, b = SX * i / nx, SX * (i + 1) / nx; c, d = SY * j / ny, SY * (j + 1) / ny
        poly([(a, c, SZ), (b, c, SZ), (b, d, SZ), (a, d, SZ)], TC[(i * 3 + j * 2) % 5], '#c8c9c5', .6)
poly([(0, 0, SZ), (SX, 0, SZ), (SX, SY, SZ), (0, SY, SZ)], 'none', INK, 1.1)

# 지붕 그림자 (바닥판 위, 땅 위 그림자는 tools/build_v13_clean.py): 맵 건물 그림자처럼 높이 1m에 x 쪽으로 0.85m
K = .85
out.append(f'<polygon points="{f([(X0 - OV + K * (ZB - SZ), Y0 - OV, SZ), (SX, Y0 - OV, SZ), (SX, Y1 + OV, SZ), (X0 - OV + K * (ZB - SZ), Y1 + OV, SZ)])}" fill="#29402D" opacity=".13"/>')

# 뒤 벽 (창 없음)
G('wall')
box(WALL[0], Y0 + .15, SZ, WALL[1], Y1 - .15, ZB - .02, '#faf9f0', '#d9dad4', '#f0eee5')

# 뒤 기둥 2개
PC = ('#d7d8d1', '#88928f', '#a9aeaa')
box(X0, Y0, SZ, X0 + .2, Y0 + .2, rz(X0), *PC)
box(X0, Y1 - .2, SZ, X0 + .2, Y1, rz(X0), *PC)

# 벤치 2개 (v12와 같은 모양: 다리 2 · 앉는 판 · 기둥 위에 뜬 등받이) — 가운데보다 앞(입구 쪽)에 두고 입구를 봄
WD = ('#d8b98b', '#aa8b64', '#b99a71'); LG = ('#929794', '#626a6a', '#777e7d'); PG = ('#a8aaa4', '#656d6b', '#797e7b')
BX = 3.75                                     # 등받이 뒤쪽 x (정류장 가운데 3.25보다 앞)
for n_, (a, b) in enumerate(((2.0, 4.4), (5.9, 8.3)), 1):
    G(f'bench{n_}')
    for py in (a + .3, b - .38):              # 등받이 기둥
        box(BX, py, SZ + .48, BX + .08, py + .08, SZ + 1.02, *PG, w=.7)
    box(BX - .02, a + .05, SZ + .62, BX + .1, b - .05, SZ + 1.02, '#d3b68b', '#af916c', '#b28e63', w=.8)   # 등받이
    for ly in (a + .25, b - .5):              # 다리
        box(BX + .22, ly, SZ, BX + .58, ly + .25, SZ + .4, *LG, w=.8)
    box(BX + .1, a, SZ + .4, BX + .7, b, SZ + .48, *WD, w=.8)                               # 앉는 판
    for k in (1, 2): line([(BX + .1 + .6 * k / 3, a + .06, SZ + .48), (BX + .1 + .6 * k / 3, b - .06, SZ + .48)], '#b39875', .7)

# 앞 기둥 2개
G('post1')
box(X1 - .2, Y0, SZ, X1, Y0 + .2, rz(X1), *PC)
G('post2')
box(X1 - .2, Y1 - .2, SZ, X1, Y1, rz(X1), *PC)

# 지붕 (앞 입구 쪽이 높은 한쪽 경사, 청록)
G('roof')
xa, xb, ya, yb = X0 - OV, X1 + OV, Y0 - OV, Y1 + OV
poly([(xa, yb, rz(xa)), (xb, yb, rz(xb)), (xb, yb, rz(xb) + RT), (xa, yb, rz(xa) + RT)], '#58949c', INK, 1.2)
poly([(xb, ya, rz(xb)), (xb, yb, rz(xb)), (xb, yb, rz(xb) + RT), (xb, ya, rz(xb) + RT)], '#407a85', INK, 1.2)
top = [(xa, ya, rz(xa) + RT), (xb, ya, rz(xb) + RT), (xb, yb, rz(xb) + RT), (xa, yb, rz(xa) + RT)]
poly(top, '#79b6bc', INK, 1.2, 'fill-opacity="0.5"' if GLASS else '')
i = .14
poly([(xa + i, ya + i, rz(xa + i) + RT), (xb - i, ya + i, rz(xb - i) + RT), (xb - i, yb - i, rz(xb - i) + RT), (xa + i, yb - i, rz(xa + i) + RT)], 'none', '#5e9aa2', .9)
for k in range(1, 6):                        # 줄 5개, 같은 간격
    y = ya + i + (yb - ya - 2 * i) * k / 6
    line([(xa + i, y, rz(xa + i) + RT), (xb - i, y, rz(xb - i) + RT)], '#b6d6d6', .9)

# 간판 (입구 위, 지붕 아래에 매달림)
G('sign')
sy0, sy1, sh = 3.8, 6.6, .5
sz1 = rz(X1 + .2); sz0 = sz1 - sh
box(X1 + .1, sy0, sz0, X1 + .2, sy1, sz1, '#75afb4', '#356c78', '#3e7f8d', 1)
xtext(X1 + .2, (sy0 + sy1) / 2, (sz0 + sz1) / 2, 'BUDDY MATCH', 9.5, 76)

# 게시판 (바닥판 앞 땅 위)
G('board')
BX, by0, by1 = SX + .7, -.35, 1.45
GL = ('#a6aeaa', '#6d7978', '#858f8c')
for ly in (by0 + .3, by1 - .42):
    box(BX - .06, ly, 0, BX + .06, ly + .12, 1.0, *GL, w=.9)
box(BX - .09, by0, .9, BX + .09, by1, 2.05, '#8d9997', '#566668', '#697a7b', 1.1)
fx = BX + .09
poly([(fx, by0 + .08, .98), (fx, by1 - .08, .98), (fx, by1 - .08, 1.97), (fx, by0 + .08, 1.97)], '#f4f1e6', '#81908d', .8)
poly([(fx, by0 + .16, 1.62), (fx, by1 - .16, 1.62), (fx, by1 - .16, 1.88), (fx, by0 + .16, 1.88)], '#438c9b', 'none', 0)
xtext(fx, (by0 + by1) / 2, 1.75, 'BOARD', 6.5, 28)
for (c0, c1), col in (((by0 + .22, by0 + .82), '#e4eff0'), ((by1 - .82, by1 - .22), '#f3e3bd')):
    poly([(fx, c0, 1.08), (fx, c1, 1.08), (fx, c1, 1.52), (fx, c0, 1.52)], col, '#adb6ae', .6)
    for k in range(3):
        z = 1.42 - .09 * k; line([(fx, c0 + .08, z), (fx, c1 - .08, z)], '#a0a8a2', .6)
    poly([(fx, c0 + .08, 1.13), (fx, c1 - .08, 1.13), (fx, c1 - .08, 1.2), (fx, c0 + .08, 1.2)], '#7aa5a0', 'none', 0)

out.append('</g>')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{VW}" height="{VH}" viewBox="0 0 {VW} {VH}">\n'
       f'<defs>{"".join(defs)}</defs>\n' + '\n'.join(out) + '\n</svg>\n')
open(sys.argv[1] if len(sys.argv) > 1 else 'buddy_station.svg', 'w').write(svg)
