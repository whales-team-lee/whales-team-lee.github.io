"""클럽스트리트(동호회 거리) 맵 만들기 (1단계: 구경만). 결과: club/ (tiles·occ·overview.webp·walk.json·objects.json)

원본: 원본보관/건물/동호회거리/WHALES_ClubVillage_V021_PhonePreview.html (고치지 않음)
순서 (Pillow가 든 파이썬):
  1. python build_club.py svg  원본.html 작업폴더     → 작업폴더/map.svg·cfg.json·bake.html
  2. python build_club.py serve 작업폴더              → http://127.0.0.1:8171 (굽기 서버)
     크롬에서 build_club.py가 알려 준 주소를 열고 탭 제목이 '끝'이 될 때까지 기다림 → 작업폴더/out/*.png
  3. python build_club.py pack 작업폴더 저장소/club
좌표: 원본 1m = u 25·v 12.5, 우리 맵 1m = 가로 32·세로 16px(1.28배), 게임 1칸 = 0.5m.
배치(2026-12-27 대표님: 골목 마을): 땅은 모두 17.7×12.0m, 땅 사이 길은 모두 4m, x 3칸 × y 5칸. 가운데는 명예의 전당. 건물은 땅 뒤쪽 모서리에서 1m. 둘레 길 3m.
출입구(2026-12-27 대표님): 14채 모두 땅의 오른쪽 앞 변(12.0m) 가운데, 폭 1.5m(GATE). 여기 서면 앞집이 8m여도 가려지지 않음. 담·돌길 그림은 bake.html에서 같은 값으로 고침.
  원본 V021의 자리는 쓰지 않고 layout()에서 다시 정함. 둘레 밖은 메인 맵 잔디 무늬(grass.png)와 메인 맵 나무 그림(m13/occ/p_*)으로 채우고 걷지 못함.
"""
import sys, os, re, json, math
BOX = (-1950, -1137.5, 3900, 2200)          # 그림 범위(원본 u·v): 맨 뒤 건물의 지붕과 둘레 잔디까지
Q = 1.28
WAY = (6.0, 10.0, 6.0)                    # 메인 맵으로 나가는 길: 오른쪽 둘레 길 밖으로 y 6~10m, 길이 6m. 끝에 닿으면 바로 나감(표식·확인 창 없음)
SX, SY, ROAD, EDGE = 17.7, 12.0, 4.0, 3.0    # 땅 크기, 땅 사이 길 폭, 둘레 길(m)
GATE = (5.25, 6.75)                       # 출입구: 땅의 오른쪽 앞 변(x = SX)에서 y가 이 사이
JEJU = 'club_01'                          # 운영전고칠것: 팀 이름 '제주 숨비'와 벽 광고 글은 가상. 이 땅의 1층 흰 건물 대신 제주 돌집(종류 4). 명예의 전당 왼쪽 뒤, 앞에 검은 건물
TEAMS = {'club_15': 'light', 'club_08': 'hanok', 'club_11': 'bali',
         'club_03': 'greek', 'club_09': 'cont', 'club_14': 'log',
         'club_05': 'ship', 'club_07': 'brick', 'club_12': 'glass',
         'club_02': 'port', 'club_04': 'black', 'club_10': 'surf', 'club_13': 'shop'}   # 운영전고칠것: 팀 이름(등대지기·달빛잠영·망고다이브·코발트숨·부두다이브·모닥불다이브·노을나루·골목다이브·온실다이브·갯바람다이브·먹빛다이브·너울다이브·물숨공방)과 벽 광고 글은 가상
