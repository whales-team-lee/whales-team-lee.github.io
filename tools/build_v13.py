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
co = J(os.path.join(I, 'collision_areas.json'))
for o in co['obstacles']:
    fill(d, o['polygonM'], 1 if o['kind'] == 'building' else 4)
# 수영장 물 칸은 맵 그림의 물 색으로 다시 정함 (V1.3 수영 구역은 네모라 둥근 모서리·테두리까지 물로 잡힘)
# 칸 안 9점 중 4점 이상이 물 색(파랑)이면 물. 물 높이는 데크(0.2m) 기준
def water_px(xm, ym):
    sx, sy = 2052 + 32 * (xm - ym), 4 + 16 * (xm + ym) - 40 * 0.2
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
            hit = sum(water_px((xu + (i + .5) / 3) / U, (yu + (j + .5) / 3) / U) for i in range(3) for j in range(3))
            nv = 2 if hit >= 4 else 0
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
grid =[''.join(chr(48 + v) for v in g.crop((0, r, NC, r + 1)).getdata()) for r in range(NR)]

# 입구: V1.3 입장 스팟 → 게임 방 이름
ROOM = {'lodging_portal': ('lobby', '안내'), 'classroom': ('classroom', '강의실'), 'shop_gear': ('rental', '스토어'),
        'restaurant': ('restaurant', '레스토랑'), 'yoga': ('yoga', '요가장'), 'pool_25m': ('pool50', '레인풀장'),
        'dive_boat': ('sea', '바다'), 'club_cottage_01': ('club1', '동호회 1'), 'club_cottage_02': ('club2', '동호회 2'),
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
    if f.startswith('club_cottage'):     # 동호회 입구는 테라스 계단에 붙어 있어 1m 앞(x+)으로
        at[0] += 1.0
    x, y = round(at[0] * U, 2), round(at[1] * U, 2)
    portals.append({'id': rid, 'type': 'scene', 'label': name, 'x': x, 'y': y, 'marker': f in mk})
    if f in mk:
        tri.append([rid, x, y, name, f in BLUE])
# 상점: 스토어와 같은 곳 (스토어 안 '상점' 버튼, 길찾기용)
st = [p for p in portals if p['id'] == 'rental'][0]
portals.append({**st, 'id': 'shop', 'label': '상점', 'marker': False})
# 파트너샵: 스토어 옆 2층 공사 중 건물(shop_2)의 '공사중' 입간판 바로 앞(y+ 1.2m)
fac = {f['id']: f for f in MAP['facilities']}
sg = [c for c in MAP['constructionEntranceSigns'] if c['facilityId'] == 'shop_2'][0]['worldCenterM']
px2, py2 = round(sg[0] * U, 2), round((sg[1] + 1.2) * U, 2)
portals.append({'id': 'shop2', 'type': 'scene', 'label': '파트너 샵', 'x': px2, 'y': py2, 'marker': True})
tri.append(['shop2', px2, py2, '파트너 샵', False])
flag = MAP['beachActivityFlag']
photo = {'x': flag['worldCenterM'][0] * U, 'y': flag['worldCenterM'][1] * U, 'r': flag['circleDiameterM'] / 2 * U}
# 길 끝 안내 (숙소·NEW 맵): 바닥 글씨 자리
exits = [{'id': r['exitId'], 'text': r['text'], 'x': r['worldCenterM'][0] * U, 'y': r['worldCenterM'][1] * U} for r in MAP['roadDirectionMarkings']]
# 길 끝(공사 차단대) 2m 앞: 숙소 길은 회색 입장 스팟(개인 홈피), 나머지는 다가가면 'NEW 맵은 준비중' 안내
lab = {r['exitId']: r for r in MAP['roadDirectionMarkings']}
exitSpots = []
for e in MAP['roadExitBarriers']:
    d = lab[e['id']]['outwardDirectionM']
    ex, ey = round((e['worldCenterM'][0] - d[0] * 2) * U, 2), round((e['worldCenterM'][1] - d[1] * 2) * U, 2)
    home = '숙소' in lab[e['id']]['text']
    exitSpots.append({'id': e['id'], 'kind': 'home' if home else 'new', 'x': ex, 'y': ey})
    if home:
        portals.append({'id': 'home', 'type': 'scene', 'label': '숙소(개인 홈피)', 'x': ex, 'y': ey, 'marker': True})
        tri.append(['home', ex, ey, '숙소(개인 홈피)', False])

seats = J(os.path.join(I, 'seating_points.json'))['seats']
FACE = {'y+': 'down', 'y-': 'up', 'x+': 'right', 'x-': 'left'}
bean = [{'id': s['id'], 'x': s['groundAnchorM'][0] * U, 'y': s['groundAnchorM'][1] * U, 'face': FACE.get(s.get('facing'), 'down')} for s in seats if s['kind'] == 'beanbag']
mats = [{'id': s['id'], 'x': s['positionM'][0] * U, 'y': s['positionM'][1] * U, 'z': s['positionM'][2] * U, 'face': FACE.get(s.get('facing'), 'down'), 'coach': s['kind'] == 'yoga_instructor'} for s in seats if s['kind'] != 'beanbag']
# 양옆 빈 줄에 더한 매트 6개 (tools/build_v13_clean.py 와 같은 자리: x 157.5m·170.5m × y 130.55·132.95·135.35m)
for k, (mx_, my_) in enumerate([(157.5, 130.55), (157.5, 132.95), (157.5, 135.35), (170.5, 130.55), (170.5, 132.95), (170.5, 135.35)]):
    mats.append({'id': f'mat_{13 + k}', 'x': mx_ * U, 'y': my_ * U, 'z': 0.258 * U, 'face': 'up', 'coach': False})
# 푸드코트 의자 8개: 앉기 (원형 테이블 의자처럼). 의자 바닥 중심, 테이블 쪽을 봄
fc = {p['id']: p['outer'] for p in fac['snack_bar']['collisionFootprintM']}
cen = lambda o: (sum(q[0] for q in o) / len(o), sum(q[1] for q in o) / len(o))
stools = []
for t in range(1, 5):
    tx, ty = cen(fc[f'{t}-table'])
    for s_ in (1, 2):
        sx_, sy_ = cen(fc[f'{t}-stool{s_}'])
        dx_, dy_ = tx - sx_, ty - sy_
        sxs, sys_ = dx_ - dy_, (dx_ + dy_) * .5    # 화면 방향으로 바꿔 얼굴 방향 정함
        face = ('right' if sxs > 0 else 'left') if abs(sxs) > abs(sys_) else ('down' if sys_ > 0 else 'up')
        stools.append({'id': f'stool-{t}-{s_}', 'x': round(sx_ * U, 3), 'y': round(sy_ * U, 3), 'face': face, 'stool': True})
bean += stools

yp = fac['yoga']['pavingRectM']        # 요가장 데크 [x, y, w, h] m → [x0, x1, y0, y1] u
yoga = [yp[0] * U, (yp[0] + yp[2]) * U, yp[1] * U, (yp[1] + yp[3]) * U]
# NPC 자리 (m). CLAUDE.md 8장: 최우수강사 강의실 앞, 프다져지 레인풀장(25m) 남쪽 데크(선베드 140.5·144.3 사이), 다이빙풀 안내 STA 풀 근처,
# 마필고수 해변(보트 가는 길), 로컬다이버 해변 물가(보트·사진 스팟과 떨어진 오른쪽)를 거닒
NPC_M = {'coach': (102.6, 139.4), 'judge': (142.4, 137.9), 'pools': (117.4, 139.6), 'mfg': (104.0, 84.0),
         'local': (118.0, 71.5), 'localArea': (112.0, 135.0, 70.6, 73.4)}
npc = {k: [round(v[0] * U, 2), round(v[1] * U, 2)] for k, v in NPC_M.items() if k != 'localArea'}
la = NPC_M['localArea']
npc['localArea'] = [la[0] * U, la[1] * U, la[2] * U, la[3] * U]

# 해변 쓰레기 (CLAUDE.md: 하루 10개 무작위, 1개당 진주 1). 그림은 V1.3 쓰레기, 콜라 캔은 브랜드 연상 무늬라 뺌
# 크기·기준점은 V1.3 맵에 놓인 그대로 (그림 512px × scale = 맵 px, 기준점 ax·ay 는 원본 px)
TK = {'plastic_crate': (0.109335945, 256, 378), 'shrimp_snack_bag': (0.04702149, 256, 403), 'discarded_bucket': (0.065449215, 255, 403),
      'pet_bottle': (0.06395508, 256, 374), 'black_plastic_bag': (0.088476555, 256, 428), 'discarded_tire': (0.14182617, 256, 349)}
os.makedirs(os.path.join(OUT, 'trash'), exist_ok=True)
tk = {}
for k, (sc, ax, ay) in TK.items():
    t = Image.open(os.path.join(SRC, '03_Props/02_Image_Based/Trash', k + '.png')).convert('RGBA')
    w = max(8, round(t.width * sc * 2))                         # 2배 해상도
    t.resize((w, round(t.height * w / t.width)), Image.LANCZOS).save(os.path.join(OUT, 'trash', k + '.webp'), quality=90, method=6)
    tk[k] = [round(t.width * sc, 2), round(t.height * sc, 2), round(ax * sc, 2), round(ay * sc, 2)]
beach = [r for r in MAP['regions'] if r['id'] == 'beach'][0]['polygonM'][0]['outer']
bp = [[round(q[0] * U, 2), round(q[1] * U, 2)] for q in beach[::2]]
xs, ys = [q[0] for q in bp], [q[1] for q in bp]
sea_tri = [t for t in tri if t[0] == 'sea'][0]
trash = {'kinds': tk, 'poly': bp, 'box': [min(xs), max(xs), min(ys), max(ys)],
         # 놓지 않는 곳: 바다 입장 스팟, 사진 스팟(깃발), 마필고수, 로컬다이버가 거니는 물가
         'avoid': [[sea_tri[1], sea_tri[2], 6], [photo['x'], photo['y'], photo['r'] + 4], [npc['mfg'][0], npc['mfg'][1], 3]],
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


far = trash['avoid'] + [[t[1], t[2], 5] for t in tri] + [[a['parasol']['worldCenterM'][0] * U, a['parasol']['worldCenterM'][1] * U, 6] for a in MAP['beachAmenities']] \
    + [[w['worldCenterM'][0] * U, w['worldCenterM'][1] * U, 6] for w in MAP['windbanners']]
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
    peb.append([st['id'][-3:], a, round(st['worldCenterM'][0] * U, 3), round(st['worldCenterM'][1] * U, 3), round(st.get('rotationDegrees', 0), 1)])
if os.environ.get('PEB_DIR'):
    os.makedirs(os.path.join(OUT, 'peb'), exist_ok=True)
    for f in os.listdir(os.environ['PEB_DIR']):
        if f.startswith('peb_') and f.endswith('.webp'):
            shutil.copy(os.path.join(os.environ['PEB_DIR'], f), os.path.join(OUT, 'peb', f[4:]))
lob = [p for p in portals if p['id'] == 'lobby'][0]
out = {'cell': CELL, 'origin': [X0, Y0], 'cols': NC, 'rows': NR, 'grid': grid,
       'proj': {'OX': 2052, 'OY': 4, 'K': 16, 'R': 0.5, 'W': W, 'H': H, 'tile': T, 'tscale': SC, 'tcols': cols, 'trows': rows},
       'portals': portals, 'tri': tri, 'photo': photo, 'exits': exits, 'exitSpots': exitSpots, 'beanbags': bean, 'mats': mats, 'yoga': yoga, 'npc': npc, 'trash': trash, 'bigTrash': bt, 'pebbles': peb, 'npcs': [],
       'spawn': {'x': lob['x'] + 3, 'y': lob['y']}, 'unitsPerM': U, 'source': 'WHALES Resort V1.3'}
json.dump(out, open(os.path.join(OUT, 'walk.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
if os.environ.get('GRID_CHECK'): g.point(lambda v: {0: 200, 1: 60, 2: 140, 3: 100, 4: 30, 7: 0}.get(v, 255)).save(os.environ['GRID_CHECK'])
print('tiles', cols, 'x', rows, '| grid', NC, 'x', NR, '| portals', len(portals), '| beanbags', len(bean), '| mats', len(mats))
