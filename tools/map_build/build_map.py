"""메인 맵 다시 만들기 (2026-12-01 배치 변경)
원본(src/)에서 출발해 매번 같은 결과를 만든다. 저장소 최상위 walk.json · objects.json 과 out/layout.json(바닥 그림용)을 쓴다.
바닥 그림(ground.jpg)은 render.html 을 헤드리스 크롬으로 찍어 만든다 (make_ground.sh).

바뀐 점
 1 나무·돌·수풀·꽃·가로등(아틀라스 k='tree') 모두 뺌      2 상점 건물 뺌 (렌탈샵 → 스토어)
 4·5 개인 홈피 오두막 2채를 강의실 위쪽(바다 쪽)으로       6 원래 오두막 자리는 막고 '준비중'
 7 빈백 뺌        8 인도: 직선 배치(그림은 둥근 모서리)      9 요가장을 바다 쪽으로 4m
 10 모래사장 폭 2배(바다 쪽으로)  11 모래→산호밭→깊은 바다→부이  12 보트는 얕은 바다
 13 가로등 뺌     14 로비(안내소) 건물 뺌
사용: python3 -I tools/map_build/build_map.py
"""
import json, math, os, copy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
T = 600                 # 바닥 그림을 위로 늘리는 픽셀
EXTRA_ROWS = 120        # 걷기 칸 위로 추가 (0.5m × 120 = 60m)
SHORE_OLD = 17.0        # 지금 물가 (y)
BEACH_W = 24.0          # 지금 모래사장 폭
SHORE = SHORE_OLD - BEACH_W   # 새 물가 y = -7
SAND_EDGE = 41.0        # 모래/잔디 경계 y
YOGA_DY = -4.0          # 요가장 이동
BOAT_DY = -24.0         # 보트: 물가와 같은 거리 유지
BUOY_D = -52.0          # 부이: 화면 위쪽으로 (x,y 모두)
K, R = 16, 0.41


def shore_y(x):  # 물가를 살짝 물결지게
    return SHORE + 0.6 * math.sin(x * 0.31) + 0.35 * math.sin(x * 0.83 + 1.3)


def sand_edge_y(x):
    return SAND_EDGE + 0.5 * math.sin(x * 0.27 + 0.7)


src = lambda n: os.path.join(HERE, 'src', n)
W = json.load(open(src('walk.json')))
O = json.load(open(src('objects.json')))
OX, OY = W['proj']['OX'], W['proj']['OY']

# ---------------- 배치 (월드 좌표, 직사각형 x0,x1,y0,y1) ----------------
COT_W, COT_H = 5.6, 6.7
COTS = [(-9.0, 41.6), (-2.6, 41.6)]            # 새 오두막 2채 (왼쪽 위 모서리)
HOME_TRI = (-3.0, 50.0)
RESERVE = (116.5, 146.5, 78.5, 92.5)          # 예비 부지 (막음)
PATHS = [
    (21, 24, 41, 129),        # 건물 줄 (강의실·스토어·레스토랑·파트너샵 문 앞)
    (-61, 24, 48.6, 51.4),    # 오두막 앞 → 왼쪽 NEW 맵
    (-61, -58, 44.5, 51.4),   # NEW 맵(왼쪽 위)
    (-61, 24, 75.5, 78.5),    # NEW 맵(왼쪽)
    (-30, 24, 111.5, 114.5),  # NEW 맵(왼쪽 아래)
    (21, 90, 65.5, 68.5),     # 요가장과 레인풀장 사이
    (54.2, 57.4, 59, 68.5),   # 요가장 입구
    (33, 36, 41, 68.5),       # 해변 연결(왼쪽)
    (75, 78, 41, 68.5),       # 해변 연결(오른쪽)
    (87, 90, 41, 98),         # 동쪽 세로 길
    (87, 160, 45.5, 48.5),    # NEW 맵(오른쪽 위)
    (21, 158, 95, 98),        # 가운데 가로 길
    (155, 158, 72.5, 98),     # 오른쪽 세로 길
    (155, 170, 72.5, 75.5),   # 오른쪽 출구
    (130, 133, 92.5, 95),     # 예비 부지 표지
    (54.4, 57.6, 98, 191),    # 정문 길 (나가는 곳)
    (62, 84, 103, 122),       # 레스토랑 광장
    (57.6, 62, 111, 114),     # 광장 연결
    (21, 54.4, 126, 129),     # 파트너샵 연결
    (50.5, 61.5, 132.5, 145), # 시작 광장 (옛 로비 자리)
    (24, 27, 78, 81),         # 레인풀장 왼쪽 입구
    (82, 87, 78, 81),         # 레인풀장 오른쪽 입구
]
# 지금 그림에서 그대로 살릴 곳 (수영장·데크): 이 안의 '잔디가 아닌' 부분만
KEEP = [(23.5, 86.5, 69.5, 95.0), (22.0, 45.0, 98.2, 114.5)]
YOGA_BOX = (43.75, 66.25, 50, 63)
YOGA_GRASS = (41.0, 69.0, 44.0, 63.5)   # 요가장 밑은 잔디로

