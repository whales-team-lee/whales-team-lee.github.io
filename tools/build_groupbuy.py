#!/usr/bin/env python3
"""공동구매 샵(GROUP BUY) 건물 그림 — 맵 규격(2:1 디메트릭, 1m = 가로 32·세로 16·높이 40px)으로 코드로 그림 (2026-12-16)
디자인 원본: 원본보관/건물/group_buy_shop.svg (바닥선 22.3도라 맵과 안 맞아, 늘리지 않고 치수를 정해 새로 그림)
  python3 -I tools/build_groupbuy.py <출력.svg> [<광고판 덮개.svg>]
  덮개(2026-12-19 V89): 광고판 자리만 잘라 낸 그림 → m13/gbuy_front.svg. 맵 조각에는 옛 세로 판(1.4×1.9 m)이 그려져 있어서,
  맵을 다시 만들기 전까지 게임이 그 위에 이 덮개를 얹고 정사각형 판(1.4×1.4 m)에 공동구매 사진을 그림(index.html GBAD)
좌표: x → 화면 오른쪽 아래, y → 화면 왼쪽 아래, z 위. 원점 = 바닥판 뒤쪽 모서리. 그림 안 원점 픽셀 = (ORX, ORY)
바닥판 12×12m(아쿠아빌라와 같음), 건물 x 0.3~7.9, y 0.3~10.1. 문은 +y 면, 하역장 3칸은 +x 면
"""
import sys
ORX, ORY, VW, VH = 400, 250, 800, 650
INK = '#302F2C'; out = []
P = lambda x, y, z=0: (ORX + 32 * (x - y), ORY + 16 * (x + y) - 40 * z)
f = lambda pts: ' '.join('%.2f,%.2f' % p for p in pts)
def poly(pts, fill, st=INK, w=1.1, op=None, extra=''):
    out.append(f'<polygon points="{f([P(*p) for p in pts])}" fill="{fill}" stroke="{st}" stroke-width="{w}" stroke-linejoin="round"' + (f' opacity="{op}"' if op else '') + f' {extra}/>')
def line(pts, st=INK, w=.8): out.append(f'<polyline points="{f([P(*p) for p in pts])}" fill="none" stroke="{st}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
def box(x0, y0, z0, x1, y1, z1, top, left, right, w=1.1, st=INK):
    poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], left, st, w)    # +y 면 (화면 왼쪽)
    poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], right, st, w)   # +x 면 (화면 오른쪽)
    poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], top, st, w)
X0, X1, Y0, Y1 = .3, 7.9, .3, 10.1
MX, EZ, RZ, BZ = (X0 + X1) / 2, 4.55, 6.05, .22      # 용마루 x, 처마·용마루·기초 높이
fr = lambda x, z, d=0: (x, Y1 + d, z)               # 앞면(+y) 위의 점
sd = lambda y, z, d=0: (X1 + d, y, z)               # 옆면(+x) 위의 점
R = lambda F, a, b, c, d, fill, st=INK, w=1.1, op=None: poly([F(a, c), F(b, c), F(b, d), F(a, d)], fill, st, w, op)
gz = lambda x: RZ - (RZ - EZ) * abs(x - MX) / (MX - X0)

# 바닥판
box(0, 0, -.12, 12, 12, 0, '#dedbd1', '#b4b2a8', '#c5c2b8', 1.1, '#85847b')
for k in range(2, 12, 2): line([(k, 0, 0), (k, 12, 0)], '#c4c0b5', .8); line([(0, k, 0), (12, k, 0)], '#c4c0b5', .8)
poly([(X1, Y0 + .4), (X1 + .9, Y0 + 1.1), (X1 + .9, Y1 + .5), (X1, Y1 + .12)], '#8f8c82', 'none', 0, .35)
poly([(X0, Y1), (X1, Y1), (X1 + .3, Y1 + .45), (X0 + .4, Y1 + .45)], '#8f8c82', 'none', 0, .35)
# 기초
box(X0 - .12, Y0 - .12, 0, X1 + .12, Y1 + .12, BZ, '#909291', '#6a7072', '#5b6266')
# 벽 (골판)
poly([fr(X0, BZ), fr(X1, BZ), fr(X1, EZ), fr(MX, RZ), fr(X0, EZ)], '#8d9294')
poly([sd(Y0, BZ), sd(Y1, BZ), sd(Y1, EZ), sd(Y0, EZ)], '#757c7e')
LC = ['#949a9a', '#8b9293', '#8e9596', '#868e90']; RC = ['#7b8284', '#737a7c', '#777e80', '#6e7678']
n = 24
for i in range(n):
    a, b = X0 + (X1 - X0) * i / n, X0 + (X1 - X0) * (i + 1) / n
    poly([fr(a, BZ), fr(b, BZ), fr(b, gz(b)), fr(a, gz(a))], LC[i % 4], 'none', 0)
    if i: line([fr(a, BZ), fr(a, gz(a))], '#636a6d', .7); line([fr(a + .035, BZ), fr(a + .035, gz(a) - .03)], '#a6aaaa', .7)
