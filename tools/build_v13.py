"""새 맵 WHALES Resort V1.3 → 게임용 파일 (m13/)
- 맵 그림을 휴대폰용 조각(1024px webp)과 전체 보기용 작은 그림으로 나눈다
- 상호작용 데이터(Interactions/*.json)로 걷기 칸(walk.json 형식)을 만든다
사용: python3 tools/build_v13.py <WHALES_Resort_Final 폴더> [맵 PNG]
  맵 PNG를 주지 않으면 01_Final_Map/WHALES_Resort_V1.3.png 를 쓴다
  권장: 입구 표식·크기 비교용 사람을 뺀 SVG를 2배로 그린 PNG (tools/build_v13_clean.py 참고)
필요: Pillow (PYTHONPATH로 지정)

게임 좌표: 1칸(u) = 0.5m. 화면 = (2052 + 16(ux-uy), 4 + 8(ux+uy)) → K=16, R=0.5
"""
import sys, os, json, shutil
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
SRC = sys.argv[1]
PNG = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SRC, '01_Final_Map/WHALES_Resort_V1.3.png')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'm13')
os.makedirs(os.path.join(OUT, 'tiles'), exist_ok=True)
I = os.path.join(SRC, '03_Props/04_Metadata/Interactions')
J = lambda p: json.load(open(p))
MAP = J(os.path.join(SRC, '01_Final_Map/WHALES_Resort_V1.3.json'))
U = 2.0          # 1m = 2u
TILE = 1024

# ---------------- 그림 조각 ----------------
# 맵 PNG가 원본(4104x6408)의 몇 배인지 보고(2배 권장: 휴대폰에서 선명) 같은 칸으로 자름
MAPW, MAPH = 4104, 6408
im = Image.open(PNG).convert('RGB')
SC = im.size[0] / MAPW
assert abs(im.size[1] / MAPH - SC) < 1e-6, im.size
W, H = MAPW, MAPH
T = int(TILE / SC)                      # 조각 하나가 맵에서 차지하는 크기(맵 px)
cols, rows = (W + T - 1) // T, (H + T - 1) // T
for f in os.listdir(os.path.join(OUT, 'tiles')):
    os.remove(os.path.join(OUT, 'tiles', f))
for r in range(rows):
    for c in range(cols):
        im.crop((c * TILE, r * TILE, min(im.size[0], (c + 1) * TILE), min(im.size[1], (r + 1) * TILE))).save(
            os.path.join(OUT, 'tiles', f'{r}_{c}.webp'), quality=82, method=6)