REMOVE_IDS = {31, 37, 38, 43, 45, 51, 74, 75, 80, 83, 86, 92, 93}   # 빈백(색 튜브)
BOATS, BUOYS = {7, 12}, {4, 5, 8, 16}
REMOVE_SRC = {'kit_bld66', 'kit_info', 'kit_cot2', 'kit_cot3'}


def sdelta(dx, dy):
    return ((dx - dy) * K, (dx + dy) * K * R)


# ---------------- objects.json ----------------
objs = []
for o in O['objects']:
    if o['k'] == 'tree' or o.get('i') in REMOVE_IDS or o.get('src') in REMOVE_SRC:
        continue
    o = copy.deepcopy(o)
    dx = dy = 0.0
    if o.get('src') in ('kit_cot0', 'kit_cot1'):
        n = 0 if o['src'] == 'kit_cot0' else 1
        dx, dy = COTS[n][0] - o['box'][0], COTS[n][1] - o['box'][2]
    elif o.get('src') in ('kit_yfloor', 'kit_yoga_roof'):
        dy = YOGA_DY
    elif not o.get('src') and o['i'] in BOATS:
        dy = BOAT_DY
    elif not o.get('src') and o['i'] in BUOYS:
        dx = dy = BUOY_D
    if dx or dy:
        sx, sy = sdelta(dx, dy)
        o['x'] = round(o['x'] + sx, 2); o['y'] = round(o['y'] + sy, 2)
        b = o['box']; o['box'] = [round(b[0] + dx, 2), round(b[1] + dx, 2), round(b[2] + dy, 2), round(b[3] + dy, 2)]
    o['y'] = round(o['y'] + T, 2)
    objs.append(o)