#   예시 건물 더하기: teams/이름.svg(묶음 plot·rear·body·props·fence + 끝 글자)와 teams/이름.json(막힘표, 단위 m)을 넣고 위 표에 '땅': '이름' 한 줄 → svg·serve·pack 다시.
#   막힘표의 이름표(id) 하나가 그림 하나. 건물에 딸린 낮은 디딤판(높이 0.25m 이하)은 막지 않고, 바닥 묶음(연못·풀장)은 막기만 함. 원래 있던 건물은 저절로 빠짐
#   사람 머리 위로 나온 지붕(배 이물·차양·들어 올린 창)은 묶음 roof로 따로: 막지 않고, 그 밑에 선 사람을 가림
LEV = [[3, 1, 2, 3, 1], [2, 3, 0, 2, 3], [1, 2, 3, 1, 2]]      # 건물 종류: 원본과 같은 순서(왼쪽 → 오른쪽). 0 = 명예의 전당
HALL = -7                                 # 명예의 전당을 뒤로 옮긴 거리(v). 둥근 단의 앞쪽이 땅을 0.23m 넘던 것 → 5.95m씩으로 땅 안에
RX, RY = 1.5 * SX + ROAD + EDGE, 2.5 * SY + 2 * ROAD + EDGE  # 걷는 마름모의 반 폭(m)
LOT = {1: (9.2, 8.3), 2: (11.2, 10.0), 3: (17.7, 12.0), 4: (17.7, 12.0)}
PAD = (40, 240, 40, 40)
TOP = {1: 3.6, 2: 6.7, 3: 7.0, 4: 4.5}          # 벽 높이(m): 건물을 눌렀는지 볼 때만 씀

# 땅(1:1칸 건물 m 좌표) 안의 물건 상자 [a0,a1,b0,b1]. 앞뒤 가림과 막힘의 기준은 벽·담의 발자국
BODY = {n: [1, 7, 1, 6.8] for n in (1, 2, 3)}; BODY[4] = [1, 7, 1, 7]   # 벽까지. 마루는 걸음
RAIL = {1: {'rail1a': [7, 7.9, .58, 1.11], 'rail1b': [7, 7.9, 2.62, 6.68]}, 3: {'rail3a': [10.06, 10.17, .67, 1.11], 'rail3b': [10.06, 10.17, 2.62, 6.58]}}   # 마루 난간(1b는 ㄱ자). 문 앞은 1.5m 열림
RAILS = {1: [[7, 7.9, .58, 1.11], [7.79, 7.9, 2.62, 6.68], [7, 7.9, 6.57, 6.68]], 3: list(RAIL[3].values())}   # 난간의 막힌 칸
POOL = [0.95, 10.45, 7.5, 10.4]
def team(name):
    d = json.load(open(os.path.dirname(os.path.abspath(__file__)) + f'/teams/{name}.json', encoding='utf-8')); assert d['땅'] == [SX, SY] and tuple(d['출입구']['y']) == GATE, name
    pic, block, high = {}, [], 0
    for q in d['막힘']:
        k, i, h, b = q['묶음'][:-1], q['id'], q['높이'], [q['x0'], q['x1'], q['y0'], q['y1']]
        if k == 'body' and h <= .25: continue
        if k != 'plot': pic.setdefault(i, [q['묶음'], b])
        if k == 'roof': continue
        if k == 'body': high = max(high, h)
        block.append((b, dict(body=.22, plot=.1, props=.12).get(k, .15)))
    return pic, block, high
def spot(u, v, r):                      # 그림 좌표(u,v)를 밑동으로 하는 소품 상자
    a, b = v / 25 + u / 50, v / 25 - u / 50
    return [a - r, a + r, b - r, b + r]
PROP = {
 1: {'p1_0': spot(-140, 110, .3), 'p1_1': spot(-105, 127.5, .3), 'p1_2': spot(-70, 145, .3)},
 2: {'p2_0': spot(-165.5, 123.4, .4), 'p2_1': spot(-124.25, 137, .25), 'p2_2': spot(119.5, 152.6, .25), 'p2_3': spot(-96.75, 159, .4),
     'p2_4': spot(62, 163.8, .25), 'p2_5': spot(-65.5, 172.6, .25), 'p2_6': spot(23.25, 202, .25)},
 3: {'p3_grill': [8.5, 9.55, 5.1, 6.55], 'p3_15': spot(277.25, 218.7, .45), 'p3_16': spot(238.75, 228.8, .45), 'p3_17': spot(304.25, 244, .45), 'p3_18': spot(85.5, 271, .45),
     'p3_19': spot(144.25, 289, .45), 'p3_20': spot(159.5, 313.5, .45), 'p3_21': spot(132.5, 350, .35), 'p3_22': spot(6.25, 286.9, .3)},
 4: {'p4_py': [2.5, 5, 8.8, 10.6], 'p4_t1': [15.55, 16.05, 1.95, 2.45], 'p4_t2': [14.95, 15.45, 9.75, 10.25], 'p4_ld': [12.05, 12.65, 1.15, 1.25]}}
POOL4 = [9, 14, 1.2, 4.2]

