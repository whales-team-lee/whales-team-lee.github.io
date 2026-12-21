# -*- coding: utf-8 -*-
"""보트 그림 (2026-12-22, 배 타고 이동). 맵에 그려져 있던 파랑·주황 보트를 떼어 따로 그린다.
  build_boat.py svg <V1.3 보트 svg 폴더> <맵 svg(clean)> <작업 폴더>   → 조각 svg + 맵 바닥(보트 있음/없음) html
  (Chrome으로 작업 폴더의 *.html을 2배로 찍는다: 아래 shots.txt 한 줄에 하나씩 '파일 폭 높이')
  build_boat.py pack <작업 폴더>                                      → m13/boat/*.webp, 맵 조각 m13/tiles/ 에서 보트 지우기
조각: 색_n(뒷모습: 바다로 나갈 때)·색_s(앞모습: 돌아올 때) × low(배 몸)·post(앞쪽 기둥) / roof(지붕, 글씨 때문에 방향마다 따로).
게임이 low → 탄 사람 → post → roof 순서로 그린다. 왼쪽을 보는 배는 low·post를 좌우로 뒤집고 roof만 _nl·_sl.
모든 그림은 배 가운데(물 높이)가 (200, 200)인 400×320 칸의 2배. 맵을 처음부터 다시 만들면 pack을 다시 돌릴 것."""
import sys, re, os, math
from pathlib import Path
CW, CH, OX, OY = 400, 320, 200, 200
INK = '#000000'
COL = {'blue': ('#368CCB', '#246BA0'), 'orange': ('#F2994A', '#C97632')}
REG = (2740, 2350, 660, 460)          # 맵에서 보트가 있던 자리 (1배 px)
H = [(-4,-1.32),(-3.85,-1.5),(1.8,-1.5),(2.5,-1.4),(3.1,-1.12),(3.55,-.77),(3.85,-.4),(4,0),(3.85,.4),(3.55,.77),(3.1,1.12),(2.5,1.4),(1.8,1.5),(-3.85,1.5),(-4,1.32)]

# ---- 앞모습 (뱃머리가 왼쪽 아래). u 앞뒤·v 좌우·z 높이(m), 원본 boat_modern_generator.py와 같은 치수
def pj(u, v, z=0): return (-32*(v+u), -16*(v-u)-40*z)
def pts(P): return ' '.join('%.2f,%.2f' % pj(*p) for p in P)
def poly(P, f, sw=1.2, st=INK): return f'<polygon points="{pts(P)}" fill="{f}" stroke="{st if sw else "none"}" stroke-width="{sw}"/>'
def line(P, c, sw): return f'<polyline points="{pts(P)}" fill="none" stroke="{c}" stroke-width="{sw}"/>'
def box(u0, u1, v0, v1, z0, z1, top, front, side, sw=1.2):   # 보이는 면: 뱃머리 쪽(u1)과 왼쪽 옆(v0)
    return poly([(u1,v0,z0),(u1,v1,z0),(u1,v1,z1),(u1,v0,z1)], front, sw) + poly([(u0,v0,z0),(u1,v0,z0),(u1,v0,z1),(u0,v0,z1)], side, sw) + poly([(u0,v0,z1),(u1,v0,z1),(u1,v1,z1),(u0,v1,z1)], top, sw)
def cyl(u, v, z0, z1, r):
    x, y = pj(u, v, z0); X, Y = pj(u, v, z1); a, b = 45.254*r, 22.627*r
    return f'<path d="M{x-a:.2f},{y:.2f} L{X-a:.2f},{Y:.2f} A{a:.2f},{b:.2f} 0 0 1 {X+a:.2f},{Y:.2f} L{x+a:.2f},{y:.2f} A{a:.2f},{b:.2f} 0 0 1 {x-a:.2f},{y:.2f} Z" fill="#B2BCC3" stroke="{INK}" stroke-width="1.1"/>'