# 그리는 순서 = 깊이 순서 (상자 가운데 x+y 작은 것부터). 요가 바닥·지붕처럼 같은 상자는 원래 순서 유지
objs.sort(key=lambda o: (o['box'][0] + o['box'][1] + o['box'][2] + o['box'][3]) / 2)
O2 = dict(O); O2['objects'] = objs
json.dump(O2, open(os.path.join(ROOT, 'objects.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

# ---------------- walk.json ----------------
cell, ox0 = W['cell'], W['origin'][0]
oy0 = W['origin'][1] - EXTRA_ROWS * cell
cols, rows = W['cols'], W['rows'] + EXTRA_ROWS


def grow(g):
    out = []
    for r in range(EXTRA_ROWS):
        out.append(['3'] * cols)
    for line in g:
        out.append(list(line))
    return out


def wx(c): return ox0 + (c + .5) * cell
def wy(r): return oy0 + (r + .5) * cell


def rect_cells(x0, x1, y0, y1):
    c0 = max(0, int((x0 - ox0) / cell)); c1 = min(cols - 1, int((x1 - ox0) / cell))
    r0 = max(0, int((y0 - oy0) / cell)); r1 = min(rows - 1, int((y1 - oy0) / cell))
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            yield r, c


tree_boxes = [o['box'] for o in O['objects'] if o['k'] == 'tree' or o.get('i') in REMOVE_IDS]
gone_boxes = [o['box'] for o in O['objects'] if o.get('src') in REMOVE_SRC]
keep_boxes = [o['box'] for o in O['objects'] if o['k'] != 'tree' and o.get('i') not in REMOVE_IDS and o.get('src') not in REMOVE_SRC]


def inbox(x, y, b, m=0.0):
    return b[0] - m <= x <= b[1] + m and b[2] - m <= y <= b[3] + m


def fix(g, land='0'):
    # 바다 → 새 모래 / 새 바다
    for r in range(rows):
        y = wy(r)
        for c in range(cols):
            x = wx(c)
            if y < shore_y(x):
                g[r][c] = '3'
            elif y < SHORE_OLD + 2.5 and g[r][c] in '3592':
                g[r][c] = land
    # 나무·빈백·없앤 건물 자리 비우기 (남는 건물과 겹치는 칸은 그대로)
    for b in tree_boxes + gone_boxes:
        for r, c in rect_cells(b[0] - .5, b[1] + .5, b[2] - .5, b[3] + .5):
            if g[r][c] in '14' and not any(inbox(wx(c), wy(r), k, .3) for k in keep_boxes):
                g[r][c] = land
    # 요가장 옮기기: 칸 무늬를 그대로 위로
    yb = YOGA_BOX; sh = int(round(-YOGA_DY / cell))
    area = list(rect_cells(yb[0] - 1, yb[1] + 1, yb[2] - 1, yb[3] + 1))
    saved = {(r, c): g[r][c] for r, c in area}
    for r, c in area:
        g[r][c] = land
    for (r, c), v in saved.items():
        if v != land and 0 <= r - sh < rows:
            g[r - sh][c] = v
    # 예비 부지: 막음
    for r, c in rect_cells(*RESERVE):
        g[r][c] = '1'
    # 새 오두막: 막음
    for (x0, y0) in COTS:
        for r, c in rect_cells(x0 + .3, x0 + COT_W - .3, y0 + .3, y0 + COT_H - .3):
            g[r][c] = '1'
    return [''.join(line) for line in g]


W2 = dict(W)
W2['origin'] = [ox0, oy0]; W2['rows'] = rows
W2['grid'] = fix(grow(W['grid']))
W2['animal'] = fix(grow(W['animal']))
W2['proj'] = dict(W['proj']); W2['proj']['OY'] = OY + T; W2['proj']['H'] = W['proj']['H'] + T
W2['beanbags'] = []
W2['portals'] = [p for p in W2['portals'] if p['id'] not in ('lobby', 'shop')]   # 로비·상점 건물 없앰
for p in W2['portals']:
    if p['id'] == 'sea':
        p['y'] = round(SHORE + 1.6, 2)
    if p['id'] == 'home_1':   # 숙소는 강의실 위쪽으로 옮김 → 오른쪽 끝 출구는 NEW 맵
        p['label'] = 'NEW 맵'
W2['npcs'] = [n for n in W2['npcs'] if n['id'] not in ('lobby', 'shop')]
json.dump(W2, open(os.path.join(ROOT, 'walk.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

# ---------------- layout.json (바닥 그림용) ----------------
lay = dict(T=T, OX=OX, OY=OY + T, K=K, R=R, W=W['proj']['W'], H=W['proj']['H'] + T,
           shore=SHORE, sandEdge=SAND_EDGE, paths=PATHS, keep=KEEP, reserve=RESERVE,
           decks=[(25, 84.5, 71, 95.5), (24.5, 43, 99, 113)],                 # 수영장 둘레 콩자갈
           pools=[(28.4, 79.6, 73.9, 85.1), (27.4, 40.1, 101.4, 110.6)],      # 수영장 그림 자리 (물 + 테두리)
           yogaGrass=YOGA_GRASS, cots=[[x, y, COT_W, COT_H] for x, y in COTS],
           # 건물 그림자(바닥에 그림): 새 자리 기준 상자
           shadows=[o['box'] for o in objs if o.get('src', '').startswith('kit_') and o['src'] not in ('kit_yoga_roof', 'kit_rtable', 'kit_rtable2')],
           # 밤: 건물 입구 쪽 따뜻한 불빛
           night=True, lights=[[20.35, 54.89], [20.6, 68.3], [20.9, 86.5], [22.74, 122.77], [-3.0, 50.0], [55.8, 61.25], [73, 112], [56, 141]])
json.dump(lay, open(os.path.join(HERE, 'out', 'layout.json'), 'w'), ensure_ascii=False)
print('objects', len(O['objects']), '->', len(objs), '| walk rows', W['rows'], '->', rows, '| OY', OY, '->', OY + T)