n = 30
for i in range(n):
    a, b = Y0 + (Y1 - Y0) * i / n, Y0 + (Y1 - Y0) * (i + 1) / n
    poly([sd(a, BZ), sd(b, BZ), sd(b, EZ), sd(a, EZ)], RC[i % 4], 'none', 0)
    if i: line([sd(a, BZ), sd(a, EZ)], '#50575a', .7); line([sd(a - .035, BZ), sd(a - .035, EZ)], '#8d9495', .7)
poly([fr(X0, BZ), fr(X1, BZ), fr(X1, EZ), fr(MX, RZ), fr(X0, EZ)], 'none', INK, 1.4)
poly([sd(Y0, BZ), sd(Y1, BZ), sd(Y1, EZ), sd(Y0, EZ)], 'none', INK, 1.4)
# 앞면 간판
def mtx(F, a, c, side): px, py = P(*F(a, c)); return f'matrix(1 {-.5 if side else .5} 0 1 {px:.2f} {py:.2f})'
R(fr, .75, 7.45, 3.3, 4.12, '#23292b'); R(fr, .75, 7.45, 3.22, 3.32, '#e8a92c', INK, .6); R(fr, .86, 7.34, 3.4, 4.03, '#2f383b', '#475256', .8)
out.append(f'<g transform="{mtx(fr, MX, 3.52, 0)}"><text x="0" y="0" text-anchor="middle" font-family="Verdana, Arial, sans-serif" font-weight="900" font-size="24" textLength="172" lengthAdjust="spacingAndGlyphs" fill="#fff">GROUP BUY</text></g>')
# 광고판 2칸: 안쪽 면 1.4×1.4 m 정사각형 (공동구매 지침서 V01 8번, 2026-12-19). 사진은 게임이 안쪽 면에 그림
PANEL_X = ((.75, 2.35), (5.85, 7.45)); PANEL_Z = (.92, 2.52)      # 바깥 틀. 안쪽 면 = 틀에서 .1 m 안
OLD_Z = (.85, 2.95)                                                # 옛 세로 판 바깥 틀 (덮개가 가리는 자리)
for i, (a, b) in enumerate(PANEL_X):
    z0, z1 = PANEL_Z
    out.append(f'<g id="front-ad-panel-{i+1}">'); R(fr, a, b, z0, z1, '#2b3336'); R(fr, a + .1, b - .1, z0 + .1, z1 - .1, '#e6e5df', '#6d7577', .8)
    poly([fr(a + .1, z1 - .1), fr(a + .55, z1 - .1), fr(a + .1, z1 - .65)], '#f4f3ef', 'none', 0); out.append('</g>')
# 유리문
R(fr, 2.7, 5.5, .4, 3.08, '#2b3336', INK, 1.3); R(fr, 2.82, 5.38, .42, 2.96, '#aeb6b7', INK, .8)
for a, b in ((2.92, 4.05), (4.15, 5.28)):
    R(fr, a, b, .46, 2.86, '#3f6d86', INK, .9)
    poly([fr(a + .18, .5), fr(a + .42, .5), fr(a + .88, 2.82), fr(a + .64, 2.82)], '#8db6c8', 'none', 0, .75); poly([fr(a + .52, .5), fr(a + .6, .5), fr(a + 1.06, 2.82), fr(a + .98, 2.82)], '#8db6c8', 'none', 0, .6)
