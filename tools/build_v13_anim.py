#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""움직이는 건물(오락실·아쿠아빌라) 동작 층 만들기 (2026-12-09)

건물 SVG 안의 SMIL 동작(animate·animateTransform)을 게임에서 돌릴 수 있게 나눈다.
- 바탕 맵(clean.svg): 움직이는 부분('동작 묶음')을 뺀 정지 그림 → 지금처럼 맵 조각·가림 그림을 만든다
- 동작 묶음마다 그림(프레임 시트) + 게임에서 계산할 움직임(이동·회전·투명도·프레임 번호)
- 동작 묶음 위를 덮어야 하는 나중 그림(문서 순서상 뒤)은 그 묶음이 지나는 자리만 잘라 '덮개' 그림으로 만든다
게임은 건물 가림 그림을 그린 바로 뒤에 [묶음 → 덮개 → 묶음 → 덮개 …] 순서로 그린다 (index.html drawAnimBld).

사용 (S = 작업 폴더, 미리보기 서버 site/ → out/ 저장)
 1) python3 -I tools/build_v13_anim.py split  S/site/clean_full.svg S/site/clean.svg S/site/anim
    → clean.svg(바탕), anim/*.svg(1차: 겹친 프레임·가림틀·덮개), anim/jobs1.json, anim/state.json
 2) 브라우저 http://localhost:8131/anim_bake.html?j=anim/jobs1.json  (tools/anim_bake.html 을 site/ 에 복사, 제목이 done 이 될 때까지) → out/an_*.png
 3) PYTHONPATH=S/pylib python3 tools/build_v13_anim.py sheets S/site/anim S/out S/site/clean_full.svg → anim/*_sheet.svg, anim/jobs2.json
 4) 브라우저 anim_bake.html?j=anim/jobs2.json
 5) PYTHONPATH=S/pylib python3 tools/build_v13_anim.py pack S/site/anim S/out m13  → m13/anim/*.webp, m13/anim.json
"""
import sys, os, re, json, math, copy
import xml.etree.ElementTree as ET

SVGNS = 'http://www.w3.org/2000/svg'
XLNS = 'http://www.w3.org/1999/xlink'
ET.register_namespace('', SVGNS)
ET.register_namespace('xlink', XLNS)
Q = lambda t: '{%s}%s' % (SVGNS, t)
HREF = '{%s}href' % XLNS

# 건물: 맵 SVG 묶음 id, 그림 범위(건물 SVG 좌표, 여유 포함)
BLDS = [('placed-arcade', (-20, -20, 670, 670)),
        ('placed-aquavilla', (-20, -130, 920, 840))]
DRAW = {'path', 'polygon', 'polyline', 'rect', 'circle', 'ellipse', 'line', 'use', 'text', 'image'}
NONRENDER = {'defs', 'clipPath', 'mask', 'symbol', 'pattern', 'linearGradient', 'radialGradient', 'filter', 'marker', 'title', 'desc'}
RUNTIME = {'opacity', 'visibility', 'translate', 'rotate'}


def tag(e):
    return e.tag.split('}')[-1]


def is_anim(e):
    return tag(e) in ('animate', 'animateTransform', 'set')


def span(s, j):
    d = 0
    for m in re.finditer(r'<(/?)g\b[^>]*?(/?)>', s[j:]):
        if m.group(1):
            d -= 1
            if d == 0:
                return j + m.end()
        elif not m.group(2):
            d += 1


# ---------- 변환 행렬 ----------
def mmul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def parse_tf(s):
    m_ = [1, 0, 0, 1, 0, 0]
    for name, args in re.findall(r'(\w+)\s*\(([^)]*)\)', s or ''):
        v = [float(x) for x in re.split(r'[\s,]+', args.strip()) if x]
        if name == 'translate':
            t = [1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0]
        elif name == 'scale':
            t = [v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0]
        elif name == 'matrix':
            t = v
        elif name == 'rotate':
            a = math.radians(v[0]); c, s_ = math.cos(a), math.sin(a)
            t = [c, s_, -s_, c, 0, 0]
            if len(v) == 3:
                t = mmul(mmul([1, 0, 0, 1, v[1], v[2]], t), [1, 0, 0, 1, -v[1], -v[2]])
        elif name in ('skewX', 'skewY'):
            k = math.tan(math.radians(v[0]))
            t = [1, 0, k, 1, 0, 0] if name == 'skewX' else [1, k, 0, 1, 0, 0]
        else:
            raise ValueError(name)
        m_ = mmul(m_, t)
    return m_


# ---------- SMIL 값 계산 (index.html animVal 과 같은 규칙) ----------
def secs(s, d=0.0):
    if s is None:
        return d
    s = s.strip()
    if s.endswith('ms'):
        return float(s[:-2]) / 1000
    if s.endswith('s'):
        return float(s[:-1])
    return float(s)


def anim_spec(a):
    vals = [v.strip() for v in a.get('values', '').split(';')]
    while vals and vals[-1] == '':
        vals.pop()
    if not vals:
        vals = [a.get('from', ''), a.get('to', '')]
    name = a.get('attributeName')
    mode = a.get('calcMode') or ('discrete' if name in ('visibility', 'xlink:href', 'href') else 'linear')
    n = len(vals)
    if a.get('keyTimes'):
        kt = [float(x) for x in a.get('keyTimes').split(';') if x.strip() != '']
    elif mode == 'discrete':
        kt = [i / n for i in range(n)]
    else:
        kt = [i / (n - 1) for i in range(n)] if n > 1 else [0]
    ks = []
    if mode == 'spline':
        ks = [[float(x) for x in re.split(r'[\s,]+', k.strip())] for k in a.get('keySplines').split(';') if k.strip()]
    return {'name': name, 'type': a.get('type'), 'vals': vals, 'mode': mode, 'kt': kt, 'ks': ks,
            'dur': secs(a.get('dur')), 'begin': secs(a.get('begin'), 0.0)}


def bez(x1, y1, x2, y2, x):
    lo, hi = 0.0, 1.0
    for _ in range(30):
        u = (lo + hi) / 2
        bx = 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u * u * x2 + u ** 3
        if bx < x:
            lo = u
        else:
            hi = u
    u = (lo + hi) / 2
    return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u * u * y2 + u ** 3


def nums(v):
    return [float(x) for x in re.split(r'[\s,]+', v.strip()) if x]


def spec_at(sp, t):
    p = ((t - sp['begin']) % sp['dur']) / sp['dur']
    kt, vals = sp['kt'], sp['vals']
    if sp['mode'] == 'discrete':
        i = 0
        for j, k in enumerate(kt):
            if k <= p + 1e-9:
                i = j
        return vals[i]
    i = 0
    for j in range(len(kt) - 1):
        if kt[j] <= p:
            i = j
    if i >= len(vals) - 1:
        return vals[-1]
    seg = kt[i + 1] - kt[i]
    u = 0 if seg <= 0 else (p - kt[i]) / seg
    u = max(0.0, min(1.0, u))
    if sp['mode'] == 'spline':
        u = bez(*sp['ks'][i], u)
    a, b = nums(vals[i]), nums(vals[i + 1])
    return ' '.join('%.4f' % (x + (y - x) * u) for x, y in zip(a, b))


def apply(e, sp, v):
    n = sp['name']
    if n == 'transform':
        e.set('transform', '%s(%s)' % (sp['type'] or 'translate', v))
    elif n in ('xlink:href', 'href'):
        e.attrib.pop(HREF, None)
        e.set('href', v)
    else:
        e.set(n, v)


def bake(e, t, own_ref=False, ref_t=0.0):
    """e 아래 모든 동작을 시각 t 값으로 굳히고 동작 요소를 뺀다. own_ref: e 자신의 동작은 기준 자세(t=0 값)·투명도 1로"""
    for x in list(e.iter()):
        an = [k for k in x if is_anim(k)]
        for a in an:
            sp = anim_spec(a)
            if x is e and own_ref:
                if sp['name'] == 'opacity':
                    x.set('opacity', '1')
                elif sp['name'] == 'visibility':
                    x.set('visibility', 'visible')
                else:
                    apply(x, sp, spec_at(sp, ref_t))
            else:
                apply(x, sp, spec_at(sp, t))
            x.remove(a)
    return e


# ---------- 건물 나누기 ----------
class Bld:
    def __init__(self, gid, box, gstr):
        self.gid = gid
        w = '<svg xmlns="%s" xmlns:xlink="%s">%s</svg>' % (SVGNS, XLNS, gstr)
        self.root = ET.fromstring(w)
        self.g = self.root[0]
        tf = parse_tf(self.g.get('transform'))
        assert tf[:4] == [1, 0, 0, 1], self.g.get('transform')
        self.TX, self.TY = tf[4], tf[5]
        x0, y0, x1, y1 = box
        fx = (2 * (self.TX + x0)) % 1
        fy = (2 * (self.TY + y0)) % 1
        self.vx, self.vy = x0 - fx / 2, y0 - fy / 2
        self.vw, self.vh = x1 - x0, y1 - y0
        self.cw, self.ch = int(math.ceil(self.vw * 2)), int(math.ceil(self.vh * 2))
        self.OX, self.OY = round(2 * (self.TX + self.vx)), round(2 * (self.TY + self.vy))
        self.par = {c: p for p in self.root.iter() for c in p}
        self.ids = {e.get('id'): e for e in self.root.iter() if e.get('id')}
        # 그림 바꾸기 동작(href) 값은 맵에 넣을 때 앞말(aqua- 등)이 안 붙어 있음 → 붙여서 실제 그림을 가리키게
        for x in self.root.iter():
            if is_anim(x) and x.get('attributeName') in ('xlink:href', 'href') and x.get('values'):
                vs = []
                for v in x.get('values').split(';'):
                    i = v.strip().lstrip('#')
                    if i and i not in self.ids:
                        c = [k for k in self.ids if k.endswith('-' + i)]
                        if len(c) == 1:
                            i = c[0]
                    vs.append('#' + i if i else '')
                x.set('values', ';'.join(vs))
        # 그리는 잎 요소 순서
        self.leaves, self.order = [], {}
        def walk(e):
            for k in e:
                tg = tag(k)
                if tg in NONRENDER or is_anim(k):
                    continue
                if tg in DRAW:
                    self.order[k] = len(self.leaves); self.leaves.append(k)
                else:
                    walk(k)
        walk(self.g)
        # 동작 묶음: 동작을 직접 가진 가장 바깥 요소
        self.units = []
        def walk2(e):
            for k in e:
                tg = tag(k)
                if tg in NONRENDER or is_anim(k):
                    continue
                if any(is_anim(c) for c in k):
                    self.units.append(k)
                elif tg not in DRAW:
                    walk2(k)
        walk2(self.g)
        self.inunit = set()
        for u in self.units:
            for x in u.iter():
                self.inunit.add(x)

    def chain(self, e):
        out = []
        p = self.par[e]
        while p is not self.g:
            out.append(p); p = self.par[p]
        return out[::-1]   # 바깥 → 안

    def ctm(self, e):
        m_ = [1, 0, 0, 1, 0, 0]
        for p in self.chain(e):
            m_ = mmul(m_, parse_tf(p.get('transform')))
        return m_

    def span_of(self, u):
        ix = [self.order[x] for x in u.iter() if x in self.order]
        return (min(ix), max(ix)) if ix else None

    def defs_for(self, body):
        need, done, out = set(re.findall(r'(?:url\(#|href="#)([^)"]+)', body)), set(), []
        while need:
            i = need.pop()
            if i in done or i not in self.ids:
                continue
            done.add(i)
            s = ET.tostring(self.ids[i], encoding='unicode')
            out.append(s)
            need |= set(re.findall(r'(?:url\(#|href="#)([^)"]+)', s)) - done
        return '<defs>%s</defs>' % ''.join(out)

    def wrap_chain(self, e, inner, noclip=False, noop=False):
        s = inner
        for p in self.chain(e)[::-1]:
            at = {k: v for k, v in p.attrib.items() if k != 'id'}
            if noclip:
                at.pop('clip-path', None)
            if noop:
                at.pop('opacity', None)
            s = '<g %s>%s</g>' % (' '.join('%s="%s"' % (k.split('}')[-1] if not k.startswith('{%s}' % XLNS) else 'xlink:' + k.split('}')[-1], v.replace('"', '&quot;')) for k, v in at.items()), s)
        return s

    def svg(self, body, vb=None, size=None):
        vx, vy, vw, vh = vb or (self.vx, self.vy, self.vw, self.vh)
        cw, ch = size or (self.cw, self.ch)
        return ('<svg xmlns="%s" xmlns:xlink="%s" viewBox="%.4f %.4f %.4f %.4f" width="%d" height="%d">%s%s</svg>'
                % (SVGNS, XLNS, vx, vy, vw, vh, cw, ch, self.defs_for(body), body))


def unit_plan(b, u):
    own = [anim_spec(a) for a in u if is_anim(a)]
    inner = [anim_spec(a) for x in u.iter() if x is not u for a in x if is_anim(a)]
    kinds = set()
    for sp in own:
        kinds.add(sp['type'] if sp['name'] == 'transform' else sp['name'])
    runtime = kinds <= RUNTIME
    fr = inner if runtime else own + inner
    if fr:
        P = max(sp['dur'] for sp in fr)
        for sp in fr:
            r = P / sp['dur']
            assert abs(r - round(r)) < 1e-3, ('주기가 나눠지지 않음', P, sp['dur'])
        if all(sp['mode'] == 'discrete' for sp in fr) and len({sp['dur'] for sp in fr}) == 1 and all(sp['begin'] == 0 for sp in fr):
            N = max(len(sp['vals']) for sp in fr)
            times = [(i + 0.5) / N * P for i in range(N)]
        else:
            N = max(8, min(64, int(round(P * 10))))
            times = [i / N * P for i in range(N)]
    else:
        P, N, times = 0, 1, [0.0]
    moving = runtime and bool(kinds & {'translate', 'rotate'})
    # 기준 자세 시각: 보이는 때(투명도 동작이 0보다 큰 때) 중 처음. 처음 자리가 화면 밖(숨김)인 고래·만타 때문
    ref_t = 0.0
    ops = [sp for sp in own if sp['name'] == 'opacity'] if runtime else []
    if ops and moving:
        D = max(sp['dur'] for sp in own)
        for k in range(400):
            t = D * (k + 0.5) / 400
            if all(float(spec_at(sp, t)) > 0 for sp in ops):
                ref_t = t; break
    return {'own': own if runtime else [], 'runtime': runtime, 'moving': moving, 'P': P, 'N': N, 'times': times, 'ref_t': ref_t}


def frame_xml(b, u, plan, t):
    c = bake(copy.deepcopy(u), t, own_ref=plan['runtime'], ref_t=plan['ref_t'])
    c.attrib.pop('id', None)
    return ET.tostring(c, encoding='unicode')


def clip_key(b, u):
    return tuple(id(p) for p in b.chain(u) if p.get('clip-path'))


def cmd_split(src, dst, adir):
    os.makedirs(adir, exist_ok=True)
    s = open(src, encoding='utf-8').read()
    jobs, state = [], {'blds': []}
    for gid, box in BLDS:
        a = s.index('<g id="%s"' % gid)
        e = span(s, a)
        gstr = s[a:e]
        b = Bld(gid, box, gstr)
        key = gid.split('-')[1]
        bs = {'gid': gid, 'key': key, 'OX': b.OX, 'OY': b.OY, 'cw': b.cw, 'ch': b.ch, 'vx': b.vx, 'vy': b.vy, 'units': [], 'groups': [], 'masks': {}}
        mk = {}
        for i, u in enumerate(b.units):
            pl = unit_plan(b, u)
            nm = '%s_u%03d' % (key, i)
            body = ''.join(frame_xml(b, u, pl, t) for t in pl['times'])
            body = b.wrap_chain(u, body, noclip=pl['moving'])
            open(os.path.join(adir, nm + '_probe.svg'), 'w').write(b.svg(body))
            jobs.append({'svg': 'anim/%s_probe.svg' % nm, 'w': b.cw, 'h': b.ch, 'out': 'an_%s_probe.png' % nm})
            ud = {'name': nm, 'span': b.span_of(u), 'P': pl['P'], 'N': pl['N'], 'times': pl['times'], 'moving': pl['moving'],
                  'tracks': [], 'mask': None, 'el': u.get('id') or tag(u)}
            M = b.ctm(u)
            for sp in pl['own']:
                k = sp['type'] if sp['name'] == 'transform' else sp['name']
                tr = {'k': k, 'd': sp['dur'], 'b': sp['begin'], 'kt': sp['kt'], 'm': sp['mode'], 's': sp['ks']}
                if k == 'translate':
                    ref = nums(spec_at(sp, pl['ref_t'])) + [0]
                    vs = []
                    for v in sp['vals']:
                        q = nums(v) + [0]
                        dx, dy = q[0] - ref[0], q[1] - ref[1]
                        vs.append([round(M[0] * dx + M[2] * dy, 3), round(M[1] * dx + M[3] * dy, 3)])
                    tr['v'] = vs
                elif k == 'rotate':
                    assert abs(M[0] - 1) < 1e-6 and abs(M[3] - 1) < 1e-6 and abs(M[1]) < 1e-6 and abs(M[2]) < 1e-6, '회전은 비틀림 없는 곳만'
                    ref = nums(spec_at(sp, pl['ref_t']))
                    q0 = nums(sp['vals'][0])
                    tr['v'] = [[nums(v)[0] - ref[0]] for v in sp['vals']]
                    tr['pv'] = [b.TX + M[4] + (q0[1] if len(q0) > 1 else 0), b.TY + M[5] + (q0[2] if len(q0) > 2 else 0)]
                elif k == 'opacity':
                    tr['v'] = [[float(v)] for v in sp['vals']]
                elif k == 'visibility':
                    tr['k'] = 'opacity'; tr['m'] = 'discrete'
                    tr['v'] = [[1.0 if v == 'visible' else 0.0] for v in sp['vals']]
                ud['tracks'].append(tr)
            if pl['moving'] and clip_key(b, u):
                ck = clip_key(b, u)
                if ck not in mk:
                    mn = '%s_m%02d' % (key, len(mk))
                    mk[ck] = mn
                    body = b.wrap_chain(u, '<rect x="-5000" y="-5000" width="10000" height="10000" fill="#fff"/>', noop=True)
                    open(os.path.join(adir, mn + '.svg'), 'w').write(b.svg(body))
                    jobs.append({'svg': 'anim/%s.svg' % mn, 'w': b.cw, 'h': b.ch, 'out': 'an_%s.png' % mn})
                ud['mask'] = mk[ck]
            bs['units'].append(ud)
        # 덮개 묶음: 사이에 정지 잎이 없는 연속 동작 묶음끼리
        static_ix = sorted(b.order[l] for l in b.leaves if l not in b.inunit)
        order_u = sorted(range(len(bs['units'])), key=lambda i: bs['units'][i]['span'][0])
        groups = []
        for i in order_u:
            sp_ = bs['units'][i]['span']
            if groups:
                prev = bs['units'][groups[-1][-1]]['span']
                if not any(prev[1] < x < sp_[0] for x in static_ix):
                    groups[-1].append(i); continue
            groups.append([i])
        for gi, grp in enumerate(groups):
            last = max(bs['units'][i]['span'][1] for i in grp)
            after = [l for l in b.leaves if l not in b.inunit and b.order[l] > last]
            an = '%s_a%02d' % (key, gi)
            bs['groups'].append({'units': grp, 'after': an if after else None})
            if not after:
                continue
            g2 = copy.deepcopy(b.g)
            keep = set(id(x) for x in after)
            # 깊은 복사본에서 같은 자리를 찾기 위해 원본과 나란히 걸음
            pairs = list(zip(b.g.iter(), g2.iter()))
            mp = {id(o): c for o, c in pairs}
            par2 = {c: p for p in g2.iter() for c in p}
            for o in b.leaves:
                if id(o) not in keep:
                    c = mp[id(o)]; par2[c].remove(c)
            for u in b.units:
                c = mp[id(u)]
                if c in par2 and c in list(par2[c]):
                    par2[c].remove(c)
            for x in list(g2.iter()):
                for k in [k for k in x if is_anim(k)]:
                    x.remove(k)
            body = ''.join(ET.tostring(k, encoding='unicode') for k in g2 if not is_anim(k))
            open(os.path.join(adir, an + '.svg'), 'w').write(b.svg(body))
            jobs.append({'svg': 'anim/%s.svg' % an, 'w': b.cw, 'h': b.ch, 'out': 'an_%s.png' % an})
        # 바탕: 동작 묶음·동작 요소 빼기
        for u in b.units:
            b.par[u].remove(u)
        for x in list(b.g.iter()):
            for k in [k for k in x if is_anim(k)]:
                x.remove(k)
        base = ET.tostring(b.g, encoding='unicode')
        s = s[:a] + base + s[e:]
        state['blds'].append(bs)
        print(gid, '동작 묶음', len(b.units), '덮개', sum(1 for g in bs['groups'] if g['after']), '가림틀', len(mk))
    open(dst, 'w', encoding='utf-8').write(s)
    json.dump(jobs, open(os.path.join(adir, 'jobs1.json'), 'w'))
    json.dump(state, open(os.path.join(adir, 'state.json'), 'w'))
    print('일감', len(jobs))


def load_blds(src):
    s = open(src, encoding='utf-8').read()
    out = {}
    for gid, box in BLDS:
        a = s.index('<g id="%s"' % gid)
        out[gid] = Bld(gid, box, s[a:span(s, a)])
    return out


def alpha_bbox(path):
    from PIL import Image
    im = Image.open(path)
    return im.getchannel('A').point(lambda v: 255 if v > 4 else 0).getbbox()


def cmd_sheets(adir, odir, src):
    st = json.load(open(os.path.join(adir, 'state.json')))
    blds = load_blds(src)
    jobs = []
    for bs in st['blds']:
        b = blds[bs['gid']]
        for ud, u in zip(bs['units'], b.units):
            bb = alpha_bbox(os.path.join(odir, 'an_%s_probe.png' % ud['name']))
            if not bb:
                ud['empty'] = True; continue
            x0, y0, x1, y1 = bb[0] - 2, bb[1] - 2, bb[2] + 2, bb[3] + 2
            cw, ch = x1 - x0, y1 - y0
            N = ud['N']
            cols = max(1, min(N, 4000 // cw))
            rows = (N + cols - 1) // cols
            pl = unit_plan(b, u)
            body = ''
            for i, t in enumerate(ud['times']):
                fx = (i % cols) * cw / 2; fy = (i // cols) * ch / 2
                one = b.wrap_chain(u, frame_xml(b, u, pl, t), noclip=pl['moving'])
                body += '<g transform="translate(%.4f %.4f)">%s</g>' % (fx, fy, one)
            vb = (b.vx + x0 / 2, b.vy + y0 / 2, cols * cw / 2, rows * ch / 2)
            open(os.path.join(adir, ud['name'] + '_sheet.svg'), 'w').write(b.svg(body, vb, (cols * cw, rows * ch)))
            jobs.append({'svg': 'anim/%s_sheet.svg' % ud['name'], 'w': cols * cw, 'h': rows * ch, 'out': 'an_%s_sheet.png' % ud['name']})
            ud['cell'] = [x0, y0, cw, ch, cols]
    json.dump(st, open(os.path.join(adir, 'state.json'), 'w'))
    json.dump(jobs, open(os.path.join(adir, 'jobs2.json'), 'w'))
    print('시트', len(jobs))


def tval(tr, t):
    """index.html animVal 과 같은 계산 (발자국 계산용)"""
    sp = {'begin': tr['b'], 'dur': tr['d'], 'kt': tr['kt'], 'mode': tr['m'], 'ks': tr['s'], 'vals': [' '.join(str(x) for x in v) for v in tr['v']]}
    return nums(spec_at(sp, t))


def convex_poly(m):
    """가림틀(알파)이 볼록 도형이면 볼록 껍질 꼭짓점(그림 픽셀)을, 아니면 None"""
    import numpy as np
    a = np.array(m) > 127
    ys = np.nonzero(a.any(axis=1))[0]
    pts = []
    for y in ys:
        xs = np.nonzero(a[y])[0]
        pts += [(float(xs[0]), y + 0.5), (float(xs[-1]) + 1, y + 0.5)]
    if len(pts) < 3:
        return None
    pts = sorted(set(pts))
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    hull = lo[:-1] + hi[:-1]
    area = 0.0
    for i in range(len(hull)):
        x1, y1 = hull[i]; x2, y2 = hull[(i + 1) % len(hull)]
        area += x1 * y2 - x2 * y1
    area = abs(area) / 2
    filled = float(a.sum())
    if filled <= 0 or area / filled > 1.03:   # 볼록이 아니면 그림 가림틀 그대로
        return None
    # 거의 한 줄인 꼭짓점 줄이기
    out = []
    for i, p in enumerate(hull):
        o, q = hull[i - 1], hull[(i + 1) % len(hull)]
        if abs(cr(o, p, q)) > 0.6:
            out.append(p)
    return out


def cmd_pack(adir, odir, m13):
    from PIL import Image, ImageChops, ImageFilter
    st = json.load(open(os.path.join(adir, 'state.json')))
    od = os.path.join(m13, 'anim')
    os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):
        os.remove(os.path.join(od, f))
    out = {}
    total = 0
    def save(im, name):
        nonlocal total
        p = os.path.join(od, name + '.webp')
        im.save(p, 'WEBP', lossless=True, method=6)
        total += os.path.getsize(p)
        return 'm13/anim/%s.webp' % name
    for bs in st['blds']:
        OX, OY, cw_, ch_ = bs['OX'], bs['OY'], bs['cw'], bs['ch']
        masks = {}
        mimg = {}
        for ud in bs['units']:
            if ud['mask'] and ud['mask'] not in masks:
                m = Image.open(os.path.join(odir, 'an_%s.png' % ud['mask'])).getchannel('A')
                mimg[ud['mask']] = m
                bb = m.getbbox()
                im = Image.new('RGBA', (bb[2] - bb[0], bb[3] - bb[1]), (255, 255, 255, 0))
                im.putalpha(m.crop(bb))
                masks[ud['mask']] = {'img': save(im, ud['mask']), 'x': (OX + bb[0]) / 2, 'y': (OY + bb[1]) / 2, 'w': im.width / 2, 'h': im.height / 2}
                # 수조 모양이 볼록(둥근 창·평행사변형 물)이면 테두리 선(맵 좌표)으로 자름 → 게임에서 가벼운 clip 으로
                poly = convex_poly(m)
                if poly:
                    masks[ud['mask']]['poly'] = [[round((OX + x) / 2, 2), round((OY + y) / 2, 2)] for x, y in poly]
        seq = []
        for grp in bs['groups']:
            foot = Image.new('L', (cw_, ch_), 0)
            for i in grp['units']:
                ud = bs['units'][i]
                if ud.get('empty'):
                    continue
                x0, y0, cw, ch, cols = ud['cell']
                sh = Image.open(os.path.join(odir, 'an_%s_sheet.png' % ud['name']))
                seq.append({'t': 'u', 'img': save(sh, ud['name']), 'x': (OX + x0) / 2, 'y': (OY + y0) / 2, 'w': cw / 2, 'h': ch / 2,
                            'cols': cols, 'n': ud['N'], 'P': ud['P'], 'tr': ud['tracks'], 'mask': ud['mask']})
                pa = Image.open(os.path.join(odir, 'an_%s_probe.png' % ud['name'])).getchannel('A')
                if not ud['moving']:
                    foot = ImageChops.lighter(foot, pa)
                else:
                    f2 = Image.new('L', (cw_, ch_), 0)
                    durs = [tr['d'] for tr in ud['tracks']]
                    D = max(durs)
                    for k in range(161):
                        t = D * k / 160
                        dx = dy = 0; ang = 0
                        for tr in ud['tracks']:
                            if tr['k'] == 'translate':
                                v = tval(tr, t); dx, dy = v[0], v[1]
                            elif tr['k'] == 'rotate':
                                ang = tval(tr, t)[0]
                        if ang:
                            pv = ud['tracks'][[tr['k'] for tr in ud['tracks']].index('rotate')]['pv']
                            cx, cy = pv[0] * 2 - OX, pv[1] * 2 - OY
                            r = pa.rotate(-ang, center=(cx, cy), resample=Image.BILINEAR)
                        else:
                            r = pa
                        f2 = ImageChops.lighter(f2, ImageChops.offset(r, int(round(dx * 2)), int(round(dy * 2))))
                    if ud['mask']:
                        f2 = ImageChops.multiply(f2, mimg[ud['mask']])
                    foot = ImageChops.lighter(foot, f2)
            if grp['after']:
                foot = foot.point(lambda v: 255 if v > 3 else 0).filter(ImageFilter.MaxFilter(7))
                af = Image.open(os.path.join(odir, 'an_%s.png' % grp['after'])).convert('RGBA')
                a = ImageChops.multiply(af.getchannel('A'), foot)
                bb = a.getbbox()
                if bb:
                    af.putalpha(a)
                    c = af.crop(bb)
                    seq.append({'t': 's', 'img': save(c, grp['after']), 'x': (OX + bb[0]) / 2, 'y': (OY + bb[1]) / 2, 'w': c.width / 2, 'h': c.height / 2})
        out[bs['gid']] = {'seq': seq, 'masks': masks}
        print(bs['gid'], '그릴 것', len(seq))
    json.dump(out, open(os.path.join(m13, 'anim.json'), 'w'), separators=(',', ':'))
    print('동작 그림 용량', round(total / 1024), 'KB')


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'split':
        cmd_split(*sys.argv[2:5])
    elif c == 'sheets':
        cmd_sheets(*sys.argv[2:5])
    elif c == 'pack':
        cmd_pack(*sys.argv[2:5])