def layout(cfg):
    old = {}
    for p in cfg['plots']: old.setdefault(p['level'], []).append(p['id'])
    cfg['plots'] = []
    for r, row in enumerate(LEV):
        for c, n in enumerate(row):
            x, y = (r - 1) * (SX + ROAD) - SX / 2, (2 - c) * (SY + ROAD) - SY / 2
            if n: cfg['plots'].append(dict(id=old[n].pop(0), level=n, x=x, y=y, u=25 * (x - y), v=12.5 * (x + y)))
    assert not any(old.values())
    for p in cfg['plots']:
        if p['id'] == JEJU: p['level'] = 4
        if p['id'] in TEAMS: p['level'] = TEAMS[p['id']]
    cfg['teams'] = {n: {i: q[0] for i, q in team(n)[0].items()} for n in TEAMS.values()}
    for s in cfg['guildStatues']: s['v'] += HALL
    cfg.update(hall=HALL, way=WAY, rx=RX, ry=RY, sx=SX, sy=SY); return cfg

def svg(src, wd):
    t = open(src, encoding='utf-8').read(); os.makedirs(wd + '/out', exist_ok=True)
    s = t[t.index('<svg xmlns'):t.index('<div id="hud"')]; open(wd + '/map.svg', 'w', encoding='utf-8').write(s[:s.rindex('</svg>') + 6])
    i = t.index('const cfg=') + 10; json.dump(layout(json.JSONDecoder().raw_decode(t[i:])[0]), open(wd + '/cfg.json', 'w'))
    open(wd + '/bake.html', 'w', encoding='utf-8').write(open(os.path.dirname(os.path.abspath(__file__)) + '/bake.html', encoding='utf-8').read())
    import shutil
    for f in ('ad_clean.jpg', 'grass.png', 'jeju.svg'): shutil.copyfile(os.path.dirname(os.path.abspath(__file__)) + '/' + f, wd + '/' + f)
    shutil.copytree(os.path.dirname(os.path.abspath(__file__)) + '/teams', wd + '/teams', dirs_exist_ok=True)

def serve(wd):
    import http.server, urllib.parse
    os.chdir(wd)
    class H(http.server.SimpleHTTPRequestHandler):
        def do_POST(s):
            n = os.path.basename(urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query)['n'][0]); d = s.rfile.read(int(s.headers['Content-Length']))
            open('out/' + n, 'wb').write(d); s.send_response(200); s.end_headers(); s.wfile.write(b'ok')
        def log_message(s, *a): pass
    print('http://127.0.0.1:8171/bake.html?b=' + json.dumps(list(BOX)).replace(' ', '')); http.server.ThreadingHTTPServer(('127.0.0.1', 8171), H).serve_forever()

def trees(m13, OX, OY, W, H):
    """둘레 잔디의 나무·덤불: 메인 맵 그림을 그대로 씀. 돌려주는 값 = (바닥에 함께 굽는 것, 길을 가릴 수 있어 따로 그리는 것). 자리는 늘 같음(씨앗 고정)"""
    import random
    kinds = {}
    for o in json.load(open(m13 + '/objects.json'))['objects']:
        if '/p_' in o['src']: kinds.setdefault(o['src'], (o['w'], o['h']))
    big = [k for k in kinds if re.search('palm|tree_lush', k)]; small = [k for k in kinds if k not in big]; R = random.Random(27); put, bg, fr = [], [], []
    px = lambda a, b: (32 * (a - b) + OX, 16 * (a + b) + OY)
    for tall, n in ((True, 9000), (False, 9000)):
        for _ in range(n):
            u, v = R.uniform(-1950, 1950), R.uniform(-1137, 1062); a, b = u / 50 + v / 25, v / 25 - u / 50; out = max(abs(a) - RX, abs(b) - RY)
            if out < (1.6 if tall else 1.0): continue
            if any(math.hypot(a - c, b - d) < (9.5 if tall and t else 4.4) for c, d, t in put): continue
            f = R.choice(big if tall else small); w, h = kinds[f]; x, y = px(a, b); x -= w / 2; y -= h - 6
            if x < -w * .4 or x + w > W + w * .4 or y < -h * .3 or y + h > H + 20: continue
            put.append((a, b, tall))
            hit = any(abs(p) < RX and abs(q) < RY for i in range(9) for j in range(9) for p, q in [((x + w * i / 8 - OX) / 64 + (y + h * j / 8 - OY) / 32, (y + h * j / 8 - OY) / 32 - (x + w * i / 8 - OX) / 64)])
            if hit and tall and a + b > 0: put.pop(); continue                       # 길 앞쪽의 큰 나무는 사람을 가리므로 길에 닿지 않는 자리에만
            (fr if hit and a + b > 0 else bg).append((f, x, y, w, h, a, b))
    def way(q):                                                          # 나가는 길 위와, 그 앞에서 길을 가리는 것은 뺌 (자리 뽑기 차례는 그대로)
        f, x, y, w, h, a, b = q; X, Y0, Y1 = RX + WAY[2], WAY[0], WAY[1]
        if RX - 1 < a < X + 1 and Y0 - 1 < b < Y1 + 1: return False
        return not (a + b > RX + Y0 and any(RX < p < X and Y0 < r < Y1 for i in range(13) for j in range(13) for p, r in [((x + w * i / 12 - OX) / 64 + (y + h * j / 12 - OY) / 32, (y + h * j / 12 - OY) / 32 - (x + w * i / 12 - OX) / 64)]))
    bg, fr = list(filter(way, bg)), list(filter(way, fr)); bg.sort(key=lambda q: q[5] + q[6]); print('나무', len(bg), '+ 따로', len(fr)); return [q[:5] for q in bg], fr