R(fr, 3.86, 3.93, 1.35, 1.95, '#f2f2ee', INK, .6); R(fr, 4.27, 4.34, 1.35, 1.95, '#f2f2ee', INK, .6)
# 계단 · 매트
out.append('<g id="entrance-steps">'); box(2.5, Y1 + .12, 0, 5.7, Y1 + .95, .2, '#b9bcba', '#8a8f90', '#767c7e'); box(2.5, Y1 + .12, .2, 5.7, Y1 + .55, .4, '#c6c9c6', '#959a9a', '#7d8385'); out.append('</g>')
out.append('<g id="welcome-mat">'); poly([(2.85, 11.05), (5.35, 11.05), (5.35, 11.85), (2.85, 11.85)], '#2f7a45'); poly([(2.95, 11.13), (5.25, 11.13), (5.25, 11.77), (2.95, 11.77)], 'none', '#8cc69a', .8)
px, py = P(4.1, 11.64); out.append(f'<text transform="matrix(1 .5 -1 .5 {px:.2f} {py:.2f})" text-anchor="middle" font-family="Verdana, Arial, sans-serif" font-weight="900" font-size="13.5" textLength="64" lengthAdjust="spacingAndGlyphs" fill="#eaf6ec">WELCOME</text></g>')
# 하역장 (앞쪽부터 1·2·3)
BH, BW = 2.75, 1.1
def bay(i, c):
    out.append(f'<g id="loading-bay-{i}">')
    R(sd, c - BW - .22, c + BW + .22, BZ, BH + .22, '#3b4346'); R(sd, c - BW, c + BW, BZ, BH, '#1d2325')
    if i < 3:
        lo = .95 if i == 1 else BZ; m = 12 if i == 2 else 9
        for k in range(m):
            a, b = lo + (BH - lo) * k / m, lo + (BH - lo) * (k + 1) / m
            R(sd, c - BW, c + BW, a, b, ['#7d949b', '#718890'][k % 2], '#475256', .7); line([sd(c - BW, b - .04), sd(c + BW, b - .04)], '#adbec1', .8)
        R(sd, c - .16, c + .16, lo + .06, lo + .16, '#2b3336', INK, .6)
    else:
        for k in range(2): R(sd, c - BW, c + BW, BH - .16 * (k + 1), BH - .16 * k, '#718890', '#475256', .7)
    for s0 in (c - BW - .22, c + BW):                       # 노랑·검정 안전 기둥
        R(sd, s0, s0 + .22, BZ, BH, '#f0b02f', INK, .8); z = BZ + .02
        while z < BH - .2:
            poly([sd(s0, z), sd(s0 + .11, z + .12), sd(s0 + .22, z), sd(s0 + .22, z + .12), sd(s0 + .11, z + .24), sd(s0, z + .12)], '#23292b', 'none', 0); z += .28
    box(X1, c - BW - .28, BH, X1 + .12, c + BW + .28, BH + .24, '#8f9798', '#687073', '#4e585c', .9)
    R(sd, c - .85, c + .85, 3.3, 3.9, '#d4d9d8', INK, 1); R(sd, c - .77, c - .04, 3.37, 3.83, '#6fb4cc', INK, .7); R(sd, c + .04, c + .77, 3.37, 3.83, '#6fb4cc', INK, .7)
    for q in (c - .62, c + .2): poly([sd(q, 3.39), sd(q + .16, 3.39), sd(q + .36, 3.81), sd(q + .2, 3.81)], '#c9e8f1', 'none', 0, .8)
    poly([(X1 + .12, c - BW, BZ), (X1 + 1.5, c - BW, 0), (X1 + 1.5, c + BW, 0), (X1 + .12, c + BW, BZ)], '#cdb994', INK, 1)
    poly([(X1 + .12, c + BW, BZ), (X1 + 1.5, c + BW, 0), (X1 + .12, c + BW, 0)], '#a8946f', INK, 1)
    out.append('</g>')