def smooth(P, n=8):                    # 뱃머리를 둥글게 (모서리 점은 그대로)
    out = []; L = len(P)
    for i in range(L):
        p0, p1, p2, p3 = P[i-1], P[i], P[(i+1) % L], P[(i+2) % L]
        if 3 <= i <= 10:
            for k in range(n):
                t = k/n; out.append(tuple(.5*(2*p1[j]+(p2[j]-p0[j])*t+(2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t*t+(3*p1[j]-p0[j]-3*p2[j]+p3[j])*t**3) for j in (0, 1)))
        else: out.append(p1)
    return out
def south(c, d):
    S = smooth(H); N = len(S); low = ''
    low += box(-4.36, -3.92, -.33, .33, .05, .8, '#55585D', '#26282B', '#383A3E', 1.5) + box(-4.40, -3.94, -.37, .37, .8, 1.02, '#515359', '#292A2C', '#383A3E', 1.4)
    low += f'<polygon points="{pts([(u*.91, v*.91, 0) for u, v in S])}" fill="#C8CBC7" stroke="{INK}" stroke-width="1.8"/>'
    for z0, s0, z1, s1, f in ((0,.91,.13,.94,'#C8CBC7'), (.13,.94,.24,.955,c), (.24,.955,.62,1,None)):
        for i in sorted(range(N), key=lambda i: S[i][0]-S[i][1]):
            a, b = S[i], S[(i+1) % N]; g = f or ('#FFFFFF' if b[0]-a[0] < 0 else '#E3E6E8')
            low += poly([(a[0]*s0,a[1]*s0,z0),(b[0]*s0,b[1]*s0,z0),(b[0]*s1,b[1]*s1,z1),(a[0]*s1,a[1]*s1,z1)], g, .4, g)
    low += line([(u*.91, v*.91, 0) for u, v in S if u-v > 2.4 or v < -1.2], INK, 1.6)
    low += poly([(u, v, .62) for u, v in S], '#FFFFFF', 1.8) + poly([(u*.94, v*.83, .61) for u, v in S], '#E7C9A0', 1.1)
    for v in (-.75, -.38, 0, .38, .75): low += line([(-3.7, v, .615), (2.45, v, .615)], '#C4A77D', .65)
    for u in (-2.8, 1.65): low += cyl(u, 1.12, .62, 2.65, .065)
    for v0, v1 in ((.64, 1.17), (-1.17, -.64)):
        low += box(-2.98, 1.6, v0, v1, .62, .96, '#F3F1E9', '#C8CBC7', '#DDDAD2')
        b0, b1 = (v1-.12, v1) if v0 > 0 else (v0, v0+.12)
        low += box(-2.98, 1.6, b0, b1, .96, 1.04, '#F7F4EE', '#D8D4CA', '#E3DFD7')
        for u in (-1.48, .02): low += line([(u, v0, .965), (u, v1, .965)], '#C5C0B8', .75)
    low += box(1.95, 2.65, -.42, .42, .62, 1.42, '#F5F3EE', '#D8D7D0', '#C8CBC7', 1.4)
    low += poly([(2.05,-.31,1.425),(2.43,-.31,1.425),(2.43,.31,1.425),(2.05,.31,1.425)], '#414A50', .8)
    post = ''.join(cyl(u, -1.12, .62, 2.65, .065) for u in (1.65, -2.8))
    R = []
    for a, b, st in ((2.02-.23, 1.2, 0), (-2.87, 1.2, 90), (-2.87, -1.2, 180), (1.79, -1.2, 270)):
        R += [(a+.23*math.cos(math.radians(st+i*11.25)), b+.23*math.sin(math.radians(st+i*11.25))) for i in range(9)]
    roof = poly([(u, v, 2.65) for u, v in R], d, 1.5)
    for i in range(len(R)):
        a, b = R[i], R[(i+1) % len(R)]; roof += poly([(a[0],a[1],2.65),(b[0],b[1],2.65),(b[0],b[1],2.77),(a[0],a[1],2.77)], d, .4, d)
    return low, post, roof + poly([(u, v, 2.77) for u, v in R], c, 1.8), pj(-.54, 0, 2.77)
def word(x, y, left):                  # 지붕 글씨: 늘 바로 읽히게
    m = '1 0.5 -1 0.5' if left else '1 -0.5 1 0.5'
    return f'<text text-anchor="middle" dominant-baseline="central" transform="translate({x:.2f} {y:.2f}) matrix({m} 0 0)" font-family="Arial Black, Arial, Helvetica, sans-serif" font-weight="900" font-size="25" letter-spacing="1.5" fill="#FFFFFF" stroke="#0B2A44" stroke-width="3" paint-order="stroke" stroke-linejoin="round">FREEDIVE</text>'

def group(s, gid):
    i = s.index(f'<g id="{gid}"'); d = 0
    for m in re.finditer(r'<g\b[^>]*?(/?)>|</g>', s[i:]):
        d += -1 if m.group(0) == '</g>' else (0 if m.group(1) else 1)
        if d == 0: return i, i+m.end()
def wrap(b, w=CW, h=CH, x=-OX, y=-OY): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w}" height="{h}" stroke-linecap="round" stroke-linejoin="round">{b}</svg>'
def shadow(mirror, north):             # 물 위 그림자: 배 바닥 모양을 맵과 같은 만큼(오른쪽 아래) 밀어 놓음
    P = [((32*(v+u), 16*(v-u)) if north else pj(u, v)) for u, v in smooth(H)]
    if mirror: P = [(-x, y) for x, y in P]
    return '<polygon points="%s" fill="#29402D" opacity=".32"/>' % ' '.join('%.2f,%.2f' % (x+14, y+13) for x, y in P)