def pack(wd, out):
    from PIL import Image
    cfg = json.load(open(wd + '/cfg.json')); K = Q * 2
    for d in ('', '/tiles', '/occ'): os.makedirs(out + d, exist_ok=True)
    x0, y0, w, h = BOX; W, H = round(w * Q), round(h * Q); OX, OY = -x0 * Q, -y0 * Q
    # 바닥 조각과 전체 지도
    nc, nr = math.ceil(W / 512), math.ceil(H / 512); ov = Image.new('RGB', (W * 2, H * 2))
    road = lambda r, c: any(abs(((c * 512 + 64 * i - OX) / 32 + (r * 512 + 64 * j - OY) / 16) / 2) < RX and abs(((r * 512 + 64 * j - OY) / 16 - (c * 512 + 64 * i - OX) / 32) / 2) < RY for i in range(9) for j in range(9))   # 길이 걸친 조각인지: 잔디만 있는 조각은 용량을 더 줄임
    ground, front = trees(os.path.dirname(os.path.abspath(out)) + '/m13', OX, OY, W, H)
    for r in range(nr):
        for c in range(nc):
            ov.paste(Image.open(f'{wd}/out/g_{r}_{c}.png').convert('RGB'), (c * 1024, r * 1024))
    for f, x, y, w1, h1 in ground:
        im = Image.open(os.path.dirname(os.path.abspath(out)) + '/' + f).convert('RGBA'); im = im.resize((w1 * 2, h1 * 2), Image.LANCZOS) if im.size != (w1 * 2, h1 * 2) else im; ov.paste(im, (round(x * 2), round(y * 2)), im)
    for r in range(nr):
        for c in range(nc): ov.crop((c * 1024, r * 1024, min(W * 2, c * 1024 + 1024), min(H * 2, r * 1024 + 1024))).save(f'{out}/tiles/{r}_{c}.webp', quality=74 if road(r, c) else 58, method=6)
    ov.resize((1600, round(1600 * H / W)), Image.LANCZOS).save(out + '/overview.webp', quality=78, method=6)
    # 물건 그림: 여백을 자르고 자리(땅 왼쪽 위 기준, 우리 맵 px)를 적음. 담은 모서리에서 좌우로 나눠 한 줄씩
    SP = {}
    def cut(name, im, ox, oy, x1=None, x2=None):
        if x1 is not None: k = im.copy(); k.paste((0, 0, 0, 0), (0, 0, x1, im.height)) if x1 else None; (k.paste((0, 0, 0, 0), (x2, 0, im.width, im.height)) if x2 else None); im = k
        b = im.getbbox(); b = (b[0] & ~1, b[1] & ~1, min(im.width, b[2] + 1 & ~1), min(im.height, b[3] + 1 & ~1)); c = im.crop(b)
        c.save(f'{out}/occ/{name}.webp', quality=86, method=6, alpha_quality=95); SP[name] = (b[0] / 2 + ox, b[1] / 2 + oy, c.width / 2, c.height / 2)
    for n, (a, b) in LOT.items():
        ox, oy = (-25 * b - PAD[0]) * Q, -PAD[1] * Q; op = lambda k: Image.open(f'{wd}/out/{k}.png').convert('RGBA')
        for k in [f'body{n}', *PROP[n], *RAIL.get(n, {})]: cut(k, op(k), ox, oy)
        if n == 4:
            for k in ('rear4N', 'rear4W', 'fence4S', 'fence4E', 'fence4F'): cut(k, op(k), ox, oy)
        elif n > 1:
            m = round((25 * b + PAD[0]) * K); cut(f'rear{n}W', op(f'rear{n}'), ox, oy, 0, m); cut(f'rear{n}N', op(f'rear{n}'), ox, oy, m, 0)
            m = round((25 * (a - b) + 25 * b + PAD[0]) * K); cut(f'fence{n}S', op(f'fence{n}'), ox, oy, 0, m); e = round((25 * (a - sum(GATE) / 2) + 25 * b + PAD[0]) * K); cut(f'fence{n}E', op(f'fence{n}'), ox, oy, e, 0); cut(f'fence{n}F', op(f'fence{n}'), ox, oy, m, e)
    for n in TEAMS.values():
        for k in team(n)[0]: cut(f'{n}_{k}', Image.open(f'{wd}/out/{n}_{k}.png').convert('RGBA'), (-25 * SY - PAD[0]) * Q, -PAD[1] * Q)
    for k in (1, 2, 3): cut(f'statue{k}', Image.open(f'{wd}/out/statue{k}.png').convert('RGBA'), -60 * Q, -150 * Q)
    # 놓기
    obs, block, lots = [], [], []
    def put(name, el, box, u, v, solid=None):
        x, y, ww, hh = SP[name]; obs.append(dict(el=el, k='club', x=round(x + u * Q + OX, 2), y=round(y + v * Q + OY, 2), w=ww, h=hh, box=[round(2 * q, 3) for q in box], src=f'club/occ/{name}.webp'))
        if solid: block.append(solid)
    r = .22                                                          # 사람 발 반지름(m)
    for p in cfg['plots']:
        n = p['level']; A, B = p['x'], p['y']; a, b = LOT.get(n, (SX, SY)); u, v = p['u'], p['v']; mv = lambda q: [q[0] + A, q[1] + A, q[2] + B, q[3] + B]; i = p['id']
        g = lambda q, r=r: [q[0] - r, q[1] + r, q[2] - r, q[3] + r]
        if n in TEAMS.values():
            pic, bl, high = team(n); block += [g(mv(q), e) for q, e in bl]
            for k, (_, q) in pic.items(): put(f'{n}_{k}', i if k.startswith('body') else i + '-roof' if k.startswith('roof') else i + '-' + k, mv(q), u, v)
        else: put(f'body{n}', i, mv(BODY[n]), u, v, g(mv(BODY[n])))
        for k, q in PROP.get(n, {}).items(): put(k, i + '-' + k, mv(q), u, v, g(mv(q), .12))
        for k, q in RAIL.get(n, {}).items(): put(k, i + '-' + k, mv(q), u, v)
        block += [g(mv(q), .12) for q in RAILS.get(n, [])]
        if n == 3: block.append(g(mv(POOL), .1))
        if n == 4:                                                    # 돌담 두께 0.35, 옆문 없음
            h = .35; block.append(g(mv(POOL4), .1))
            for k, q in dict(rear4W=[0, h, 0, b], rear4N=[0, a, 0, h], fence4S=[0, a, b - h, b], fence4E=[a - h, a, 0, GATE[0]], fence4F=[a - h, a, GATE[1], b]).items():
                put(k, i + '-' + k[4:], mv(q), u, v); block.append(g(mv(q), .15))
        elif n in (2, 3):
            put(f'rear{n}W', i + '-w', mv([0, .24, 0, b]), u, v); put(f'rear{n}N', i + '-n', mv([0, a, 0, .24]), u, v)
            put(f'fence{n}S', i + '-s', mv([0, a, b - .24, b]), u, v); put(f'fence{n}E', i + '-e', mv([a - .3, a, 0, GATE[0]]), u, v); put(f'fence{n}F', i + '-f', mv([a - .3, a, GATE[1], b]), u, v)
            t = .29                                                   # 담: 원본과 같은 두께. 출입구는 앞쪽(동) 가운데. 옆쪽(남) 구석의 틈은 뒷문 길(원본 그대로)
            block += [mv(q) for q in ([.12 - t, .12 + t, -.29, b + .29], [-.29, a + .29, .12 - t, .12 + t], [a - .15 - t, a - .15 + t, -.29, GATE[0] + .15], [a - .15 - t, a - .15 + t, GATE[1] - .15, b + .29],
                                      [-.29, .42, b - .12 - t, b - .12 + t], [1.03, a + .29, b - .12 - t, b - .12 + t])]
        c = [[A + 1, B + 1], [A + 7, B + 1], [A + 7, B + 6.8], [A + 1, B + 6.8]]; P = lambda q: [round((q[0] - q[1]) * 32 + OX, 1), round((q[0] + q[1]) * 16 + OY, 1)]; z = (TOP[n] if n in TOP else high * .8) * 34 * Q
        nn, ne, ns, nw = map(P, c); poly = [[nn[0], nn[1] - z], [ne[0], ne[1] - z], ne, ns, nw, [nw[0], nw[1] - z]]
        lots.append(dict(id=i, level=n, **(dict(team=1) if n == 4 or n in TEAMS.values() else {}), gate=[round(2 * (A + SX + .9), 2), round(2 * (B + sum(GATE) / 2), 2)], poly=[[round(m, 1) for m in q] for q in poly]))
    for s in cfg['guildStatues']:
        u, v, z = s['u'], s['v'], s['scale'] * .96; b = spot(u, v + 1, z); put('statue%d' % s['rank'], 'statue%d' % s['rank'], b, u, v, [b[0] - r, b[1] + r, b[2] - r, b[3] + r])
    for f, x, y, w1, h1, gx, gy in front: obs.append(dict(el='tree', k='club', x=round(x, 2), y=round(y, 2), w=w1, h=h1, box=[round(2 * q, 3) for q in (gx - .3, gx + .3, gy - .3, gy + .3)], src=f))      # 길 앞쪽에서 사람을 가릴 수 있는 나무만 따로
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
    o = -80; n = 320; lx, ly = RX - .3, RY - .3
    rows = []
    for j in range(n):
        s = ''
        for i in range(n):
            a, b = o + (i + .5) * .5, o + (j + .5) * .5
            s += '7' if (abs(a) > lx or abs(b) > ly) and not (0 < a < RX + WAY[2] - .3 and WAY[0] + .3 < b < WAY[1] - .3) else '1' if any(q[0] < a < q[1] and q[2] < b < q[3] for q in block) else '0'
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
        lots=lots, start=[62.0, 16.0], portals=[dict(id='resort', type='scene', label='리조트로 돌아가기', x=70.0, y=16.0, marker=True)], tri=[],
        gate=dict(id='resort', poly=[[68.6, 11], [90, 11], [90, 21], [68.6, 21]], go=[77.0, 16.0]), fame=[0.0, 0.0],
        # 아래는 메인 맵에만 있는 것: 비워 두거나 맵 밖에 둠
        photo=dict(x=-9999, y=-9999, r=0), exits=[], exitSpots=[], beanbags=[], mats=[dict(id='m%d' % i, x=-9999, y=-9999, z=0, face='up', coach=False) for i in range(3)], yoga=[0, 0, 0, 0], buddy=[0, 0, 0, 0],
        npc=dict(coach=far, judge=far, pools=far, mfg=far, local=far, t185=far, yogat=far, localArea=[-9999, -9999, -9999, -9999]), trash=dict(kinds={}, sand=[], resort=[], poly=[], box=[0, 0]), bigTrash=[[], []], pebbles=[], roofs=[], npcs=[], unitsPerM=2.0, source='WHALES Club Village V021 골목 4m·출입구 가운데')
    json.dump(walk, open(out + '/walk.json', 'w'), separators=(',', ':'), ensure_ascii=False)
    print('크기', W, H, '조각', nc * nr, '물건', N, '그림', len(SP), '걷는 칸', len(seen), '= %.0f m²' % (len(seen) / 4), '갇힌 칸을 막음', lost)

{'svg': lambda a: svg(*a), 'serve': lambda a: serve(*a), 'pack': lambda a: pack(*a)}[sys.argv[1]](sys.argv[2:])