B3, B2, B1 = 2.1, 5.2, 8.3
bay(3, B3); bay(2, B2); bay(1, B1)
# 트럭 (하역장 3에서 나옴, 앞이 +x)
T0, T1 = B3 - .88, B3 + .88
ty = lambda x, z, d=0: (x, T1 + d, z); tx = lambda y, z, x=0: (x, y, z)
cd = [P(*sd(B3 - BW, BZ)), P(*sd(B3 + BW, BZ)), P(*sd(B3 + BW, BH - .32)), P(*sd(B3 - BW, BH - .32))]
out.append(f'<clipPath id="gb-door"><polygon points="{f(cd)}"/></clipPath><g clip-path="url(#gb-door)">'); box(6.2, T0, .5, X1 + .3, T1, 2.3, '#8b8f8f', '#9c9f9d', '#777', 1); out.append('</g><g id="truck">')
poly([(X1 + .2, T0 + .2), (11.35, T0 + .2), (11.35, T1 + .25), (X1 + .2, T1 + .25)], '#5f5c54', 'none', 0, .35)
def wheel(cx, r=.36):
    import math
    for rr, c, d in ((r, '#24282a', .02), (r * .55, '#aeb4b4', .03), (r * .2, '#4e585c', .04)):
        poly([ty(cx + rr * math.cos(t * math.pi / 12), .36 + rr * .8 * math.sin(t * math.pi / 12), d) for t in range(24)], c, INK, .9)
box(X1 + .02, T0 + .1, .3, 9.75, T1 - .04, .52, '#4e585c', '#394245', '#2f3739', .9)
box(X1 + .02, T0, .52, 9.62, T1, 2.3, '#d7d8d4', '#f1f0eb', '#c9cac6', 1.2)
R(ty, X1 + .04, 9.6, .72, .86, '#e8a92c', 'none', 0); R(ty, X1 + .04, 9.6, .58, .68, '#23292b', 'none', 0)
px, py = P(*ty(8.78, 1.38)); out.append(f'<text transform="matrix(1 .5 0 1 {px:.2f} {py:.2f})" text-anchor="middle" font-family="Verdana, Arial, sans-serif" font-weight="900" font-size="9.5" textLength="44" lengthAdjust="spacingAndGlyphs" fill="#23292b">WHALES</text>')
C = [(9.7, .36), (11.15, .36), (11.15, 1.08), (10.82, 1.95), (9.7, 1.95)]       # 운전석 옆모습 (x, z)
poly([ty(*p) for p in C], '#f1f0eb', INK, 1.2)
poly([(11.15, T0, .36), (11.15, T1, .36), (11.15, T1, 1.08), (11.15, T0, 1.08)], '#d4d5d0', INK, 1.2)
poly([(11.15, T0, 1.08), (11.15, T1, 1.08), (10.82, T1, 1.95), (10.82, T0, 1.95)], '#e2e2dd', INK, 1.2)
poly([(9.7, T0, 1.95), (10.82, T0, 1.95), (10.82, T1, 1.95), (9.7, T1, 1.95)], '#fbfaf6', INK, 1.2)
wx = lambda z: 11.15 - .33 * (z - 1.08) / .87
poly([(wx(1.16), T0 + .12, 1.16), (wx(1.16), T1 - .12, 1.16), (wx(1.84), T1 - .18, 1.84), (wx(1.84), T0 + .18, 1.84)], '#4f93b3', INK, 1)
poly([(wx(1.18), T0 + .75, 1.18), (wx(1.18), T0 + 1.0, 1.18), (wx(1.82), T0 + .7, 1.82), (wx(1.82), T0 + .45, 1.82)], '#b9dfec', 'none', 0, .8)
poly([ty(10.02, 1.2), ty(10.97, 1.2), ty(10.72, 1.82), ty(10.02, 1.82)], '#4f93b3', INK, 1); poly([ty(10.2, 1.22), ty(10.36, 1.22), ty(10.58, 1.8), ty(10.42, 1.8)], '#b9dfec', 'none', 0, .8)
line([ty(9.98, .5), ty(9.98, 1.88)], '#85898a', .8); R(ty, 10.1, 10.28, 1.04, 1.1, '#4e585c', INK, .5)
fx = lambda a, b, c, d, col, w=.8: poly([(11.16, a, c), (11.16, b, c), (11.16, b, d), (11.16, a, d)], col, INK, w)
fx(T0 + .42, T1 - .42, .66, .92, '#3b4346'); line([(11.16, T0 + .46, .79), (11.16, T1 - .46, .79)], '#85898a', .8)
fx(T0 + .08, T0 + .36, .68, .9, '#fdf3c4'); fx(T1 - .36, T1 - .08, .68, .9, '#fdf3c4')
box(11.1, T0 - .03, .3, 11.28, T1 + .03, .5, '#8f9798', '#687073', '#4e585c', .9); poly([(11.29, B3 - .22, .34), (11.29, B3 + .22, .34), (11.29, B3 + .22, .46), (11.29, B3 - .22, .46)], '#f4f3ef', INK, .5)
wheel(8.75); wheel(10.45); box(10.95, T1 + .08, 1.2, 11.05, T1 + .24, 1.62, '#394245', '#2b3336', '#23292b', .8); out.append('</g>')
# 상자 · 안전콘
def carton(x, y, z, a, b, h):
    box(x, y, z, x + a, y + b, z + h, '#d9ae7a', '#c4925c', '#b07f4b', 1)
    poly([(x + a * .42, y, z + h), (x + a * .58, y, z + h), (x + a * .58, y + b, z + h), (x + a * .42, y + b, z + h)], '#eacb9e', INK, .5); poly([(x + a * .42, y + b, z + h), (x + a * .58, y + b, z + h), (x + a * .58, y + b, z + h * .7), (x + a * .42, y + b, z + h * .7)], '#eacb9e', INK, .5)
    poly([(x + a, y + b * .55, z + h * .3), (x + a, y + b * .85, z + h * .3), (x + a, y + b * .85, z + h * .55), (x + a, y + b * .55, z + h * .55)], '#f1ede2', INK, .4)
