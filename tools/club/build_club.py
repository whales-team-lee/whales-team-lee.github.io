"""동호회 거리 맵 만들기 (1단계: 구경만). 결과: club/ (tiles·occ·overview.webp·walk.json·objects.json)

원본: 원본보관/건물/동호회거리/WHALES_ClubVillage_V021_PhonePreview.html (고치지 않음)
순서 (Pillow가 든 파이썬):
  1. python build_club.py svg  원본.html 작업폴더     → 작업폴더/map.svg·cfg.json·bake.html
  2. python build_club.py serve 작업폴더              → http://127.0.0.1:8171 (굽기 서버)
     크롬에서 build_club.py가 알려 준 주소를 열고 탭 제목이 '끝'이 될 때까지 기다림 → 작업폴더/out/*.png
  3. python build_club.py pack 작업폴더 저장소/club
좌표: 원본 1m = u 25·v 12.5, 우리 맵 1m = 가로 32·세로 16px(1.28배), 게임 1칸 = 0.5m.
바깥 바닥: BOX(원본 u·v)만 남김. 원본은 -1853 -1083 3706 2010.
"""
import sys, os, re, json, math
BOX = (-1821.875, -1012.8125, 3643.75, 1882.8125)
Q = 1.28
EXIT = (14.0, 6.0)                       # 메인 맵으로 나가는 자리(게임 좌표): 시작 자리 오른쪽 4m, 명예의 전당 계단 옆
LOT = {1: (9.2, 8.3), 2: (11.2, 10.0), 3: (17.7, 12.0)}
PAD = (40, 240, 40, 40)
TOP = {1: 3.6, 2: 6.7, 3: 7.0}          # 벽 높이(m): 건물을 눌렀는지 볼 때만 씀

# 땅(1:1칸 건물 m 좌표) 안의 물건 상자 [a0,a1,b0,b1]. 앞뒤 가림과 막힘의 기준은 벽·담의 발자국
BODY = {1: [1, 8.25, 1, 6.8], 2: [1, 7, 1, 6.8], 3: [1, 9.95, 1, 6.8]}   # 1·3은 난간 있는 마루까지, 2는 벽까지(마루는 걸음)
POOL = [0.95, 10.45, 7.5, 10.4]
def spot(u, v, r):                      # 그림 좌표(u,v)를 밑동으로 하는 소품 상자
    a, b = v / 25 + u / 50, v / 25 - u / 50
    return [a - r, a + r, b - r, b + r]
PROP = {
 1: {'p1_0': spot(-140, 110, .3), 'p1_1': spot(-105, 127.5, .3), 'p1_2': spot(-70, 145, .3)},
 2: {'p2_0': spot(-165.5, 123.4, .4), 'p2_1': spot(-124.25, 137, .25), 'p2_2': spot(119.5, 152.6, .25), 'p2_3': spot(-96.75, 159, .4),
     'p2_4': spot(62, 163.8, .25), 'p2_5': spot(-65.5, 172.6, .25), 'p2_6': spot(23.25, 202, .25)},
 3: {'p3_15': spot(211.25, 201.3, .45), 'p3_16': spot(238.75, 228.8, .45), 'p3_17': spot(304.25, 244, .45), 'p3_18': spot(85.5, 271, .45),
     'p3_19': spot(144.25, 289, .45), 'p3_20': spot(159.5, 313.5, .45), 'p3_21': spot(132.5, 350, .35), 'p3_22': spot(6.25, 286.9, .3)}}

def svg(src, wd):
    t = open(src, encoding='utf-8').read(); os.makedirs(wd + '/out', exist_ok=True)
    s = t[t.index('<svg xmlns'):t.index('<div id="hud"')]; open(wd + '/map.svg', 'w', encoding='utf-8').write(s[:s.rindex('</svg>') + 6])
    i = t.index('const cfg=') + 10; json.dump(json.JSONDecoder().raw_decode(t[i:])[0], open(wd + '/cfg.json', 'w'))
    open(wd + '/bake.html', 'w', encoding='utf-8').write(open(os.path.dirname(os.path.abspath(__file__)) + '/bake.html', encoding='utf-8').read())
    import shutil; shutil.copyfile(os.path.dirname(os.path.abspath(__file__)) + '/ad_clean.jpg', wd + '/ad_clean.jpg')