im.resize((W // 4, H // 4), Image.LANCZOS).save(os.path.join(OUT, 'overview.webp'), quality=80, method=6)

# ---------------- 걷기 칸 ----------------
# 칸 번호 (index.html 과 같음): 0 땅, 1 건물(누르면 가까운 입구), 2 수영장 물, 3 바다, 4 막힘(나무·화분·기둥 등), 7 지도 밖
CELL = 1.0                      # u (=0.5m)
X0, Y0, X1, Y1 = -32 * U, -32 * U, 232 * U, 232 * U
NC, NR = int((X1 - X0) / CELL), int((Y1 - Y0) / CELL)


def px(pt):                     # 미터 → 칸 좌표(픽셀)
    return ((pt[0] * U - X0) / CELL, (pt[1] * U - Y0) / CELL)


def fill(dr, polys, v):
    for p in polys:
        dr.polygon([px(q) for q in p['outer']], fill=v)
        if p.get('holes'):
            print('주의: 구멍 있는 도형은 구멍을 무시함', v, len(p['holes']))


g = Image.new('L', (NC, NR), 7)
d = ImageDraw.Draw(g)
fill(d, MAP['mapBoundaryM'], 4)
sea = [r for r in MAP['regions'] if r['id'] == 'sea'][0]['polygonM']
fill(d, sea, 3)
wa = J(os.path.join(I, 'walkable_areas.json'))
m = Image.new('L', (NC, NR), 0)
md = ImageDraw.Draw(m)
for p in wa['dryWalkableM']:
    md.polygon([px(q) for q in p['outer']], fill=1)
    for h in p.get('holes', []):
        md.polygon([px(q) for q in h], fill=0)
g.paste(0, mask=m.point(lambda v: 255 if v == 1 else 0))
sw = J(os.path.join(I, 'swimming_areas.json'))
fill(d, [q for p in sw['pools'] for q in p['polygonM']], 2)
# 푸드코트 의자 (2026-12-08): 앉은 캐릭터가 탁자와 겹치지 않게 탁자에서 바깥으로 뗌 (tools/build_v13_clean.py STOOL_T와 같은 규칙)
# 화면 가로로 탁자 가운데에서 64px 이상: 화면 가로 = 32 × (dx - dy)
STOOL_T = 64
def stool_out(tx, ty, sx, sy):
    dx, dy = sx - tx, sy - ty
    k = max(1, STOOL_T / (32 * abs(dx - dy)))
    return tx + dx * k, ty + dy * k
_sb = {p['id']: p['outer'] for p in [f for f in MAP['facilities'] if f['id'] == 'snack_bar'][0]['collisionFootprintM']}
_cen = lambda o: (sum(q[0] for q in o) / len(o), sum(q[1] for q in o) / len(o))
STOOL_MOVE = []     # (옛 의자 가운데, 옮길 거리)
for t in range(1, 5):
    tx, ty = _cen(_sb[f'{t}-table'])
    for s_ in (1, 2):
        sx, sy = _cen(_sb[f'{t}-stool{s_}'])
        nx, ny = stool_out(tx, ty, sx, sy)
        STOOL_MOVE.append(((sx, sy), (nx - sx, ny - sy)))
co = J(os.path.join(I, 'collision_areas.json'))
# 전광판 하나 더 (2026-12-08): 강의실 왼쪽 옆길 잔디, 판은 y 방향 8 m (tools/build_v13_clean.py BB09 와 같은 값). billboard_01 처럼 판 아래 띠를 막음
BB09 = (77.5, 127.0)
co['obstacles'].append({'id': 'billboard_09', 'kind': 'billboard', 'polygonM': [{'outer': [[BB09[0] - 0.45, BB09[1] - 4.1], [BB09[0] + 0.45, BB09[1] - 4.1], [BB09[0] + 0.45, BB09[1] + 4.1], [BB09[0] - 0.45, BB09[1] + 4.1]], 'holes': []}]})
# 파트너샵 (2026-12-08): 공사 중 1층 건물을 70%로 줄여 레스토랑 맞은편 정원으로 옮김 (tools/build_v13_clean.py 와 같은 값)
PSHOP_O, PSHOP_S = (129.5, 183.5), 8.4
PSHOP_SIGN = (139.2, 187.7)
PSHOP_CLEAR = [(128.7, 182.5, 138.7, 192.7), (137.5, 181.5, 143.1, 190.1)]
PSHOP_GONE = {n['id'] for n in MAP['naturePlants'] + MAP['landscaping']
              if any(x0 <= n['worldCenterM'][0] <= x1 and y0 <= n['worldCenterM'][1] <= y1 for x0, y0, x1, y1 in PSHOP_CLEAR)}
# 아쿠아빌라 (2026-12-08): 푸드코트 옆, 숙소 길 끝 앞 잔디밭. 땅 기단 187.8~200.2 × 164.4~176.8 m 전체를 막음 (tools/build_v13_clean.py AQUA_O)
AQUA_O = (205.0, 156.5)   # 2026-12-16 공동구매 샵 오른쪽 같은 줄로 옮김 (tools/build_v13_clean.py AQUA_O)
GBUY_O = (187.0, 156.5)   # 공동구매 샵 (2026-12-16, 아쿠아빌라가 있던 자리), 바닥판 12 × 12 m 전체를 막음
GBUY_BOX = [[GBUY_O[0], GBUY_O[1]], [GBUY_O[0] + 12, GBUY_O[1]], [GBUY_O[0] + 12, GBUY_O[1] + 12], [GBUY_O[0], GBUY_O[1] + 12]]
AQUA_BOX = [[AQUA_O[0] - 0.2, AQUA_O[1] - 0.2], [AQUA_O[0] + 12.2, AQUA_O[1] - 0.2], [AQUA_O[0] + 12.2, AQUA_O[1] + 12.2], [AQUA_O[0] - 0.2, AQUA_O[1] + 12.2]]
AQUA_CLEAR = [(186.3, 155.8, 199.7, 169.2), (189.0, 168.8, 196.0, 176.0), (203.0, 154.8, 218.9, 170.8), (210.0, 168.8, 214.0, 177.2)]
PSHOP_GONE |= {n['id'] for n in MAP['naturePlants'] + MAP['landscaping'] + MAP['streetFurniture']
               if any(x0 <= n['worldCenterM'][0] <= x1 and y0 <= n['worldCenterM'][1] <= y1 for x0, y0, x1, y1 in AQUA_CLEAR)}
PSHOP_GONE |= {'nature-021', 'nature-023'}   # 2026-12-19 새 아쿠아빌라 뒤 야자수 두 그루 뺌 (tools/build_v13_clean.py)
# 풀 정리 (2026-12-08): 몬스테라 모두·큰 넓은잎 덤불(0280 이상) 뺌 (tools/build_v13_clean.py plant_gone 과 같은 규칙)
import re as _re
def _pg(a):
    m = _re.search(r'(monstera_ground|foliage_wide)_(\d{4})', a or '')
    return bool(m) and (m.group(1) == 'monstera_ground' or int(m.group(2)) >= 280)
PSHOP_GONE |= {n['id'] for n in MAP['naturePlants'] if _pg(n.get('asset'))}
PSHOP_GONE |= {'nature-010', 'nature-047', 'nature-050'}   # 2026-12-09 전광판(BB09) 자리 야자·덤불 뺌 (tools/build_v13_clean.py BB09_GONE)
TREE_MOVE = {'nature-029': (147.0 - 125.5, 192.0 - 185.8),
    # 2026-12-08 겹친 나무·돌 정비: 야자 줄기에 걸친 돌, 줄기가 겹친 야자를 가까운 빈 잔디로 (tools/build_v13_clean.py 와 같은 값)
    'landscape-045': (0.00, 2.00),   # 166.1,112.3 → 166.1,114.3
    'nature-011': (-0.00, -2.00),   # 169.5,113.9 → 169.5,111.9
    'landscape-035': (-0.57, 1.39),   # 171.0,116.0 → 170.4,117.4
    'landscape-040': (-3.53, -3.53),   # 55.7,117.1 → 52.1,113.6
    'landscape-022': (0.00, 1.50),   # 66.3,117.6 → 66.3,119.1
    'landscape-057': (0.76, -1.85),   # 201.0,142.2 → 201.8,140.3
    'nature-003': (-0.58, -1.39),   # 194.7,189.6 → 194.1,188.2
    'landscape-036': (-1.77, 1.77),   # 197.4,190.8 → 195.6,192.6
    'landscape-039': (-1.77, 1.77),   # 204.0,184.9 → 202.2,186.6
    # 2026-12-09 전광판(BB09)을 길 건너편으로 옮기며 판 자리 야자·가로등을 비킴
    'nature-004': (-3.10, 2.60),   # 76.6,128.9 → 73.5,131.5
    'streetlamp-33': (0.00, -6.00),   # 80.0,129.4 → 80.0,123.4 (판 앞을 가리지 않게 길 따라)
    'nature-016': (-4.40, 2.30),   # 79.4,134.2 → 75.0,136.5 (판 왼쪽 아래 글씨를 가리던 야자)
    'nature-006': (-7.40, 21.40),   # 219.3,164.3 → 211.9,185.7 (2026-12-16 아쿠아빌라 새 자리 앞 수조를 가리던 야자)
    'nature-018': (0.60, 3.00),   # 222.6,171.8 → 223.2,174.8 (아쿠아빌라 앞마당을 가리던 야자)
    'streetlamp-26': (-3.30, 0.00),   # 191.2,176.1 → 187.9,176.1 (2026-12-16 공동구매 샵 진입로 자리라 왼쪽으로)
    # 2026-12-25 사용자: 윈드배너 5·파라솔 4(돗자리·그림자 포함)를 리조트 쪽 잔디 앞으로
    'windbanner-01': (7.00, 10.50),
    'windbanner-04': (2.00, 8.50),
    'windbanner-02': (0.00, 6.00),
    'windbanner-05': (0.00, 5.00),
    'windbanner-03': (7.00, 3.50),
    'beach-set-01-parasol': (13.00, 19.50),
    'beach-set-03-parasol': (4.00, 4.50),
    'beach-set-06-parasol': (0.00, 8.50),
    'beach-set-08-parasol': (0.00, 7.00),
    'burger-a-frame': (-1.00, -2.40),   # 162.0,165.7 → 161.0,163.3 (2026-12-09 탁자·의자와 겹쳐 버거 컨테이너 왼쪽 옆으로)
}   # 레스토랑 앞 길 끝을 가리던 나무 → 빈 잔디 (2026-12-08)
PSHOP_BOX = [[PSHOP_O[0], PSHOP_O[1]], [PSHOP_O[0] + PSHOP_S, PSHOP_O[1]], [PSHOP_O[0] + PSHOP_S, PSHOP_O[1] + PSHOP_S], [PSHOP_O[0], PSHOP_O[1] + PSHOP_S]]
# 버디 매칭방 (2026-12-17): 동호회 2채 자리. 안으로 걸어 들어가고 벤치에 앉음 (tools/build_v13_clean.py BUDDY_O, 치수는 tools/build_buddy.py)
BUDDY_O = (106.75, 154.8)
_brect = lambda x0, y0, x1, y1: {'outer': [[BUDDY_O[0] + x0, BUDDY_O[1] + y0], [BUDDY_O[0] + x1, BUDDY_O[1] + y0], [BUDDY_O[0] + x1, BUDDY_O[1] + y1], [BUDDY_O[0] + x0, BUDDY_O[1] + y1]], 'holes': []}
BUDDY_BLOCK = [_brect(.9, 1.2, 1.1, 9.2), _brect(5.4, 1.2, 5.6, 1.4), _brect(5.4, 9.0, 5.6, 9.2), _brect(3.75, 2.05, 4.2, 4.35), _brect(3.75, 5.95, 4.2, 8.25), _brect(7.1, -.3, 7.3, 1.4)]
for o in co['obstacles']:
    if o['id'].startswith('club_cottage'):
        fill(d, o['polygonM'], 0)
        continue
    if o['id'] == 'exit-south-east':     # 숙소 길은 아쿠아빌라 앞에서 끝남 (2026-12-08), 길 끝 차단대 없음
        continue
    if o['id'] == 'restaurant':      # 레스토랑은 안까지 걸어 들어갈 수 있음 (2026-12-02 사용자 요청)
        continue
    if o['id'] == 'construction_yoga':   # 오락실로 바뀜 (아래 ARCADE_O). 건물은 파트너샵 자리(PSHOP_O)로 옮김
        continue
    if o['id'] in PSHOP_GONE or o['id'] in TREE_MOVE:
        # 2026-12-09: 나무 밑동은 걷는 곳(walkable_areas)의 구멍으로도 막혀 있어서, 빼거나 옮긴 나무의 옛 자리를 풀어 줌
        fill(d, o['polygonM'], 0)
    if o['id'] in PSHOP_GONE:            # 파트너샵 자리에서 뺀 나무
        continue
    if o['id'] in TREE_MOVE:             # 옮긴 나무 (tools/build_v13_clean.py TREE_MOVE)
        dxm, dym = TREE_MOVE[o['id']]
        o = {**o, 'polygonM': [{'outer': [[q[0] + dxm, q[1] + dym] for q in p_['outer']], 'holes': []} for p_ in o['polygonM']]}
    polys = o['polygonM']
    if o['id'] == 'snack_bar':       # 의자 막힘도 옮긴 자리로
        polys = []
        for p in o['polygonM']:
            c = _cen(p['outer'])
            mv = [m for (sc, m) in STOOL_MOVE if abs(sc[0] - c[0]) < .05 and abs(sc[1] - c[1]) < .05]
            if mv:
                p = {'outer': [[q[0] + mv[0][0], q[1] + mv[0][1]] for q in p['outer']], 'holes': []}
            polys.append(p)
        assert sum(1 for p in o['polygonM'] if any(abs(sc[0] - _cen(p['outer'])[0]) < .05 and abs(sc[1] - _cen(p['outer'])[1]) < .05 for sc, _ in STOOL_MOVE)) == 8
    fill(d, polys, 1 if o['kind'] == 'building' else 4)
# 오락실 (2026-12-08): 요가장 옆 공사 중 건물 자리. tools/build_v13_clean.py ARCADE_O 와 같은 원점, 건물 몸 8.4 × 6.5 m (계단은 걸을 수 있음)
ARCADE_O = (181.8, 131.0)
ARCADE_BOX = [[ARCADE_O[0], ARCADE_O[1]], [ARCADE_O[0] + 8.4, ARCADE_O[1]], [ARCADE_O[0] + 8.4, ARCADE_O[1] + 6.5], [ARCADE_O[0], ARCADE_O[1] + 6.5]]
# 옛 공사장 땅(180~192 × 128~140 m)은 걷기 구역 밖이었음 → 걸을 수 있게 열고 오락실 몸만 막음 (계단·앞 돌길 포함)
fill(d, [{'outer': [[180, 128], [192, 128], [192, 140.6], [180, 140.6]], 'holes': []}], 0)
fill(d, [{'outer': ARCADE_BOX, 'holes': []}], 1)
fill(d, [{'outer': PSHOP_BOX, 'holes': []}], 1)
fill(d, BUDDY_BLOCK, 4)
fill(d, [{'outer': AQUA_BOX, 'holes': []}, {'outer': GBUY_BOX, 'holes': []}], 1)
# 숙소 길 끝(x 200~)은 잔디로 덮음 → 옛 차단 구역도 걸을 수 있게 (맵 경계 x + y ≤ 400 안쪽만)
fill(d, [{'outer': [[200, 176.2], [223.6, 176.2], [216.4, 183.4], [200, 183.4]], 'holes': []}], 0)
rest_ = [o for o in co['obstacles'] if o['id'] == 'restaurant'][0]
fill(d, rest_['polygonM'], 0)
# 수영장 물 칸은 맵 그림의 물 색으로 다시 정함 (V1.3 수영 구역은 네모라 둥근 모서리·테두리까지 물로 잡힘)
# 칸 안 9점 중 6점 이상이 물 색(파랑)이면 물. 캐릭터 발은 바닥 높이(z=0)에 그려지므로 그림도 z=0 자리에서 봄
# (2026-12-03: 데크 높이 0.2m 기준으로 보면 앞쪽 흰 테두리까지 물로 잡혀 테두리 위에서도 몸이 잠겨 보였음)
def water_px(xm, ym, dy=0):
    sx, sy = 2052 + 32 * (xm - ym), 4 + 16 * (xm + ym) + dy
    r, gg, b = im.getpixel((int(sx * SC), int(sy * SC)))
    return b > 185 and b - r > 60 and r < 175


pool_n = [0, 0]
for p in [q for pp in sw['pools'] for q in pp['polygonM']]:
    xs = [q[0] for q in p['outer']]; ys = [q[1] for q in p['outer']]
    for yu in range(int((min(ys) - 1) * U), int((max(ys) + 1) * U) + 1):
        for xu in range(int((min(xs) - 1) * U), int((max(xs) + 1) * U) + 1):
            c, r = int((xu - X0) / CELL), int((yu - Y0) / CELL)
            v = g.getpixel((c, r))
            if v not in (0, 2):
                continue
            # 게임은 물속 캐릭터를 몸 절반(맵 48.6px = 125 × 92 × 1.035 / 245)만큼 아래로 내려 그림 → 내려 그린 발 자리도 물이어야 물 칸 (2026-12-03)
            hit = sum(water_px((xu + (i + .5) / 3) / U, (yu + (j + .5) / 3) / U) and water_px((xu + (i + .5) / 3) / U, (yu + (j + .5) / 3) / U, 48.6) for i in range(3) for j in range(3))
            nv = 2 if hit >= 6 else 0
            if nv != v:
                g.putpixel((c, r), nv)
                pool_n[nv == 2] += 1
# 물 칸인데 이웃 물 칸이 1개 이하(레인 줄 끝 등 삐죽 나온 칸)면 땅으로
for _ in range(2):
    for p in [q for pp in sw['pools'] for q in pp['polygonM']]:
        xs = [q[0] for q in p['outer']]; ys = [q[1] for q in p['outer']]
        for yu in range(int((min(ys) - 1) * U), int((max(ys) + 1) * U) + 1):
            for xu in range(int((min(xs) - 1) * U), int((max(xs) + 1) * U) + 1):
                c, r = int((xu - X0) / CELL), int((yu - Y0) / CELL)
                if g.getpixel((c, r)) == 2 and sum(g.getpixel((c + a, r + b)) == 2 for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) <= 1:
                    g.putpixel((c, r), 0)
                    pool_n[0] += 1
print('수영장 칸 고침: 물→땅', pool_n[0], '땅→물', pool_n[1])
# 얕은 바다 (칸 13): 물가에서 4m 안 바다만 걸어 들어갈 수 있음 — 산호(4.5m~) 앞까지 (2026-12-16 사용자 요청, 전에는 20m. tools/build_v13_clean.py 산호 5~19m)
shore = sorted([q for q in sea[0]['outer'] if q[1] > 55])
def shore_y(x):
    for (x0, y0), (x1, y1) in zip(shore, shore[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0 or 1)
    return shore[0][1] if x < shore[0][0] else shore[-1][1]
shallow = 0
for r in range(NR):
    for c in range(NC):
        if g.getpixel((c, r)) == 3:
            xm, ym = (X0 + (c + .5) * CELL) / U, (Y0 + (r + .5) * CELL) / U
            if ym > shore_y(xm) - 1.6:      # 물가 1.6m: 잠기지 않고 서 있음 (물속은 몸을 48.6px 내려 그려 모래 위로 보이므로)
                g.putpixel((c, r), 0)
            elif ym > shore_y(xm) - 4:
                g.putpixel((c, r), 13)
                shallow += 1
print('얕은 바다 칸', shallow)
grid =[''.join(chr(48 + v) for v in g.crop((0, r, NC, r + 1)).getdata()) for r in range(NR)]

# 입구: V1.3 입장 스팟 → 게임 방 이름
ROOM = {'lodging_portal': ('lobby', '안내소'), 'classroom': ('classroom', '강의실'), 'shop_gear': ('rental', '스토어'),
        'restaurant': ('restaurant', '레스토랑'), 'yoga': ('yoga', '요가장'), 'pool_25m': ('pool50', '레인풀장'),
        'dive_boat': ('sea', '바다 · 보트'),
        'snack_bar': ('food', '푸드코트')}
BLUE = {'pool_25m', 'dive_boat'}
ent = J(os.path.join(I, 'entrance_points.json'))['entries']
mk = {m['facilityId']: m for m in MAP['entranceMarkers']}
portals, tri = [], []
for e in ent:
    f = e['facilityId']
    if f not in ROOM:
        continue
    rid, name = ROOM[f]
    at = list(mk[f]['worldCenterM'] if f in mk else e['approachM'])
    # 강의실·레인풀장·요가장 (2026-12-08 사용자 요청): 문 바로 앞 → 들어가는 통로(entry_*)의 가운데
    # 통로는 문(y)에서 y+ 쪽 큰 길까지: 강의실 140~145.5, 레인풀장 139~147.5, 요가장 140~145.5 m
    MID = {'classroom': 142.75, 'pool_25m': 143.25, 'yoga': 142.75}
    if f in MID:
        at[1] = MID[f]
    x, y = round(at[0] * U, 2), round(at[1] * U, 2)
    if rid == 'sea':
        x, y = 153.0, 145.0   # 2026-12-23 보트 선착장을 왼쪽으로 옮김(index.html BOP) → 입장 스팟도 두 배 가운데 앞, 보트 끝에서 약 3 m 앞 모래 (사용자)
    portals.append({'id': rid, 'type': 'scene', 'label': name, 'x': x, 'y': y, 'marker': f in mk})
    if f in mk:
        tri.append([rid, x, y, name, f in BLUE])
# 파트너샵: 스토어 옆 2층 공사 중 건물(shop_2)의 '공사중' 입간판 바로 앞(y+ 1.2m)
fac = {f['id']: f for f in MAP['facilities']}
sg = [c for c in MAP['constructionEntranceSigns'] if c['facilityId'] == 'shop_2'][0]['worldCenterM']
px2, py2 = round(sg[0] * U, 2), round((sg[1] + 1.2) * U, 2)
portals.append({'id': 'shop2', 'type': 'scene', 'label': '파트너샵 1', 'x': px2, 'y': py2, 'marker': True})
tri.append(['shop2', px2, py2, '파트너샵 1', False])
# 레스토랑 맞은편으로 옮긴 공사 중 건물도 같은 파트너샵 화면으로 (2026-12-08). 입구가 오른쪽(x+)이라 '공사중' 입간판 앞(x+ 1.4m)
pxs, pys = round((PSHOP_SIGN[0] + 1.4) * U, 2), round(PSHOP_SIGN[1] * U, 2)
portals.append({'id': 'shop3', 'type': 'scene', 'label': '파트너샵 2', 'x': pxs, 'y': pys, 'marker': True})
tri.append(['shop3', pxs, pys, '파트너샵 2', False])
# 아쿠아빌라 = 숙소(개인 홈피) 입구 (2026-12-08): 왼쪽(y+) 문·계단(V022, 맵 x 194.9) 앞 숙소 길 위
pxh, pyh = round((AQUA_O[0] + 7.0) * U, 2), round((AQUA_O[1] + 12.2 + 2.6) * U, 2)   # 2026-12-09: 오락실처럼 문 가운데 앞 진입로 위
portals.append({'id': 'home', 'type': 'scene', 'label': '아쿠아빌라', 'x': pxh, 'y': pyh, 'marker': True})
tri.append(['home', pxh, pyh, '아쿠아빌라', False])
# 공동구매 샵 입구 (2026-12-16): 문 가운데(로컬 x 4.1) 앞 진입로 위, 아쿠아빌라 입구와 같은 줄
pxg, pyg = round((GBUY_O[0] + 4.1) * U, 2), pyh
portals.append({'id': 'gbuy', 'type': 'scene', 'label': '공동구매 샵', 'x': pxg, 'y': pyg, 'marker': True})
tri.append(['gbuy', pxg, pyg, '공동구매 샵', False])
# 오락실 입구 (2026-12-08): 문 가운데(x 186.0) 앞, 계단(~138.9 m)에서 큰 길(~144.9 m)까지 이어진 돌길 가운데
pxa, pya = round((ARCADE_O[0] + 4.2) * U, 2), round(141.9 * U, 2)
portals.append({'id': 'arcade', 'type': 'scene', 'label': '오락실', 'x': pxa, 'y': pya, 'marker': True})
tri.append(['arcade', pxa, pya, '오락실', False])
# 버디 매칭방 입구 (2026-12-17 사용자 결정: 게시판 앞)
pxb, pyb = round((BUDDY_O[0] + 8.6) * U, 2), round((BUDDY_O[1] + .55) * U, 2)
portals.append({'id': 'buddy', 'type': 'scene', 'label': '버디 매칭방', 'x': pxb, 'y': pyb, 'marker': True})
tri.append(['buddy', pxb, pyb, '버디 매칭방', False])
flag = MAP['beachActivityFlag']
photo = {'x': 169.0, 'y': 145.0, 'r': flag['circleDiameterM'] / 2 * U}   # 2026-12-23 사용자: 깃발을 입장 스팟 오른쪽 8 m로 (tools/build_v13_clean.py TREE_MOVE 'beach-activity-flag')
# 길 끝 안내 (숙소·NEW 맵): 바닥 글씨 자리
# 2026-12-08: 숙소가 아쿠아빌라로 옮겨 숙소 길 끝(exit-south-east)은 없앰 (길이 아쿠아빌라 앞에서 끝남)
exits = [{'id': r['exitId'], 'text': r['text'], 'x': r['worldCenterM'][0] * U, 'y': (179.85 if r['exitId'] == 'exit-south-west' else r['worldCenterM'][1]) * U}
         for r in MAP['roadDirectionMarkings'] if r['exitId'] != 'exit-south-east']   # 레스토랑 앞 글씨는 길 가운데로 옮김
# 길 끝(공사 차단대) 2m 앞: 숙소 길은 회색 입장 스팟(개인 홈피), 나머지는 다가가면 'NEW 맵은 준비중' 안내
lab = {r['exitId']: r for r in MAP['roadDirectionMarkings']}
exitSpots = []
for e in [e for e in MAP['roadExitBarriers'] if e['id'] != 'exit-south-east']:
    d = lab[e['id']]['outwardDirectionM']
    ex, ey = round((e['worldCenterM'][0] - d[0] * 2) * U, 2), round((e['worldCenterM'][1] - d[1] * 2) * U, 2)
    home = False     # 2026-12-08: 숙소(개인 홈피) 입구는 아쿠아빌라 앞 (아래 AQUA_*)
    exitSpots.append({'id': e['id'], 'kind': 'home' if home else 'new', 'x': ex, 'y': ey})
    if home:
        portals.append({'id': 'home', 'type': 'scene', 'label': '아쿠아빌라', 'x': ex, 'y': ey, 'marker': True})
        tri.append(['home', ex, ey, '아쿠아빌라', False])

seats = J(os.path.join(I, 'seating_points.json'))['seats']
FACE = {'y+': 'down', 'y-': 'up', 'x+': 'right', 'x-': 'left'}
bean = [{'id': s['id'], 'x': s['groundAnchorM'][0] * U, 'y': s['groundAnchorM'][1] * U, 'face': FACE.get(s.get('facing'), 'down')} for s in seats if s['kind'] == 'beanbag']
mats = [{'id': s['id'], 'x': s['positionM'][0] * U, 'y': s['positionM'][1] * U, 'z': s['positionM'][2] * U, 'face': FACE.get(s.get('facing'), 'down'), 'coach': s['kind'] == 'yoga_instructor'} for s in seats if s['kind'] != 'beanbag']
# 양옆 빈 줄 매트(데크 밖 바닥)는 2026-12-15 뺌 (tools/build_v13_clean.py 와 같이)
# 푸드코트 의자 8개: 앉기 (원형 테이블 의자처럼). 의자 바닥 중심, 테이블 쪽을 봄
fc = {p['id']: p['outer'] for p in fac['snack_bar']['collisionFootprintM']}
cen = lambda o: (sum(q[0] for q in o) / len(o), sum(q[1] for q in o) / len(o))
stools = []
for t in range(1, 5):
    tx, ty = cen(fc[f'{t}-table'])
    for s_ in (1, 2):
        sx_, sy_ = cen(fc[f'{t}-stool{s_}'])
        sx_, sy_ = stool_out(tx, ty, sx_, sy_)
        dx_, dy_ = tx - sx_, ty - sy_
        sxs, sys_ = dx_ - dy_, (dx_ + dy_) * .5    # 화면 방향으로 바꿔 얼굴 방향 정함
        face = ('right' if sxs > 0 else 'left') if abs(sxs) > abs(sys_) else ('down' if sys_ > 0 else 'up')
        stools.append({'id': f'stool-{t}-{s_}', 'x': round(sx_ * U, 3), 'y': round(sy_ * U, 3), 'face': face, 'stool': True})
bean += stools
# 버디 매칭방 벤치 2개 × 2명 (2026-12-17): hz = 누르는 자리 높이, sz = 앉은 그림 높이 (게임 z, 1m = 2.5)
bean += [{'id': f'bench-{i + 1}', 'x': round((BUDDY_O[0] + 4.5) * U, 3), 'y': round((BUDDY_O[1] + y_) * U, 3), 'face': 'down', 'stool': True, 'hz': 2.6, 'sz': .5} for i, y_ in enumerate((2.6, 3.8, 6.3, 7.4))]

yp = fac['yoga']['pavingRectM']        # 요가장 데크 [x, y, w, h] m → [x0, x1, y0, y1] u
yoga = [yp[0] * U, (yp[0] + yp[2]) * U, yp[1] * U, (yp[1] + yp[3]) * U]
# NPC 자리 (m). CLAUDE.md 8장: 최우수강사 강의실 앞 잔디 앞쪽 길(2026-12-03), 프다져지 레인풀장(25m) 남쪽 데크(선베드 140.5·144.3 사이), 다이빙풀 안내 STA 풀 근처,
# 마필고수 해변(보트 가는 길), 로컬다이버 해변 물가(보트·사진 스팟과 떨어진 오른쪽)를 거닒
NPC_M = {'coach': (106.7, 145.0), 'judge': (142.4, 137.9), 'pools': (117.4, 139.6), 'mfg': (125.5, 104.5),
         'local': (92.5, 71.5), 't185': (76.0, 102.5), 'yogat': (169.5, 142.0), 'localArea': (88.5, 96.5, 70.6, 73.4)}
npc = {k: [round(v[0] * U, 2), round(v[1] * U, 2)] for k, v in NPC_M.items() if k != 'localArea'}
la = NPC_M['localArea']
npc['localArea'] = [la[0] * U, la[1] * U, la[2] * U, la[3] * U]

# 해변 쓰레기 (CLAUDE.md: 하루 10개 무작위, 1개당 진주 1). 그림은 V1.3 쓰레기, 콜라 캔은 브랜드 연상 무늬라 뺌 · 과자 봉지는 2026-12-03 사용자 요청으로 뺌
# 크기·기준점은 V1.3 맵에 놓인 그대로 (그림 512px × scale = 맵 px, 기준점 ax·ay 는 원본 px)
TK = {'plastic_crate': (0.109335945, 256, 378), 'discarded_bucket': (0.065449215, 255, 403),
      'pet_bottle': (0.06395508, 256, 374), 'black_plastic_bag': (0.088476555, 256, 428), 'discarded_tire': (0.14182617, 256, 349)}
os.makedirs(os.path.join(OUT, 'trash'), exist_ok=True)
tk = {}
for k, (sc, ax, ay) in TK.items():
    t = Image.open(os.path.join(SRC, '03_Props/02_Image_Based/Trash', k + '.png')).convert('RGBA')
    w = max(8, round(t.width * sc * 2))                         # 2배 해상도
    t.resize((w, round(t.height * w / t.width)), Image.LANCZOS).save(os.path.join(OUT, 'trash', k + '.webp'), quality=90, method=6)
    tk[k] = [round(t.width * sc, 2), round(t.height * sc, 2), round(ax * sc, 2), round(ay * sc, 2)]
# 2026-12-17 리조트 안 전용: 작은 검은 봉지(검은 봉지 그림 70%)와 빨간 캔(V1.3 원본 cola_can.png 그대로 줄임). 그림 m13/trash/ 는 이미 있음
tk['small_black_bag'] = [31.7, 31.7, 15.85, 26.5]
tk['drink_can'] = [31, 31, 15.5, 24.5]
beach = [r for r in MAP['regions'] if r['id'] == 'beach'][0]['polygonM'][0]['outer']
bp = [[round(q[0] * U, 2), round(q[1] * U, 2)] for q in beach[::2]]
xs, ys = [q[0] for q in bp], [q[1] for q in bp]
sea_tri = [t for t in tri if t[0] == 'sea'][0]
trash = {'kinds': tk, 'poly': bp, 'box': [min(xs), max(xs), min(ys), max(ys)],
         # 놓지 않는 곳: 바다 입장 스팟, 사진 스팟(깃발), 마필고수, 로컬다이버가 거니는 물가
         'avoid': [[sea_tri[1], sea_tri[2], 6], [photo['x'], photo['y'], photo['r'] + 4], [npc['mfg'][0], npc['mfg'][1], 3], [npc['t185'][0], npc['t185'][1], 3]],
         'avoidRect': [npc['localArea']]}
# 큰 쓰레기 자리 후보 (CLAUDE.md: 해변 좌우 끝쪽 랜덤). 화면 왼쪽 끝·오른쪽 끝 해변에서
# 주변 2m가 모두 걸을 수 있고, 입장 스팟·사진 스팟·NPC·파라솔·깃발 배너와 떨어진 곳
def gcell(xu, yu):
    c, r = int((xu - X0) / CELL), int((yu - Y0) / CELL)
    return g.getpixel((c, r)) if 0 <= c < NC and 0 <= r < NR else 7


def in_poly(p, x, y):
    c = False
    j = len(p) - 1
    for i in range(len(p)):
        (xi, yi), (xj, yj) = p[i], p[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


_mv = lambda i, c: [(c[0] + TREE_MOVE.get(i, (0, 0))[0]) * U, (c[1] + TREE_MOVE.get(i, (0, 0))[1]) * U, 6]
far = trash['avoid'] + [[t[1], t[2], 5] for t in tri] + [_mv(a['parasol']['id'], a['parasol']['worldCenterM']) for a in MAP['beachAmenities']] \
    + [_mv(w['id'], w['worldCenterM']) for w in MAP['windbanners']]
bt = [[], []]
for yu in range(int(trash['box'][2]), int(trash['box'][3]) + 1, 2):
    for xu in range(int(trash['box'][0]), int(trash['box'][1]) + 1, 2):
        sx = 2052 + 16 * (xu - yu)
        side = 0 if 260 < sx < 1000 else 1 if 3100 < sx < 3840 else -1
        if side < 0 or not in_poly(bp, xu, yu):
            continue
        if any(gcell(xu + dx, yu + dy) != 0 for dx in (-6, -3, 0, 3, 6) for dy in (-6, -3, 0, 3, 6)):   # 1.5배 큰 쓰레기: 주변 3m
            continue
        if any((xu - a[0]) ** 2 + (yu - a[1]) ** 2 < a[2] ** 2 for a in far):
            continue
        if any(a[0] < xu < a[1] and a[2] < yu < a[3] for a in trash['avoidRect']):
            continue
        bt[side].append([xu, yu])
print('큰 쓰레기 후보', len(bt[0]), len(bt[1]))
# 조약돌 135개 (V1.3 pebble_rules: 하나씩 들기, 해변 안에서만, 해변 밖으로 나가면 마지막 해변 자리에 내려놓기)
# 그림 24종은 Chrome으로 4배(40px) 그린 webp를 PEB_DIR 에서 복사 (tools/build_v13_clean.py 설명 참고)
peb = []
for st in MAP['commemorativeStones']:
    a = os.path.basename(st['asset'])[7:-4]          # pebble_4_4.svg → 4_4
    xg, yg = st['worldCenterM'][0] * U, st['worldCenterM'][1] * U
    if 150 < xg < 165 and 174 < yg < 178.5:          # V1.3 날짜 글씨 돌(26.12.08)은 빼고 아래에서 새 날짜로 다시 놓음
        continue
    peb.append([st['id'][-3:], a, round(xg, 3), round(yg, 3), round(st.get('rotationDegrees', 0), 1)])
# !! 2026-12-25부터 글자는 WHALES — 이 도구를 돌린 뒤 tools/build_peb_text.py를 다시 돌릴 것 (아래 '12.25'는 그 도구의 바탕)
# 해변 날짜 글씨 '12.25' (2026-12-09 사용자 요청): 사람이 하나씩 놓은 것처럼 듬성듬성·조금씩 어긋나게, 돌 2배 크기(6번째 값 = 크기 배율)
# 글자는 옛 날짜처럼 화면에서 똑바로 서고, 줄은 화면 오른쪽 아래로 기울어짐(땅 x 방향). 크기는 화면 px(맵 1배, 게임 1칸 = 가로 16px)
import random, math
rnd_d = random.Random(20261225)
DATE_TXT, DATE_C, DATE_H, DATE_W, DATE_GAP, DATE_STEP, DATE_J = '12.25', (157.7, 176.0), 150.0, 90.0, 46.0, 33.0, 4.5
GLYPH = {   # 0~1 상자 안 획(위 0, 아래 1)
    '1': [[(0.15, 0.22), (0.55, 0.0), (0.55, 1.0)]],
    '2': [[(0.0, 0.25), (0.2, 0.04), (0.55, 0.0), (0.92, 0.12), (1.0, 0.35), (0.8, 0.58), (0.0, 1.0), (1.0, 1.0)]],
    '5': [[(1.0, 0.0), (0.08, 0.0), (0.0, 0.46), (0.5, 0.38), (0.92, 0.5), (1.0, 0.75), (0.75, 0.97), (0.3, 1.0), (0.0, 0.85)]],
}
adv = [DATE_W + DATE_GAP if c != '.' else DATE_GAP for c in DATE_TXT]
tot_w = sum(adv) - DATE_GAP
c0x, c0y = (DATE_C[0] - DATE_C[1]) * 16, (DATE_C[0] + DATE_C[1]) * 8
sx0, sy0 = c0x - tot_w / 2, c0y - tot_w / 4 - DATE_H / 2      # 줄 기울기 0.5 (땅 x 방향)
def s2g(px, py):  # 화면 px → 게임 칸
    return ((px / 16 + py / 8) / 2, (py / 8 - px / 16) / 2)
date_sc = []
u0 = 0.0
for ch, ad in zip(DATE_TXT, adv):
    if ch == '.':
        date_sc.append((sx0 + u0 + 6, sy0 + (u0 + 6) * 0.5 + DATE_H - 4))
    else:
        for stroke in GLYPH[ch]:
            pts = [(sx0 + u0 + px * DATE_W, sy0 + (u0 + px * DATE_W) * 0.5 + py * DATE_H) for px, py in stroke]
            seg = [(pts[i], pts[i + 1], math.dist(pts[i], pts[i + 1])) for i in range(len(pts) - 1)]
            tot = sum(q[2] for q in seg); n = max(2, round(tot / DATE_STEP))
            for k in range(n + 1):
                d = tot * k / n + (rnd_d.uniform(-5, 5) if 0 < k < n else 0)
                for a_, b_, l_ in seg:
                    if d <= l_ or (a_, b_, l_) == seg[-1]:
                        t = min(1, d / l_); x_ = a_[0] + (b_[0] - a_[0]) * t; y_ = a_[1] + (b_[1] - a_[1]) * t; break
                    d -= l_
                if any(math.dist((x_, y_), q) < DATE_STEP * 0.7 for q in date_sc):   # 획이 만나는 곳은 겹쳐 놓지 않음
                    continue
                date_sc.append((x_ + rnd_d.uniform(-DATE_J, DATE_J), y_ + rnd_d.uniform(-DATE_J, DATE_J) * 0.7))
    u0 += ad
date_st = [s2g(*q) for q in date_sc]
for i, (x_, y_) in enumerate(date_st):
    peb.append([f'd{i + 1:02d}', f'{rnd_d.randint(1, 4)}_{rnd_d.randint(1, 6)}', round(x_, 2), round(y_, 2), round(rnd_d.uniform(-40, 40), 1), round(rnd_d.uniform(0.85, 1.15), 2)])
print('날짜 돌', len(date_st))
dbad = [(round(x_, 1), round(y_, 1)) for x_, y_ in date_st if gcell(x_, y_) != 0 or not in_poly(bp, x_, y_)]
if dbad: print('!! 날짜 돌이 모래 밖', dbad)
# 조개껍질 48개(2026-12-03 2배): 조약돌처럼 들고 옮김 (2026-12-02 사용자 요청). 그림은 사천성 아이콘 가리비를 3색으로(shell_1~3, PEB_DIR 의 peb_shell_*.webp)
import random
rnd_ = random.Random(20261202)
shells = []
pc = [(q[2], q[3]) for q in peb]
far_s = trash['avoid'] + [[t[1], t[2], 5] for t in tri]
tries = 0
while len(shells) < 48 and tries < 40000:   # 2026-12-03 24 → 48개
    tries += 1
    xu = rnd_.uniform(trash['box'][0], trash['box'][1]); yu = rnd_.uniform(trash['box'][2], trash['box'][3])
    if not in_poly(bp, xu, yu) or gcell(xu, yu) != 0:
        continue
    if any((xu - a[0]) ** 2 + (yu - a[1]) ** 2 < a[2] ** 2 for a in far_s) or any(a[0] < xu < a[1] and a[2] < yu < a[3] for a in trash['avoidRect']):
        continue
    if any((xu - x) ** 2 + (yu - y) ** 2 < 36 for x, y in pc + [(s_[2], s_[3]) for s_ in shells]):
        continue
    shells.append([f's{len(shells) + 1:02d}', f'shell_{rnd_.randint(1, 3)}', round(xu, 2), round(yu, 2), round(rnd_.uniform(-25, 25), 1)])
peb += shells
print('조개껍질', len(shells))
if os.environ.get('PEB_DIR'):
    os.makedirs(os.path.join(OUT, 'peb'), exist_ok=True)
    for f in os.listdir(os.environ['PEB_DIR']):
        if f.startswith('peb_') and f.endswith('.webp'):
            src_, dst_ = os.path.join(os.environ['PEB_DIR'], f), os.path.join(OUT, 'peb', f[4:])
            if f.startswith('peb_shell'):
                shutil.copy(src_, dst_)
            else:   # 조약돌은 조금 더 진하게 (2026-12-03): 색 × 0.78, 채도 조금 올림
                from PIL import ImageEnhance
                t_ = Image.open(src_).convert('RGBA'); a_ = t_.getchannel('A')
                c_ = ImageEnhance.Color(t_.convert('RGB')).enhance(1.15).point(lambda v: int(v * .78))
                c_.putalpha(a_); c_.save(dst_, quality=92, method=6)
# 고양이가 올라가는 지붕 (2026-12-02): [지붕 가운데 x, y (u), 높이 z (게임 z 단위: 1m = 40px = 2.5), 바닥에서 뛰어오르는 자리 x, y (u)]
# 높이는 V1.3 건물 높이(worldSizeM 등). 뛰어오르는 자리는 건물 앞(y+) 1.2m
cof = {o['id']: o for o in co['obstacles']}
roofs = []
for fid, hm in [('buddy', 3.09), ('lodging_portal', 3.1), ('restaurant', 3.4), ('shop_gear', 6.78), ('arcade', 7.6), ('pshop', 4.08 * 0.7), ('classroom', 4.6)]:   # 아쿠아빌라 지붕은 물탱크라 고양이가 올라가지 않음
    pts = {'arcade': ARCADE_BOX, 'pshop': PSHOP_BOX, 'buddy': _brect(.6, .9, 5.9, 9.5)['outer']}[fid] if fid in ('arcade', 'pshop', 'buddy') else cof[fid]['polygonM'][0]['outer']
    x0_, x1_ = min(q[0] for q in pts), max(q[0] for q in pts); y0_, y1_ = min(q[1] for q in pts), max(q[1] for q in pts)
    cxm, cym = (x0_ + x1_) / 2, (y0_ + y1_) / 2
    roofs.append([round(cxm * U, 2), round(cym * U, 2), round(hm * 2.5, 2), round(cxm * U, 2), round((y1_ + 1.2) * U, 2)])
lob = [p for p in portals if p['id'] == 'lobby'][0]
out = {'cell': CELL, 'origin': [X0, Y0], 'cols': NC, 'rows': NR, 'grid': grid,
       'proj': {'OX': 2052, 'OY': 4, 'K': 16, 'R': 0.5, 'W': W, 'H': H, 'tile': T, 'tscale': SC, 'tcols': cols, 'trows': rows},
       'portals': portals, 'tri': tri, 'photo': photo, 'exits': exits, 'exitSpots': exitSpots, 'beanbags': bean, 'mats': mats, 'yoga': yoga, 'buddy': [round(v * U, 2) for v in (BUDDY_O[0], BUDDY_O[0] + 6.5, BUDDY_O[1], BUDDY_O[1] + 10.4)], 'npc': npc, 'trash': trash, 'bigTrash': bt, 'pebbles': peb, 'roofs': roofs, 'npcs': [],
       'spawn': {'x': 294, 'y': 326}, 'unitsPerM': U, 'source': 'WHALES Resort V1.3'}
json.dump(out, open(os.path.join(OUT, 'walk.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
if os.environ.get('GRID_CHECK'): g.point(lambda v: {0: 200, 1: 60, 2: 140, 3: 100, 4: 30, 7: 0}.get(v, 255)).save(os.environ['GRID_CHECK'])
print('tiles', cols, 'x', rows, '| grid', NC, 'x', NR, '| portals', len(portals), '| beanbags', len(bean), '| mats', len(mats))