out.append('<g id="cartons">'); box(9.75, 5.35, 0, 11.15, 6.75, .1, '#a98457', '#8a6a44', '#775a39', .9)
carton(9.83, 5.43, .1, .6, .6, .55); carton(10.47, 5.43, .1, .6, .6, .55); carton(9.83, 6.07, .1, .6, .6, .55); carton(10.47, 6.07, .1, .6, .6, .55)
carton(9.95, 5.6, .65, .68, .68, .5); carton(10.1, 5.75, 1.15, .52, .52, .4); carton(10.3, 7.35, 0, .72, .72, .52); out.append('</g>')
def cone(x, y):
    import math
    box(x - .22, y - .22, 0, x + .22, y + .22, .07, '#3b4346', '#2b3336', '#23292b', .8); cx, cy = P(x, y, .07)
    out.append(f'<path d="M{cx-9:.1f},{cy:.1f} L{cx-2:.1f},{cy-29:.1f} Q{cx:.1f},{cy-31:.1f} {cx+2:.1f},{cy-29:.1f} L{cx+9:.1f},{cy:.1f} Q{cx:.1f},{cy+6:.1f} {cx-9:.1f},{cy:.1f}Z" fill="#e8622c" stroke="{INK}" stroke-width="1"/><path d="M{cx-6.6:.1f},{cy-10:.1f} Q{cx:.1f},{cy-6:.1f} {cx+6.6:.1f},{cy-10:.1f} L{cx+4.9:.1f},{cy-17:.1f} Q{cx:.1f},{cy-14:.1f} {cx-4.9:.1f},{cy-17:.1f}Z" fill="#f7f5ef"/>')
cone(11.5, 3.9)
# 지붕
O, ZO = .32, .1; a0, a1, b0, b1 = X0 - O, X1 + O, Y0 - O, Y1 + O
rz = lambda x: RZ + ZO - (RZ - EZ) * abs(x - MX) / (MX - X0); TH = .2
poly([(a0, b0, rz(a0)), (MX, b0, rz(MX)), (MX, b1, rz(MX)), (a0, b1, rz(a0))], '#5c6467', INK, 1.4)
poly([(MX, b0, rz(MX)), (a1, b0, rz(a1)), (a1, b1, rz(a1)), (MX, b1, rz(MX))], '#4c5457', INK, 1.4)
n = 34
for i in range(1, n):
    y = b0 + (b1 - b0) * i / n
    for (u, v), c1, c2 in (((a0, MX), '#454d50', '#737b7d'), ((MX, a1), '#363e41', '#626a6d')):
        line([(u, y, rz(u)), (v, y, rz(v))], c1, .8); line([(u, y - .04, rz(u)), (v, y - .04, rz(v))], c2, .7)