def svg(src, mapsvg, out):
    out = Path(out); shots = []
    def put(name, body): (out/(name+'.html')).write_text('<!DOCTYPE html><meta charset="utf-8"><body style="margin:0;background:transparent">'+wrap(body), encoding='utf-8'); shots.append(f'{name} {CW} {CH}')
    for c in COL:
        s = (Path(src)/f'boat_{c}_v004.svg').read_text(encoding='utf-8'); g = lambda n: (lambda r: s[r[0]:r[1]])(group(s, c+'-'+n))
        put(c+'_n_low', g('hull')+g('outboard')+g('rear_posts')+g('interior')); put(c+'_n_post', g('front_posts'))
        roof = g('canopy'); ctr = (32*-.54, 16*.54-40*2.77)
        put(c+'_n_roof', roof+word(*ctr, False)); put(c+'_nl_roof', f'<g transform="scale(-1 1)">{roof}</g>'+word(-ctr[0], ctr[1], True))
        low, post, roof, ctr = south(*COL[c])
        put(c+'_s_low', low); put(c+'_s_post', post); put(c+'_s_roof', roof+word(*ctr, False)); put(c+'_sl_roof', f'<g transform="scale(-1 1)">{roof}</g>'+word(-ctr[0], ctr[1], True))
    for n in 'ns':
        put(f'sh_{n}', shadow(False, n == 'n')); put(f'sh_{n}l', shadow(True, n == 'n'))
    m = Path(mapsvg).read_text(encoding='utf-8'); x, y, w, h = REG
    a = re.sub(r'(<svg[^>]*?) width="4104" height="6408" viewBox="0 0 4104 6408"', rf'\1 width="{w}" height="{h}" viewBox="{x} {y} {w} {h}"', m, count=1); assert a != m
    b = a
    for gid in ('boat-blue', 'boat-orange', 'boat-water-shadows'):
        i, j = group(b, gid); b = b[:i]+b[j:]
    (out/'map_with.svg').write_text(a, encoding='utf-8'); (out/'map_none.svg').write_text(b, encoding='utf-8')
    shots += [f'map_with.svg {w} {h}', f'map_none.svg {w} {h}']; (out/'shots.txt').write_text('\n'.join(shots)+'\n')

def pack(d):
    from PIL import Image, ImageFilter
    import numpy as np
    d = Path(d); dst = Path('m13/boat'); dst.mkdir(exist_ok=True)
    for l in (d/'shots.txt').read_text().split('\n'):
        if l and not l.startswith('map'):
            n = l.split()[0]; Image.open(d/(n+'.png')).convert('RGBA').save(dst/(n+'.webp'), quality=92, method=6)
    A, B = (np.asarray(Image.open(d/f'map_{k}.svg.png').convert('RGB')).astype(int) for k in ('with', 'none'))
    mask = Image.fromarray(((abs(A-B).sum(2) > 0)*255).astype('uint8')).filter(ImageFilter.MaxFilter(5)); x, y, w, h = REG; B = Image.fromarray(B.astype('uint8'))
    for r in range(y//512, (y+h-1)//512+1):
        for c in range(x//512, (x+w-1)//512+1):
            p = f'm13/tiles/{r}_{c}.webp'; t = Image.open(p).convert('RGB'); q = Image.new('L', t.size, 0); n = Image.new('RGB', t.size)
            o = (2*(x-c*512), 2*(y-r*512)); q.paste(mask, o); n.paste(B, o)
            T, N, M = np.asarray(t).astype(int), np.asarray(n).astype(int), np.asarray(q) > 0
            if not M.any(): continue
            w_ = Image.new('RGB', t.size); w_.paste(Image.fromarray(A.astype('uint8')), o); print(p, '지운 px', M.sum(), '| 옛 조각과 맵 그림 차이(같은 자리)', round(abs(T-np.asarray(w_))[M].mean(), 2))
            t.paste(n, (0, 0), q); t.save(p, quality=90, method=6)
if __name__ == '__main__':
    {'svg': svg, 'pack': pack}[sys.argv[1]](*sys.argv[2:])
