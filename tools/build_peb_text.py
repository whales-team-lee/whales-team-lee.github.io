#!/usr/bin/env python3
"""해변 조약돌 글자 (2026-12-25 사용자): 기본값 = WHALES ('조약돌 처음 배치로'), 지금 놓아 둘 글자 = SH ♥ HJ (하트는 조개껍질).

돌 127개는 그대로 두고 자리만 정한다. 원래 자리는 태그 v179의 walk.json에서 읽으므로 여러 번 돌려도 결과가 같다.
  1) m13/walk.json의 pebbles 자리만 바꿈 (WHALES) → index.html의 walk.json?v= 번호를 올릴 것
  2) docs/supabase_peb_shhj.sql 을 만듦 (SH ♥ HJ, Supabase에서 실행)
실행: python3 -I tools/build_peb_text.py
"""
import json, math, os, random, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WALK = os.path.join(ROOT, 'm13', 'walk.json')
SQL = os.path.join(ROOT, 'docs', 'supabase_peb_shhj.sql')

# 크기는 맵 px(휴대폰에서는 0.75배로 보임). 옛 '12.25'와 달리 줄을 기울이지 않음(읽기 쉽게)
CENTER = (157.7, 176.0)
JIT = 2.2
SIZE = {   # 글자 높이, 폭, 사이, 돌 간격, 폭이 다른 글자
    'WHALES': (140.0, 68.0, 42.0, 28.0, {'W': 122.0, 'A': 92.0}),
    'SH♥HJ': (118.0, 56.0, 33.0, 24.5, {'♥': 78.0, 'J': 62.0}),   # 360px 휴대폰 한 화면에 들어오게
}
GLYPH = {   # 0~1 상자 안 획 (위 0, 아래 1)
    'W': [[(0, 0), (.25, 1), (.5, .3), (.75, 1), (1, 0)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .64), (.78, .64)]],
    'L': [[(0, 0), (0, 1), (1, 1)]],
    'E': [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.85, .5)]],
    'S': [[(1, .14), (.78, .01), (.5, 0), (.2, .02), (0, .16), (.02, .34), (.25, .46), (.75, .55), (.98, .68), (1, .85), (.8, .98), (.5, 1), (.2, .98), (0, .86)]],
    'J': [[(1, 0), (1, .78), (.86, .96), (.6, 1), (.34, .9)]],
}
HEART = []
for i in range(61):
    t = math.pi + math.pi * 2 * i / 60   # 아래 꼭짓점부터
    HEART.append(((16 * math.sin(t) ** 3 + 16) / 32, (12 - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))) / 29))
SHELL_STEP = 17.0

s2g = lambda px, py: ((px / 16 + py / 8) / 2, (py / 8 - px / 16) / 2)      # 화면 px → 게임 칸
g2s = lambda x, y: ((x - y) * 16, (x + y) * 8)


def walk_line(pts, step):
    seg = [(a, b, math.dist(a, b)) for a, b in zip(pts, pts[1:])]
    tot = sum(s[2] for s in seg)
    n = max(1, round(tot / step))
    out = []
    for k in range(n + 1):
        d = tot * k / n
        for a, b, l in seg:
            if d <= l or (a, b, l) == seg[-1]:
                t = min(1, d / l) if l else 0
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                break
            d -= l
    return out


def layout(txt):
    """글자마다 돌 자리(화면 px)와 하트 조개 자리"""
    rnd = random.Random('peb-' + txt)
    H, W, GAP, STEP, wide = SIZE[txt]
    wid = [wide.get(c, W) for c in txt]
    tot = sum(wid) + GAP * (len(txt) - 1)
    cx, cy = g2s(*CENTER)
    x0, y0 = cx - tot / 2, cy - H / 2
    st, sh, u = [], [], 0.0
    for c, w in zip(txt, wid):
        at = lambda q: (x0 + u + q[0] * w, y0 + q[1] * H)
        if c == '♥':
            m = 14   # 하트는 글자보다 조금 낮게
            hp = [(x0 + u + a * w, y0 + m + b * (H - 2 * m)) for a, b in HEART]
            sh += walk_line(hp, SHELL_STEP)[:-1]
        else:
            for stroke in GLYPH[c]:
                pts = [at(p) for p in stroke]
                L = walk_line(pts, STEP) if c in 'SJ' else [q for a, b in zip(pts, pts[1:]) for q in walk_line([a, b], STEP)]   # 각진 글자는 모서리마다 돌 하나
                for q in L:
                    if any(math.dist(q, p) < STEP * .66 for p in st):   # 획이 만나는 곳은 겹쳐 놓지 않음
                        continue
                    st.append((q[0] + rnd.uniform(-JIT, JIT), q[1] + rnd.uniform(-JIT, JIT) * .7))
        u += w + GAP
    return st, sh