def serve(wd):
    import http.server, urllib.parse
    os.chdir(wd)
    class H(http.server.SimpleHTTPRequestHandler):
        def do_POST(s):
            n = os.path.basename(urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query)['n'][0]); d = s.rfile.read(int(s.headers['Content-Length']))
            open('out/' + n, 'wb').write(d); s.send_response(200); s.end_headers(); s.wfile.write(b'ok')
        def log_message(s, *a): pass
    print('http://127.0.0.1:8171/bake.html?b=' + json.dumps(list(BOX)).replace(' ', '')); http.server.ThreadingHTTPServer(('127.0.0.1', 8171), H).serve_forever()

def pack(wd, out):
    from PIL import Image
    cfg = json.load(open(wd + '/cfg.json')); K = Q * 2
    for d in ('', '/tiles', '/occ'): os.makedirs(out + d, exist_ok=True)
    x0, y0, w, h = BOX; W, H = round(w * Q), round(h * Q); OX, OY = -x0 * Q, -y0 * Q
    # 바닥 조각과 전체 지도
    nc, nr = math.ceil(W / 512), math.ceil(H / 512); ov = Image.new('RGB', (W * 2, H * 2))
    for r in range(nr):
        for c in range(nc):
            im = Image.open(f'{wd}/out/g_{r}_{c}.png').convert('RGB'); im.save(f'{out}/tiles/{r}_{c}.webp', quality=74, method=6); ov.paste(im, (c * 1024, r * 1024))
    ov.resize((1600, round(1600 * H / W)), Image.LANCZOS).save(out + '/overview.webp', quality=78, method=6)
    # 물건 그림: 여백을 자르고 자리(땅 왼쪽 위 기준, 우리 맵 px)를 적음. 담은 모서리에서 좌우로 나눠 한 줄씩
    SP = {}
    def cut(name, im, ox, oy, x1=None, x2=None):
        if x1 is not None: k = im.copy(); k.paste((0, 0, 0, 0), (0, 0, x1, im.height)) if x1 else None; (k.paste((0, 0, 0, 0), (x2, 0, im.width, im.height)) if x2 else None); im = k
        b = im.getbbox(); b = (b[0] & ~1, b[1] & ~1, min(im.width, b[2] + 1 & ~1), min(im.height, b[3] + 1 & ~1)); c = im.crop(b)
        c.save(f'{out}/occ/{name}.webp', quality=86, method=6, alpha_quality=95); SP[name] = (b[0] / 2 + ox, b[1] / 2 + oy, c.width / 2, c.height / 2)
    for n, (a, b) in LOT.items():
        ox, oy = (-25 * b - PAD[0]) * Q, -PAD[1] * Q; op = lambda k: Image.open(f'{wd}/out/{k}.png').convert('RGBA')
        for k in [f'body{n}', *PROP[n]] + (['p3_grill'] if n == 3 else []):
            if k == 'p3_grill': continue
            im = op(k)
            if k == 'body3': im.alpha_composite(op('p3_grill'))       # 불판은 난간 마루 위라 건물과 한 장
            cut(k, im, ox, oy)
        if n > 1:
            m = round((25 * b + PAD[0]) * K); cut(f'rear{n}W', op(f'rear{n}'), ox, oy, 0, m); cut(f'rear{n}N', op(f'rear{n}'), ox, oy, m, 0)
            m = round((25 * (a - b) + 25 * b + PAD[0]) * K); cut(f'fence{n}S', op(f'fence{n}'), ox, oy, 0, m); cut(f'fence{n}E', op(f'fence{n}'), ox, oy, m, 0)
    for k in (1, 2, 3): cut(f'statue{k}', Image.open(f'{wd}/out/statue{k}.png').convert('RGBA'), -60 * Q, -150 * Q)
    # 놓기
    obs, block, lots = [], [], []
    def put(name, el, box, u, v, solid=None):
        x, y, ww, hh = SP[name]; obs.append(dict(el=el, k='club', x=round(x + u * Q + OX, 2), y=round(y + v * Q + OY, 2), w=ww, h=hh, box=[round(2 * q, 3) for q in box], src=f'club/occ/{name}.webp'))
        if solid: block.append(solid)
    r = .22                                                          # 사람 발 반지름(m)
    for p in cfg['plots']:
        n = p['level']; A, B = p['assetX'], p['assetY']; a, b = LOT[n]; u, v = p['assetU'], p['assetV']; mv = lambda q: [q[0] + A, q[1] + A, q[2] + B, q[3] + B]; i = p['id']
        assert abs(p['assetWidth'] - a) < .01 and abs(p['assetDepth'] - b) < .01
        g = lambda q, r=r: [q[0] - r, q[1] + r, q[2] - r, q[3] + r]
        put(f'body{n}', i, mv(BODY[n]), u, v, g(mv(BODY[n])))
        for k, q in PROP[n].items(): put(k, i + '-' + k, mv(q), u, v, g(mv(q), .12))
        if n == 3: block.append(g(mv(POOL), .1))
        if n > 1:
            put(f'rear{n}W', i + '-w', mv([0, .24, 0, b]), u, v); put(f'rear{n}N', i + '-n', mv([0, a, 0, .24]), u, v)
            put(f'fence{n}S', i + '-s', mv([0, a, b - .24, b]), u, v); put(f'fence{n}E', i + '-e', mv([a - .3, a, 0, b]), u, v)
            t = .29                                                   # 담: 원본과 같은 두께. 문은 앞쪽(동)과 옆쪽(남) 하나씩
            block += [mv(q) for q in ([.12 - t, .12 + t, -.29, b + .29], [-.29, a + .29, .12 - t, .12 + t], [a - .15 - t, a - .15 + t, -.29, 1.55], [a - .15 - t, a - .15 + t, 2.63, b + .29],
                                      [-.29, .42, b - .12 - t, b - .12 + t], [1.03, a + .29, b - .12 - t, b - .12 + t])]
        c = [[A + 1, B + 1], [A + 7, B + 1], [A + 7, B + 6.8], [A + 1, B + 6.8]]; P = lambda q: [round((q[0] - q[1]) * 32 + OX, 1), round((q[0] + q[1]) * 16 + OY, 1)]; z = TOP[n] * 34 * Q
        nn, ne, ns, nw = map(P, c); poly = [[nn[0], nn[1] - z], [ne[0], ne[1] - z], ne, ns, nw, [nw[0], nw[1] - z]]
        lots.append(dict(id=i, level=n, gate=[round(2 * (A + a + .9), 2), round(2 * p['gate'][1], 2)], poly=[[round(m, 1) for m in q] for q in poly]))
    for s in cfg['guildStatues']:
        u, v, z = s['u'], s['v'], s['scale'] * .96; b = spot(u, v + 1, z); put('statue%d' % s['rank'], 'statue%d' % s['rank'], b, u, v, [b[0] - r, b[1] + r, b[2] - r, b[3] + r])
    # 그리는 순서: 화면에서 겹치는 것끼리 뒤 → 앞 (땅 위 상자로 판정)
    N = len(obs); hit = lambda p, q: p['x'] < q['x'] + q['w'] + 30 and q['x'] < p['x'] + p['w'] + 30 and p['y'] < q['y'] + q['h'] + 105 and q['y'] < p['y'] + p['h'] + 105   # 사람(폭 30·높이 105px)이 둘에 함께 걸칠 수 있으면
    def before(p, q):
        a, b = p['box'], q['box']; f = a[1] <= b[0] + .05 or a[3] <= b[2] + .05; g = b[1] <= a[0] + .05 or b[3] <= a[2] + .05
        return f and not g or (f == g and sum(a) < sum(b))
    out_, deg = [[] for _ in obs], [0] * N
    for i in range(N):
        for j in range(N):
            if i != j and hit(obs[i], obs[j]) and before(obs[i], obs[j]): out_[i].append(j); deg[j] += 1
    left, order = set(range(N)), []
    while left:
        z = [i for i in left if deg[i] == 0]; assert z, '그리는 순서가 돌고 돔: ' + str([obs[i]['el'] for i in left]); i = min(z, key=lambda i: sum(obs[i]['box'])); left.remove(i); order.append(i)
        for j in out_[i]: deg[j] -= 1
    json.dump(dict(objects=[obs[i] for i in order]), open(out + '/objects.json', 'w'), separators=(',', ':'))
    # 걷기 칸: 0 = 걸음, 1 = 막힘(건물·담·소품·수영장), 7 = 맵 밖
    lim = (x0 + 20, x0 + w - 20, y0 + 85, y0 + h - 14); o = -80; n = 320
    rows = []
    for j in range(n):
        s = ''
        for i in range(n):
            a, b = o + (i + .5) * .5, o + (j + .5) * .5; u, v = 25 * (a - b), 12.5 * (a + b)
            s += '7' if not (lim[0] <= u <= lim[1] and lim[2] <= v <= lim[3]) else '1' if any(q[0] < a < q[1] and q[2] < b < q[3] for q in block) else '0'
        rows.append(s)
    # 어디서든 빠져나올 수 있는 칸만 남김: 광장에서 못 가는 칸은 막음
    st = (int((3 - o) / .5), int((3 - o) / .5)); seen = {st}; q = [st]
    while q:
        i, j = q.pop()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = (i + di, j + dj)
            if k not in seen and rows[k[1]][k[0]] == '0': seen.add(k); q.append(k)
    lost = sum(r.count('0') for r in rows) - len(seen); rows = [''.join('1' if ch == '0' and (i, j) not in seen else ch for i, ch in enumerate(s)) for j, s in enumerate(rows)]
    far = [-9999.0, -9999.0]
    walk = dict(cell=1.0, origin=[2 * o, 2 * o], cols=n, rows=n, grid=rows, proj=dict(OX=round(OX, 2), OY=round(OY, 2), K=16, R=.5, W=W, H=H, tile=512, tscale=2.0, tcols=nc, trows=nr),
        lots=lots, start=[6.0, 6.0], portals=[dict(id='resort', type='scene', label='리조트로 돌아가기', x=EXIT[0], y=EXIT[1], marker=True)], tri=[['resort', *EXIT, '리조트로 돌아가기', False]], fame=[0.0, 0.0],
        # 아래는 메인 맵에만 있는 것: 비워 두거나 맵 밖에 둠
        photo=dict(x=-9999, y=-9999, r=0), exits=[], exitSpots=[], beanbags=[], mats=[dict(id='m%d' % i, x=-9999, y=-9999, z=0, face='up', coach=False) for i in range(3)], yoga=[0, 0, 0, 0], buddy=[0, 0, 0, 0],
        npc=dict(coach=far, judge=far, pools=far, mfg=far, local=far, t185=far, yogat=far, localArea=[-9999, -9999, -9999, -9999]), trash=dict(kinds={}, sand=[], resort=[], poly=[], box=[0, 0]), bigTrash=[[], []], pebbles=[], roofs=[], npcs=[], unitsPerM=2.0, source='WHALES Club Village V021')
    json.dump(walk, open(out + '/walk.json', 'w'), separators=(',', ':'), ensure_ascii=False)
    print('크기', W, H, '조각', nc * nr, '물건', N, '그림', len(SP), '걷는 칸', len(seen), '= %.0f m²' % (len(seen) / 4), '갇힌 칸을 막음', lost)

{'svg': lambda a: svg(*a), 'serve': lambda a: serve(*a), 'pack': lambda a: pack(*a)}[sys.argv[1]](sys.argv[2:])