def sky(xa, xb, ya, yb):
    q = lambda e: [(xa + e, ya + e, rz(xa + e)), (xb - e, ya + e, rz(xb - e)), (xb - e, yb - e, rz(xb - e)), (xa + e, yb - e, rz(xa + e))]
    poly(q(0), '#39474c', INK, 1.1); poly(q(.12), '#7cc6dc', INK, .8); m = (ya + yb) / 2
    line([(xa + .12, m, rz(xa + .12)), (xb - .12, m, rz(xb - .12))], INK, 1)
    poly([(xa + .12, ya + .25, rz(xa + .12)), (xa + .12, ya + .5, rz(xa + .12)), (xb - .12, ya + .38, rz(xb - .12)), (xb - .12, ya + .2, rz(xb - .12))], '#c9ebf4', 'none', 0, .7)
for y in (1.9, 6.7): sky(1.35, 2.85, y, y + 1.5); sky(5.35, 6.85, y, y + 1.5)
RED, RED2 = '#a83a3c', '#8c2c30'
poly([(a1, b0, rz(a1)), (a1, b1, rz(a1)), (a1, b1, rz(a1) - TH), (a1, b0, rz(a1) - TH)], RED2, INK, 1.2)                 # 옆 처마
poly([(a0, b1, rz(a0)), (MX, b1, rz(MX)), (a1, b1, rz(a1)), (a1, b1, rz(a1) - TH), (MX, b1, rz(MX) - TH), (a0, b1, rz(a0) - TH)], RED, INK, 1.2)   # 앞 박공
w = .13
poly([(a0, b0, rz(a0)), (a0 + w, b0, rz(a0 + w)), (a0 + w, b1, rz(a0 + w)), (a0, b1, rz(a0))], '#b94a4a', INK, .8)
poly([(a1 - w, b0, rz(a1 - w)), (a1, b0, rz(a1)), (a1, b1, rz(a1)), (a1 - w, b1, rz(a1 - w))], '#b94a4a', INK, .8)
for y, yy in ((b0, b0 + w), (b1 - w, b1)): poly([(a0, y, rz(a0)), (MX, y, rz(MX)), (a1, y, rz(a1)), (a1, yy, rz(a1)), (MX, yy, rz(MX)), (a0, yy, rz(a0))], '#b94a4a', INK, .8)
line([(MX, b0, rz(MX)), (MX, b1, rz(MX))], INK, 1.3)
open(sys.argv[1], 'w', encoding='utf-8').write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{VW}" height="{VH}" viewBox="0 0 {VW} {VH}"><g id="groupbuy">' + '\n'.join(out) + '</g></svg>')
print('그림', sys.argv[1], len(out))
if len(sys.argv) > 2:      # 광고판 덮개: 옛 판 자리(+.04 m)만 남긴 같은 그림
    cl = ''.join(f'<polygon points="{f([P(*fr(a - .04, z)) for z in (OLD_Z[0] - .04,)] + [P(*fr(b + .04, OLD_Z[0] - .04)), P(*fr(b + .04, OLD_Z[1] + .04)), P(*fr(a - .04, OLD_Z[1] + .04))])}"/>' for a, b in PANEL_X)
    open(sys.argv[2], 'w', encoding='utf-8').write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{VW}" height="{VH}" viewBox="0 0 {VW} {VH}"><defs><clipPath id="gbad">{cl}</clipPath></defs><g clip-path="url(#gbad)">' + '\n'.join(out) + '</g></svg>')
    # 게임이 사진을 그리는 안쪽 면: 그림 안 픽셀 (왼쪽 위 점 · 가로 1 m · 세로 1 m 벡터는 32,16 / 0,40)
    print('덮개', sys.argv[2], [[round(v, 2) for v in P(*fr(a + .1, PANEL_Z[1] - .1))] for a, b in PANEL_X], 'size', round(PANEL_Z[1] - PANEL_Z[0] - .2, 2))