def free(q, busy, gap=34):
    """글자와 겹치는 돌·조개는 가장 가까운 빈 모래로"""
    if all(math.dist(q, b) >= gap for b in busy):
        return q
    for r in range(8, 400, 8):
        for k in range(24):
            c = (q[0] + math.cos(k * math.pi / 12) * r, q[1] + math.sin(k * math.pi / 12) * r)
            if all(math.dist(c, b) >= gap for b in busy):
                return c
    raise SystemExit('빈 자리 없음')


base = json.loads(subprocess.run(['git', '-C', ROOT, 'show', 'v179:m13/walk.json'], capture_output=True, check=True).stdout)['pebbles']
org = {q[0]: g2s(q[2], q[3]) for q in base}
C = g2s(*CENTER)
near = lambda ids: sorted(ids, key=lambda i: math.dist(org[i], C))
dates = [q[0] for q in base if q[0][0] == 'd']
loose = near([q[0] for q in base if q[0][0] == '1'])
shells = near([q[0] for q in base if q[0][0] == 's'])


def place(txt):
    st, sh = layout(txt)
    ids = (dates + loose)[:len(st)]
    assert len(ids) == len(st) and len(sh) <= len(shells), (txt, len(st), len(sh))
    assert len(st) >= len(dates), (txt, len(st), '글자 돌이 남음')
    pos = dict(zip(ids, st))
    pos.update(zip(shells, sh))
    busy = st + sh
    for i in org:
        if i not in pos:
            pos[i] = free(org[i], busy)
            busy = busy + [pos[i]]
    print(txt, '조약돌', len(st), '조개', len(sh), '폭', round(max(p[0] for p in st) - min(p[0] for p in st) + 22), 'px')
    return pos


r2 = lambda q: [round(v, 2) for v in s2g(*q)]
main, now = place('WHALES'), place('SH♥HJ')

w = json.load(open(WALK, encoding='utf-8'))
grid = w['grid']


def inside(poly, x, y):
    c, j = False, len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


for nm, L in (('WHALES', main), ('SH♥HJ', now)):
    for i, q in L.items():
        x, y = r2(q)
        if not inside(w['trash']['poly'], x, y) or grid[int(y - w['origin'][1])][int(x - w['origin'][0])] != '0':
            raise SystemExit(f'!! 모래 밖: {nm} {i} {x} {y}')

for q in w['pebbles']:
    if math.dist(main[q[0]], org[q[0]]) > .01:
        q[2], q[3] = r2(main[q[0]])
    else:
        q[2], q[3] = next(b[2:4] for b in base if b[0] == q[0])
raw = open(WALK, encoding='utf-8').read()
sep = (', ', ': ') if '", "' in raw[:3000] or ', ' in raw[:200] else (',', ':')
open(WALK, 'w', encoding='utf-8').write(json.dumps(w, ensure_ascii=False, separators=sep) + ('\n' if raw.endswith('\n') else ''))

rows = ',\n  '.join(f"('{i}',{r2(now[i])[0]},{r2(now[i])[1]})" for i in org)
open(SQL, 'w', encoding='utf-8').write(f"""-- 해변 조약돌을 'SH ♥ HJ'로 놓기 (2026-12-25 사용자). tools/build_peb_text.py가 만든 파일 — 직접 고치지 않는다.
-- 실행하면 돌 127개가 모두 이 자리로 가고, 회원이 옮겨 둔 자리는 사라진다. 흐트러졌을 때 다시 실행하면 된다.
-- 기본값 WHALES로 되돌리기는 게임 ☰ 운영자 칸 '조약돌 처음 배치로'.
select public.peb_lock(true);
update public.peb_pos p set x = q.x, y = q.y, holder = null, held_at = null, v = nextval('public.peb_seq') from (values
  {rows}
) q(id, x, y) where p.id = q.id;
""")
print('쓴 파일', os.path.relpath(WALK, ROOT), os.path.relpath(SQL, ROOT))
