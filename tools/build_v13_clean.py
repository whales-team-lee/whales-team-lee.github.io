"""V1.3 맵 SVG에서 게임이 따로 그리는 것을 뺀 SVG 만들기 → 브라우저로 2배 PNG 그리기
빼는 것
- 입구 표식(entrance-markers): 게임이 떠서 도는 입구 스팟을 직접 그림
- 광장 가운데 크기 비교용 사람 그림 (원 + 몸통 + 다리 + 그림자, x=1540 근처)
- 주울 수 있는 쓰레기 14개와 그 그림자(collectible-trash-land-beach, shadow-trash-###): 게임이 하루 10개를 해변에 무작위로 놓음
- 조약돌 135개(commemorative-pebbles): 게임이 하나씩 그리고 들어서 옮김
- 숙소(개인홈피) 길 끝 공사중 차단대·라바콘(exit-south-east) (2026-12-03), 바닥 글씨 '숙소(개인홈피)'(2026-12-08: 길이 아쿠아빌라 앞에서 끝남)
- 다이빙 부이 핑크·민트 → 4개 모두 노랑·주황, 가깝게 한 줄 (2026-12-03), 해변 쪽으로 30% 당김 (2026-12-08)
더하는 것: 보트 물 그림자 진하게, 보트 지붕 FREEDIVE 글씨, 해변 앞 산호밭(V1.3 산호 소품 5종)
사용: ARCADE_SVG=<whales_arcade_v007.svg (움직이는 판, 2026-12-09부터)> AQUA_SVG=<원본보관/건물/아쿠아빌라_v005 (스카이로프트 map·shadow v005)> GBUY_SVG=<tools/build_groupbuy.py 출력> BUDDY_SVG=<tools/build_buddy.py 출력> python3 -I tools/build_v13_clean.py <V1.3.svg> <출력 clean.svg>

PNG 그리기 (macOS 미리보기 도구는 45MB SVG를 못 그려서 Chrome으로 그림):
  clean.svg 를 로컬 서버에 두고 같은 주소의 페이지 콘솔에서
    const i=new Image();i.src='/clean.svg';await i.decode();
    const c=document.createElement('canvas');c.width=4104*2;c.height=6408*2;
    c.getContext('2d').drawImage(i,0,0,c.width,c.height);
    c.toBlob(b=>{const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='clean_2x.png';a.click()},'image/png')
  → python3 tools/build_v13.py <WHALES_Resort_Final> clean_2x.png
"""
import re, sys, os

s = open(sys.argv[1], encoding='utf-8').read()

# 새 건물 테두리 (2026-12-09 사용자 요청): 오락실·아쿠아빌라의 연회색 모서리 선을 기존 건물(강의실·식당 #302F2C)과 같은 검정으로.
# 덧칠이 아니라 원본 SVG 의 선 색(·굵기)만 바꾼다. 지붕·바닥 돌 무늬 잔선, 네온, 창 반짝임, 수조 테두리(하늘색)는 그대로
INK = '#302F2C'
ARCADE_INK = {'#899aa4': '1.5', '#91a4af': '1.1', '#899da9': '1.1', '#8fa5b3': '1.1', '#8fa8b7': '1.1',   # 건물 모서리 · 창틀
              '#859eac': None, '#93a7b5': None, '#a0b2bf': None,                                      # 문
              '#8fa2af': None, '#6a8799': None,                                                        # 화면 틀
              '#516c7a': None, '#627b8a': None, '#182c38': None, '#8b9fac': None}                     # 조작대 · 버튼 받침
def ink(v, m):
    def f(mm):
        t = mm.group(0)
        c = re.search(r'stroke="(#[0-9A-Fa-f]{6})"', t)
        if not c or c.group(1) not in m:
            return t
        w = m[c.group(1)]
        t = t.replace(c.group(0), f'stroke="{INK}"')
        if w:
            t = re.sub(r'stroke-width="[0-9.]+"', f'stroke-width="{w}"', t)
        return t
    return re.sub(r'<[a-zA-Z][^>]*>', f, v)


def strip_group(s, gid):
    i = s.index('<g id="%s"' % gid)
    depth = 0
    for m in re.finditer(r'<g\b[^>]*?(/?)>|</g>', s[i:]):
        t = m.group(0)
        if t.startswith('</g'):
            depth -= 1
        elif not t.endswith('/>'):
            depth += 1
        if depth == 0:
            return s[:i] + s[i + m.end():]
    raise ValueError(gid)


s = strip_group(s, 'entrance-markers')
s = strip_group(s, 'collectible-trash-land-beach')
s = strip_group(s, 'commemorative-pebbles')
s = strip_group(s, 'exit-south-east')
s = strip_group(s, 'shadow-exit-south-east')
s = strip_group(s, 'road-label-exit-south-east')
# 다이빙 부이 (2026-12-03): 4개를 가깝게 한 줄로(6m 간격), 색은 노랑·주황만 (핑크·민트 없앰)
# 2026-12-08: 해변 쪽으로 30% 당김 (y=15 → 31.5, 물가에서 약 55m → 약 38m). 걸을 수 있는 얕은 바다(20m)보다 바깥
# 2026-12-23: 다시 y=15(약 55m)로. 부이는 이제 게임이 그림(index.html BUOY13, 그림 m13/buoy/) — 맵에는 넣지 않음(BUOY_IN_MAP)
BUOY_POS = [(35, 15), (43, 15), (51, 15), (59, 15)]   # 2026-12-23 B안: 8m 간격 (게임 BUOY13 = 이 값 × 2)
BUOY_IN_MAP = False
def grab_group(s, gid):
    i = s.index('<g id="%s"' % gid)
    depth = 0
    for m in re.finditer(r'<g\b[^>]*?(/?)>|</g>', s[i:]):
        t = m.group(0)
        if t.startswith('</g'):
            depth -= 1
        elif not t.endswith('/>'):
            depth += 1
        if depth == 0:
            return s[i:i + m.end()]
    raise ValueError(gid)
bsrc = {c: grab_group(s, 'buoy-' + c) for c in ('yellow', 'red')}
for c in ('mint', 'yellow', 'red', 'pink'):
    s = strip_group(s, 'buoy-' + c)
new_b = ''
for n, (bx, by) in enumerate(BUOY_POS):
    c = ('yellow', 'red')[n % 2]
    g = re.sub(r'<g id="buoy-%s" transform="translate\([^)]*\)" data-world-center="[^"]*"' % c,
               f'<g id="buoy-{n + 1}-{c}" transform="translate({2052 + 32 * (bx - by):.4f} {4 + 16 * (bx + by):.4f})" data-world-center="{bx},{by},0"', bsrc[c], 1)
    new_b += g
i = s.index('<g id="offshore-diving-buoys">') + len('<g id="offshore-diving-buoys">')
if BUOY_IN_MAP:
    s = s[:i] + new_b + s[i:]
s, n = re.subn(r'<ellipse id="shadow-trash-\d+"[^>]*/>', '', s)
assert n == 14, n
a = s.index('<ellipse cx="1540" cy="4916"')
b = s.index('<g id="resort-street-furniture">', a)
assert b - a < 1000, '사람 그림 범위가 예상과 다름'
s = s[:a] + s[b:]

# 보트 물 그림자 진하게 (0.17 → 0.32)
assert s.count('<g id="boat-water-shadows" opacity=".17"') == 1
s = s.replace('<g id="boat-water-shadows" opacity=".17"', '<g id="boat-water-shadows" opacity=".32"')

# 요가 매트: 2026-12-02에 더한 양옆 빈 줄 매트(데크 밖 바닥)는 2026-12-15 사용자 요청으로 모두 뺌 → 데크 위 원래 12개만

# 보트 지붕에 FREEDIVE 글씨 (2026-12-02, 12-03 지붕 가운데로). 지붕은 수평면: 글씨 가로 = 보트 길이 방향(-Y, 화면 (32,-16)), 세로 = +X (32,16)
for col in ('blue', 'orange'):
    i = s.index(f'<g id="{col}-canopy">')
    j = s.index('</g>', i)
    txt = ('<text x="0" y="0" text-anchor="middle" dominant-baseline="central" transform="translate(-19.8 -104.9) matrix(1 -0.5 1 0.5 0 0)" '
           'font-family="Arial Black, Arial, Helvetica, sans-serif" font-weight="900" font-size="25" letter-spacing="1.5" fill="#FFFFFF" '
           'stroke="#0B2A44" stroke-width="3" paint-order="stroke" stroke-linejoin="round">FREEDIVE</text>')
    s = s[:j] + txt + s[j:]

# 푸드코트 지붕 (2026-12-08): 회색 → 컨테이너 자기 색 (버거 빨강, 커피 브라운). 벽보다 조금 진하게
ROOF_COL = {'burger': ('#C23B3B', '#A83232', '#8E2828'), 'coffee': ('#7A5435', '#62432D', '#4F3624')}   # 윗면, 왼쪽 옆, 오른쪽 옆
for k, (top, left, right) in ROOF_COL.items():
    g = grab_group(s, f'{k}-roof')
    assert g.count('fill="#E5DED2"') == g.count('fill="#D4CBBD"') == g.count('fill="#C8BFB1"') == 1, k
    s = s.replace(g, g.replace('fill="#E5DED2"', f'fill="{top}"').replace('fill="#D4CBBD"', f'fill="{left}"').replace('fill="#C8BFB1"', f'fill="{right}"'), 1)

# 푸드코트 의자 (2026-12-08): 앉은 캐릭터가 탁자와 겹치지 않게 의자를 탁자에서 바깥으로 뗌
# 화면 가로로 탁자 가운데에서 64px(탁자 반지름 31 + 캐릭터 몸 절반 약 31 + 여유) 이상 떨어지게. tools/build_v13.py 앉는 자리·걷기 막힘과 같은 규칙(STOOL_T)
STOOL_T = 64
for t in range(1, 5):
    g = grab_group(s, f'table-{t}')
    base = re.search(r'<ellipse cx="([-\d.]+)" cy="([-\d.]+)" rx="16\.744', g)          # 탁자 받침 (바닥 높이 = cy + 3)
    tcx, tgy = float(base.group(1)), float(base.group(2)) + 3
    stools = re.findall(r'(<path d="M [-\d.]+ [-\d.]+ L [-\d.]+ [-\d.]+ A 14\.0289[^"]*"[^>]*/><ellipse cx="([-\d.]+)" cy="([-\d.]+)" rx="14\.0289[^>]*/>)', g)
    assert len(stools) == 2, (t, len(stools))
    ng = g
    for el, cx, cy in stools:
        vx, vy = float(cx) - tcx, float(cy) + 16 - tgy       # 의자 바닥 - 탁자 바닥 (화면 px)
        k = max(1, STOOL_T / abs(vx))
        ng = ng.replace(el, f'<g transform="translate({vx * (k - 1):.3f} {vy * (k - 1):.3f})">{el}</g>', 1)
    s = s.replace(g, ng, 1)

# 라바콘 크기 통일 (2026-12-08): 길 끝 라바콘 6개(그림 배율 0.0656)를 공사장 라바콘(1.44×0.0584 = 1.05×0.0801 ≈ 0.0841) 크기로
# 바닥 점(그룹 원점)은 그대로 두고 키움. 그림자 타원도 공사장 것과 같게(rx 11 → 12)
CONE_K = 0.0841 / 0.06558935
s, n = re.subn(r'transform="translate\((-8\.6\d+) (-18\.31\d+)\) scale\(0\.06558935 0\.06558935\)"',
               lambda m: f'transform="translate({float(m.group(1)) * CONE_K:.6f} {float(m.group(2)) * CONE_K:.6f}) scale(0.0841 0.0841)"', s)
assert n == 6, n
for ex in ('main-west', 'main-east', 'south-west'):
    g = grab_group(s, f'shadow-exit-{ex}')
    assert g.count('rx="11" ry="4"') == 2, ex
    s = s.replace(g, g.replace('rx="11" ry="4"', 'rx="12" ry="4"'), 1)

# 풀 정리 (2026-12-08 사용자 요청): 맵 전체에서 몬스테라(monstera_ground) 모두, 넓은잎 덤불(foliage_wide) 중 큰 것(그림 번호 0280 이상) 빼기
# 작은 넓은잎 덤불(0147~0211)·가는 풀(grass_lush)은 남김. tools/build_v13.py 의 PLANT_GONE 과 같은 규칙
def plant_gone(asset):
    m = re.match(r'(monstera_ground|foliage_wide)_(\d{4})', asset)
    return bool(m) and (m.group(1) == 'monstera_ground' or int(m.group(2)) >= 280)
_pg = [m.group(1) for m in re.finditer(r'<g id="((?:nature|landscape)-[\w-]+)"[^>]*data-asset="([^"]+)"', s) if plant_gone(m.group(2))]
for gid in _pg:
    s = s.replace(grab_group(s, gid), '', 1)
    if '<g id="shadow-%s"' % gid in s:
        s = strip_group(s, 'shadow-' + gid)
print('풀 정리', len(_pg), _pg)
# 2026-12-09 전광판(BB09, 77.5,127 m) 자리와 판 앞에 걸리는 야자 1·덤불 2 뺌 (tools/build_v13.py PSHOP_GONE 에도 같은 값)
BB09_GONE = ('nature-010', 'nature-047', 'nature-050')
for gid in BB09_GONE:
    s = s.replace(grab_group(s, gid), '', 1)
    if '<g id="shadow-%s"' % gid in s:
        s = strip_group(s, 'shadow-' + gid)

# 그 길 끝을 가리던 나무 한 쌍(nature-029, 125.5, 185.8 m)은 빈 잔디(147.0, 192.0 m: 파트너샵 길과 아래쪽 길 사이)로 옮김
# tools/build_v13.py(막힘)·tools/build_v13_occ.py(가림)도 같은 값(TREE_MOVE)을 씀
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
    'beach-set-01': (13.00, 19.50),
    'beach-set-01-mat': (13.00, 19.50),
    'beach-set-01-parasol': (13.00, 19.50),
    'beach-set-03': (4.00, 4.50),
    'beach-set-03-mat': (4.00, 4.50),
    'beach-set-03-parasol': (4.00, 4.50),
    'beach-set-06': (0.00, 8.50),
    'beach-set-06-mat': (0.00, 8.50),
    'beach-set-06-parasol': (0.00, 8.50),
    'beach-set-08': (0.00, 7.00),
    'beach-set-08-mat': (0.00, 7.00),
    'beach-set-08-parasol': (0.00, 7.00),
    'burger-a-frame': (-1.00, -2.40),   # 162.0,165.7 → 161.0,163.3 (2026-12-09 탁자·의자와 겹쳐 버거 컨테이너 왼쪽 옆으로)
}
# 2026-12-23 사용자: 단체사진 스팟 깃발(97.5, 94 m)을 보트 입장 스팟(76.5, 72.5 m)과 같은 줄, 오른쪽 8 m(84.5, 72.5 m)로. 게임 walk.json photo (169, 145)
# OLD=1 이면 옛 자리·옛 산호 (바뀐 곳만 맵 조각에 덮으려고 옛 그림과 비교할 때만)
OLD = os.environ.get('OLD') == '1'
# 2026-12-30: 깃발과 점선은 바닥에 굽지 않음(게임이 따로 그림, tools/photo_spot.py). 스팟은 산호 바다 앞 (97, 140)
s = strip_group(s, 'beach-activity-flag')
for gid, (dxm, dym) in TREE_MOVE.items():
    dxp, dyp = 32 * (dxm - dym), 16 * (dxm + dym)
    for g_ in (gid, 'shadow-' + gid):
        # 2026-12-09: 그림자 묶음은 transform 이 id 바로 뒤가 아니거나 없을 수 있음 → 그 묶음 머리 안에서 찾아 앞에 이동을 더함
        i_ = s.find(f'<g id="{g_}"')
        if i_ < 0:
            continue
        j_ = s.index('>', i_)
        head_ = s[i_:j_]
        if ' transform="' in head_:
            head_ = head_.replace(' transform="', f' transform="translate({dxp:.2f} {dyp:.2f}) ', 1)
        else:
            head_ += f' transform="translate({dxp:.2f} {dyp:.2f})"'
        s = s[:i_] + head_ + s[j_:]

# 오락실 (2026-12-08): 요가장 옆 1층 공사 중 건물(construction_yoga, 땅 180~192 × 128~140 m)을 빼고 WHALES 오락실 V007 정지 그림을 넣음
# 그림: WHALES_Arcade_V007.zip 의 whales_arcade_static_v007.svg (환경변수 ARCADE_SVG 로 경로). 원점(그림 310,340 px) = 건물 왼쪽 뒤 모서리
# 원점 (181.8, 131.0) m: 문 가운데(로컬 x 4.2)가 기존 공사장 진입로(x 186)와 맞고, 계단 끝(로컬 y 7.92)이 138.9 m → 진입로(139.8~)와 이어짐
# tools/build_v13.py(막힘·입구)·tools/build_v13_occ.py(가림)도 같은 원점(ARCADE_O)을 씀
# 빼낸 공사 중 건물은 레스토랑 맞은편으로 옮길 예정(다음 단계)이라 CONSTR_YOGA 에 보관
ARCADE_O = (181.8, 131.0)
CONSTR_YOGA = {}
for gid in ('placed-construction_yoga', 'shadow-construction_yoga', 'construction-a-frame-construction_yoga'):
    CONSTR_YOGA[gid] = grab_group(s, gid)
s = strip_group(s, 'shadow-construction_yoga')
s = strip_group(s, 'construction-a-frame-construction_yoga')
asv = ink(open(os.environ['ARCADE_SVG'], encoding='utf-8').read(), ARCADE_INK)
asv = asv[asv.index('>', asv.index('<svg')) + 1:asv.rindex('</svg>')]
asv = re.sub(r'<title>.*?</title>|<desc>.*?</desc>', '', asv, flags=re.S)
asv = re.sub(r'id="([^"]+)"', r'id="arcade-\1"', asv)
asv = re.sub(r'url\(#([^)]+)\)', r'url(#arcade-\1)', asv)
ax, ay = 2052 + 32 * (ARCADE_O[0] - ARCADE_O[1]), 4 + 16 * (ARCADE_O[0] + ARCADE_O[1])
arcade = f'<g id="placed-arcade" transform="translate({ax - 310:.2f} {ay - 340:.2f})" data-world-origin="{ARCADE_O[0]},{ARCADE_O[1]},0">{asv}</g>'
s = s.replace(CONSTR_YOGA['placed-construction_yoga'], arcade, 1)
# 오락실 뒤(북쪽)에 있는데 나중에 그려져 지붕을 덮는 나무·덤불 → 오락실보다 먼저 그리게 옮김
# (그림 둘레 안에 있고, 앞뒤 깊이 x+y 가 오락실 뒤 모서리보다 작은 것)
pa = s.index('<g id="placed-arcade"')
behind = []
for m in re.finditer(r'<g id="((?:nature|landscape)-\d+)" transform="((?:translate\([^)]*\) ?)+)', s[pa:]):
    tx = sum(float(v[0]) for v in re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2)))
    ty = sum(float(v[1]) for v in re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2)))
    if ax - 340 < tx < ax + 380 and ay - 420 < ty < ay + 260 and (ty - 4) / 16 < sum(ARCADE_O):
        behind.append(m.group(1))
for gid in behind:
    g = grab_group(s, gid)
    s = s.replace(g, '', 1)
    s = s.replace('<g id="placed-arcade"', g + '<g id="placed-arcade"', 1)
print('오락실 뒤 식물', len(behind))
# 오락실 계단(앞끝 y 138.9 m)과 기존 진입로 돌길(y 139.8 m~) 사이 잔디 틈 → 같은 돌길로 이음
def iso(xm, ym):
    return f'{2052 + 32 * (xm - ym):.1f},{4 + 16 * (xm + ym):.1f}'
# (2026-12-08) 이 다리는 아래 '건물 둘레 돌바닥'에서 길과 한 덩어리로 그림
ARCADE_BRIDGE = [(184.4, 138.4), (187.6, 138.4), (187.6, 140.6), (184.4, 140.6)]

# 공사 중 1층 건물 → 파트너샵 (2026-12-08 사용자 요청): 70%로 줄여 레스토랑 입구(126,172) 맞은편 큰길(south_walk) 건너 정원으로,
# 입구는 화면 오른쪽(x+)을 보게 좌우 뒤집음. 맵 왼쪽 끝(x - y ≥ -64)에 걸리지 않게 땅 129.5~137.9 × 183.5~191.9 m
# 문(x+ 면 가운데 y 187.7)에서 오른쪽으로 나와 북쪽 큰길로 이어지는 ㄱ자 돌길. 그 자리 정원 나무·덤불은 뺌 (사용자 확인)
# tools/build_v13.py(막힘·입구)·tools/build_v13_occ.py(가림)도 같은 값(PSHOP_O, PSHOP_K, PSHOP_PATH, PSHOP_SIGN)을 씀
PSHOP_O, PSHOP_K = (129.5, 183.5), 0.7
PSHOP_PATH = [(137.9, 186.1), (139.1, 186.1), (139.1, 181.6), (142.3, 181.6), (142.3, 189.3), (137.9, 189.3)]
PSHOP_SIGN = (139.2, 187.7)
PSHOP_CLEAR = [(128.7, 182.5, 138.7, 192.7), (137.5, 181.5, 143.1, 190.1)]   # 나무를 빼는 곳 (x0, y0, x1, y1)
def _cxy(xm, ym):
    return 2052 + 32 * (xm - ym), 4 + 16 * (xm + ym)
_ox, _oy = _cxy(180, 128)
_nx, _ny = _cxy(*PSHOP_O)
_tf = f'translate({_nx:.2f} {_ny:.2f}) scale({-PSHOP_K} {PSHOP_K}) translate({-_ox} {-_oy})'
_b = CONSTR_YOGA['placed-construction_yoga']
_b = _b.replace('<g id="placed-construction_yoga" transform="translate(3716 4932)"',
                f'<g id="placed-construction_yoga" transform="{_tf} translate(3716 4932)"', 1)
assert _tf in _b
s = s.replace(arcade, arcade + _b, 1)   # 같은 층(물체 층)에 다시 넣음
_sh = CONSTR_YOGA['shadow-construction_yoga'].replace('<g id="shadow-construction_yoga"', f'<g id="shadow-construction_yoga" transform="{_tf}"', 1)
_sg = CONSTR_YOGA['construction-a-frame-construction_yoga']
_sx, _sy = _cxy(*PSHOP_SIGN)
_sg = re.sub(r'<g id="construction-a-frame-construction_yoga" transform="translate\([^)]*\)"',
             f'<g id="construction-a-frame-pshop" transform="translate({_sx:.3f} {_sy:.3f})"', _sg, 1)
_sg = _sg.replace('id="construction-a-frame-construction_yoga-', 'id="construction-a-frame-pshop-')
# 정원 나무·덤불·바위 빼기 (바닥 자리 = 그림의 translate 합, 맵 좌표로 되돌려 봄)
def _w(tx, ty):
    a, b = (tx - 2052) / 32, (ty - 4) / 16
    return (a + b) / 2, (b - a) / 2
PSHOP_GONE = []
for m in re.finditer(r'<g id="((?:nature|landscape)-[\w-]+)" transform="((?:translate\([^)]*\) ?)+)', s):
    tr = re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2))
    xm, ym = _w(sum(float(v[0]) for v in tr), sum(float(v[1]) for v in tr))
    if any(x0 <= xm <= x1 and y0 <= ym <= y1 for x0, y0, x1, y1 in PSHOP_CLEAR):
        PSHOP_GONE.append(m.group(1))
for gid in PSHOP_GONE:
    s = s.replace(grab_group(s, gid), '', 1)
    if '<g id="shadow-%s"' % gid in s:     # 그림자도 같이 (2026-12-09)
        s = strip_group(s, 'shadow-' + gid)
print('파트너샵 자리 나무 뺌', len(PSHOP_GONE), PSHOP_GONE)
# 돌길: 채우기는 큰길 안까지, 테두리 선은 큰길에 닿는 윗변을 빼고 그림
_pp = ' L'.join('%.1f,%.1f' % _cxy(*q) for q in PSHOP_PATH)
_edge = ' L'.join('%.1f,%.1f' % _cxy(*q) for q in PSHOP_PATH[3:] + PSHOP_PATH[:3])
# (2026-12-08) 돌길은 아래 '건물 둘레 돌바닥'에서 길과 한 덩어리로 그림. 여기서는 그림자만
_wi = s.index('<g id="walkways"')
_we = s.index('/>', _wi) + 2
s = s[:_we] + _sh + s[_we:]
s = s.replace(_b, _b + _sg, 1)
# 건물 뒤(앞뒤 깊이 x+y 가 건물 뒤 모서리보다 작은) 나무가 나중에 그려져 지붕에 겹침 → 건물보다 먼저
_pb = s.index('<g id="placed-construction_yoga"')
_behind = []
for m in re.finditer(r'<g id="((?:nature|landscape)-[\w-]+)" transform="((?:translate\([^)]*\) ?)+)', s[_pb:]):
    tr = re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2))
    tx, ty = sum(float(v[0]) for v in tr), sum(float(v[1]) for v in tr)
    if _nx - 300 < tx < _nx + 300 and _ny - 250 < ty < _ny + 300 and sum(_w(tx, ty)) < sum(PSHOP_O) + 1:
        _behind.append(m.group(1))
for gid in _behind:
    g = grab_group(s, gid)
    s = s.replace(g, '', 1)
    s = s.replace('<g id="placed-construction_yoga"', g + '<g id="placed-construction_yoga"', 1)
print('파트너샵 뒤 식물', _behind)

# 레스토랑 앞 길 끝 'NEW 맵 (준비중)' 바닥 글씨 (2026-12-08 사용자 요청): 길 가장자리 쪽(y 178.9)에 있어 나무에 가려짐 → 길 가운데(y 179.85)로
_dy = 179.85 - 178.9
_sw = grab_group(s, 'road-label-exit-south-west')
_m = re.match(r'<g id="road-label-exit-south-west" transform="matrix\(32 16 -32 16 ([-\d.]+) ([-\d.]+)\)"', _sw)
_sw2 = _sw.replace(_m.group(0), f'<g id="road-label-exit-south-west" transform="matrix(32 16 -32 16 {float(_m.group(1)) - 32 * _dy:.5f} {float(_m.group(2)) + 16 * _dy:.5f})"', 1)
s = s.replace(_sw, _sw2, 1)

# 아쿠아빌라 (2026-12-08 사용자 요청): 푸드코트 옆, 원래 숙소 가는 길(south_walk 동쪽) 끝 앞 잔디밭 → 숙소(개인 홈피)
# 그림: 스카이로프트 v005 (아래 2026-12-19 설명, 환경변수 AQUA_SVG 폴더)
# 그림 원점 = SVG 좌표 (450, 345) (viewBox 가 y -110 부터라 PNG 로는 450, 455) = 땅 모서리 (0,0), 땅 기단은 -0.2 ~ 12.2 m
# → 맵 187.8~200.2 × 164.4~176.8 m: 커피 컨테이너(x ~177)와 약 11 m 띄움, 앞(y+)은 숙소 길 윗가장자리(y ~177)
# 문은 왼쪽(y+) 면 계단(로컬 x 4.95~6.95 → 맵 x 192.9~194.9)이 숙소 길로 바로 나옴. 길은 아쿠아빌라 오른쪽 끝(x 201)에서 마감(그 너머 길은 잔디로 덮음)
# tools/build_v13.py(막힘·입구)·tools/build_v13_occ.py(가림)도 같은 값(AQUA_O)을 씀
# 2026-12-09 사용자 요청: 전광판(billboard_01, y 154.5) 줄 바로 앞까지 뒤로 옮김 → 땅 186.8~199.2 × 156.3~168.7 m
# 문 계단(V022 맵 그림에서 잰 가운데 로컬 x 7.0 → 맵 x 194.0) 앞에서 숙소 길(y 176~)까지 돌길(AQUA_PATH)로 이음 (오락실 진입로처럼), 입구 스팟은 계단 가운데 앞
# 2026-12-16 사용자 결정: 이 자리에는 공동구매 샵(GROUP BUY, tools/build_groupbuy.py 로 그린 SVG, 환경변수 GBUY_SVG)을 놓고,
# 아쿠아빌라는 같은 줄(y 156.5, 앞면 줄 맞춤) 오른쪽으로 옮김 → 땅 204.8~217.2 m. 숙소 길은 아쿠아빌라 문 앞(x 213.4)까지 다시 이음
GBUY_O = (187.0, 156.5)
GBUY_PATH = [(189.7, 169.5), (192.5, 169.5), (192.5, 179.5), (189.7, 179.5)]    # 샵 문 가운데 x 191.1
AQUA_O = (205.0, 156.5)
AQUA_PATH = [(210.6, 169.5), (213.4, 169.5), (213.4, 179.5), (210.6, 179.5)]    # 문 앞 돌바닥 → 숙소 길 (길 안까지 들어가 틈 없게)
AQUA_CLEAR = [(186.3, 155.8, 199.7, 169.2), (189.0, 168.8, 196.0, 176.0), (203.0, 154.8, 218.9, 170.8), (210.0, 168.8, 214.0, 177.2)]   # 건물 자리, 진입로 자리
ROAD_END_X = 213.4   # 숙소 길은 진입로 오른쪽 가장자리에서 끝 (한 줄로 이어지게, 2026-12-09)
ROAD_BOT, AQUA_R = 182.5, 1.0   # 그 자리 숙소 길 아래 가장자리(원본 길 좌표), 둥글기 반지름
def road_top(x):     # 숙소 길 위 가장자리: 원본 길은 x 182~198 에서 조금 비스듬함
    return 176.64 + (min(x, 197.87) - 182.35) / 15.52 * 0.86
_ad = os.environ['AQUA_SVG']
def _inner(fn, pre):
    v = open(os.path.join(_ad, fn), encoding='utf-8').read()
    v = v[v.index('>', v.index('<svg')) + 1:v.rindex('</svg>')]
    v = re.sub(r'<title>.*?</title>|<desc>.*?</desc>|<metadata>.*?</metadata>', '', v, flags=re.S)   # metadata: v005 의 c2pa 표식(이름공간이 맵에 없어 그림이 깨짐)
    v = re.sub(r'id="([^"]+)"', r'id="%s\1"' % pre, v)
    v = re.sub(r'url\(#([^)]+)\)', r'url(#%s\1)' % pre, v)
    v = re.sub(r'href="#([^"]+)"', r'href="#%s\1"' % pre, v)
    v = v.replace('xlink:href=', 'href=')   # 맵 SVG 에는 xlink 이름공간이 없음
    return v
_qx, _qy = 2052 + 32 * (AQUA_O[0] - AQUA_O[1]), 4 + 16 * (AQUA_O[0] + AQUA_O[1])
# 2026-12-19 새 아쿠아빌라 '스카이로프트' v005(코드 그림, 맵 규격 그대로 12×12m): AQUA_SVG 폴더의
#   aqua_villa_sky_loft_map_v005.svg(건물+실내 합본, 테라스 화분·뒤 난간 순서·선베드 폭은 원본보관/건물/아쿠아빌라_v005/add_pots.py 로 고친 것)와
#   aqua_villa_sky_loft_shadow_v005.svg 를 씀 (유리창·삼지창은 add_glass.py, 2026-12-20부터 옛 V022 길은 지움 — 원본은 원본보관/_안씀/). 그림 원점 = (440, 286) = 땅 뒤쪽 꼭짓점. 문 가운데 x 7.0 m 로 옛 그림과 같아 돌길·입구는 그대로
AQUA_NEW = True
aqua = f'<g id="placed-aquavilla" transform="translate({_qx - 440:.2f} {_qy - 286:.2f})" data-world-origin="{AQUA_O[0]},{AQUA_O[1]},0">{_inner("aqua_villa_sky_loft_map_v005.svg", "aqua-")}</g>'
_s2 = grab_group(s, 'placed-shop_2')
_gx, _gy = 2052 + 32 * (GBUY_O[0] - GBUY_O[1]), 4 + 16 * (GBUY_O[0] + GBUY_O[1])
_gv = open(os.environ['GBUY_SVG'], encoding='utf-8').read()     # 그림 원점 = (400, 250) (tools/build_groupbuy.py ORX, ORY)
_gv = _gv[_gv.index('>', _gv.index('<svg')) + 1:_gv.rindex('</svg>')]
_gv = re.sub(r'url\(#([^)]+)\)', r'url(#gbuy-\1)', re.sub(r'id="([^"]+)"', r'id="gbuy-\1"', _gv))
gbuy = f'<g id="placed-groupbuy" transform="translate({_gx - 400:.2f} {_gy - 250:.2f})" data-world-origin="{GBUY_O[0]},{GBUY_O[1]},0">{_gv}</g>'
s = s.replace(_s2, _s2 + gbuy + aqua, 1)     # 같은 물체 층 (샵이 뒤, 아쿠아빌라가 앞)
_ash = f'<g id="shadow-aquavilla" transform="translate({_qx - 440:.2f} {_qy - 286:.2f})">{_inner("aqua_villa_sky_loft_shadow_v005.svg", "aquash-")}</g>'
_wi = s.index('<g id="walkways"')
_we = s.index('/>', _wi) + 2
s = s[:_we] + _ash + s[_we:]
# 아쿠아빌라 뒤(앞뒤 깊이가 땅 뒤 모서리보다 작은) 나무·화분이 나중에 그려져 겹치면 → 먼저 그림
_pa = s.index('<g id="placed-aquavilla"')
_ab = []
for m in re.finditer(r'<g id="((?:nature|landscape|streetlamp)-[\w-]+)" transform="((?:translate\([^)]*\) ?)+)', s[_pa:]):
    tr = re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2))
    tx, ty = sum(float(v[0]) for v in tr), sum(float(v[1]) for v in tr)
    if (_qx - 420 < tx < _qx + 420 and _qy - 450 < ty < _qy + 420 and (sum(_w(tx, ty)) < sum(AQUA_O) + 1 or _w(tx, ty)[1] < AQUA_O[1] - 1)) or (
            _gx - 420 < tx < _gx + 420 and _gy - 450 < ty < _gy + 420 and sum(_w(tx, ty)) < sum(GBUY_O) + 1):
        _ab.append(m.group(1))
for gid in _ab:
    g = grab_group(s, gid)
    s = s.replace(g, '', 1)
    s = s.replace('<g id="placed-groupbuy"', g + '<g id="placed-groupbuy"', 1)
print('아쿠아빌라 뒤 식물', _ab)
_gone = []
for m in re.finditer(r'<g id="((?:nature|landscape|streetlamp)-[\w-]+)" transform="((?:translate\([^)]*\) ?)+)', s):
    tr = re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2))
    xm, ym = _w(sum(float(v[0]) for v in tr), sum(float(v[1]) for v in tr))
    if any(x0 <= xm <= x1 and y0 <= ym <= y1 for x0, y0, x1, y1 in AQUA_CLEAR):
        _gone.append(m.group(1))
for gid in _gone:
    s = s.replace(grab_group(s, gid), '', 1)
    if '<g id="shadow-%s"' % gid in s:     # 뺀 나무 그림자가 잔디에 남던 것 (2026-12-09)
        s = strip_group(s, 'shadow-' + gid)
if AQUA_NEW:   # 2026-12-19 사용자: 새 아쿠아빌라(낮은 2층)는 뒤 야자수 두 그루가 지붕 위로 보여서 뺌 (tools/build_v13.py 도 밑동 막힘을 풂)
    for gid in ('nature-021', 'nature-023'):
        s = s.replace(grab_group(s, gid), '', 1)
        if '<g id="shadow-%s"' % gid in s:
            s = strip_group(s, 'shadow-' + gid)
        _gone.append(gid)
print('아쿠아빌라 자리 나무 뺌', _gone)
_pp = ' L'.join('%.1f,%.1f' % _cxy(*q) for q in AQUA_PATH)
_edge = [' L'.join('%.1f,%.1f' % _cxy(*q) for q in seg) for seg in ((AQUA_PATH[0], AQUA_PATH[3]), (AQUA_PATH[1], AQUA_PATH[2]))]
_path = ''   # (2026-12-08) 문 앞 틈은 아래 '건물 둘레 돌바닥' 안에 들어감
_wi = s.index('<g id="walkways"')
_we = s.index('/>', _wi) + 2
# 숙소 길 마감: x 201 너머 길(동쪽 끝까지 이어지던 부분)을 잔디로 덮고, 끊긴 자리에 길 테두리 선
def _arc(cx, cy, a0, a1, r=None, n=8):
    r = AQUA_R if r is None else r
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
def _d(pts, close=True):
    return 'M' + ' L'.join('%.1f,%.1f' % _cxy(*q) for q in pts) + (' Z' if close else '')
import math
_r, _xe = AQUA_R, ROAD_END_X
# 숙소 길 끝 잔디 덮개: 진입로 오른쪽 가장자리(x 195.4)부터 덮고, 아래 모서리는 둥글게 남김
_cov = [(_xe, 176.2), (226, 176.2), (226, 183.4), (_xe - _r, 183.4)] + _arc(_xe - _r, ROAD_BOT - _r, 90, 0) + [(_xe, 176.2)]
_path += f'<path id="aqua-road-end-grass" d="{_d(_cov)}" fill="url(#terrain-grass)" stroke="none"/>'
# 안쪽 꺾인 곳 3군데(진입로↔숙소 길 왼쪽, 진입로↔건물 둘레 돌바닥 양쪽)는 돌로 둥글게 채움
_fil = []
for _a, _b, _ab_y, _end in ((GBUY_PATH[0][0], GBUY_PATH[1][0], GBUY_O[1] + 13.5, False), (AQUA_PATH[0][0], AQUA_PATH[1][0], AQUA_O[1] + 13.7, True)):   # _ab_y = 건물 둘레 돌바닥 아래 가장자리
    _fil += [((_a, road_top(_a)), _arc(_a - _r, road_top(_a) - _r, 0, 90)),
             ((_a, _ab_y), _arc(_a - _r, _ab_y + _r, -90, 0)),
             ((_b, _ab_y), _arc(_b + _r, _ab_y + _r, 180, 270))]
    if not _end:      # 길이 오른쪽으로 더 이어지는 샵 진입로는 오른쪽 안쪽 모서리도 둥글게
        _fil.append(((_b, road_top(_b)), _arc(_b + _r, road_top(_b) - _r, 180, 90)))
for c_, a_ in _fil:
    _path += f'<path d="{_d([c_] + a_)}" fill="url(#natural_stone_warm_v001)" stroke="none"/>'
_edges = [_arc(_xe - _r, ROAD_BOT - _r, 0, 90)] + [a_ for c_, a_ in _fil]
_edges[0] = [(_xe, 176.6)] + _edges[0]
_path += ''.join(f'<path d="{_d(e_, False)}" fill="none" stroke="#C0B29D" stroke-width="1.5" stroke-linecap="round"/>' for e_ in _edges)
s = s[:_we] + _path + s[_we:]

# 건물 둘레 돌바닥 (2026-12-08 사용자 요청): 강의실처럼 새 건물 세 채(오락실·파트너샵·아쿠아빌라) 둘레에 사방 1.5 m 돌바닥.
# 모서리는 길과 같은 둥글기(0.65 m). 길·진입로와 한 덩어리로 보이게: 모든 조각의 테두리(굵기 2)를 먼저 그리고
# 그 위에 채우기만 다시 깔아 겹친 곳 안쪽 선은 덮이고 바깥 가장자리 선만 남게 함. 걷기 칸은 잔디·돌길 모두 걸을 수 있어 그대로
APRON_M = 1.5
APRON_BOX = {'arcade': (ARCADE_O[0], ARCADE_O[1], ARCADE_O[0] + 8.4, ARCADE_O[1] + 6.5),
             'pshop': (PSHOP_O[0], PSHOP_O[1], PSHOP_O[0] + 8.4, PSHOP_O[1] + 8.4),
             'gbuy': (GBUY_O[0], GBUY_O[1], GBUY_O[0] + 12, GBUY_O[1] + 12),
             'aqua': (AQUA_O[0] - 0.2, AQUA_O[1] - 0.2, AQUA_O[0] + 12.2, AQUA_O[1] + 12.2)}
def _rrect(x0, y0, x1, y1, r=0.65, n=6):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(n + 1):
            t = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts
import math
_pieces = [_rrect(x0 - APRON_M, y0 - APRON_M, x1 + APRON_M, y1 + APRON_M) for x0, y0, x1, y1 in APRON_BOX.values()]
_pieces += [ARCADE_BRIDGE, PSHOP_PATH, GBUY_PATH, AQUA_PATH]
_ad_ = ' '.join('M' + ' L'.join('%.1f,%.1f' % _cxy(*q) for q in pc) + ' Z' for pc in _pieces)
_wi = s.index('<g id="walkways"')
_ps = s.index('<path', _wi)
_pe = s.index('/>', _ps) + 2
_wd = re.search(r'\sd="([^"]+)"', s[_ps:_pe]).group(1)
_st = 'fill="url(#natural_stone_warm_v001)"'
_new = (f'<path d="{_wd}" fill="none" stroke="#C0B29D" stroke-width="2" stroke-linejoin="round"/>'
        f'<path id="building-aprons-edge" d="{_ad_}" fill="none" stroke="#C0B29D" stroke-width="2" stroke-linejoin="round"/>'
        f'<path d="{_wd}" {_st} stroke="none" fill-rule="evenodd"/>'
        f'<path id="building-aprons" d="{_ad_}" {_st} stroke="none"/>')
s = s[:_ps] + _new + s[_pe:]
print('건물 둘레 돌바닥', list(APRON_BOX))

# 버디 매칭방 (2026-12-17 사용자 결정): 동호회 2채 자리(x 106.75~113.25, y 152.75~167.25 m) 가운데. 동호회는 나중에 동호회 거리로.
# 그림: tools/build_buddy.py (환경변수 BUDDY_SVG), 그림 원점 = (350, 150). tools/build_v13.py·build_v13_occ.py 의 BUDDY_O 와 같은 값
# 지붕은 불투명이라, 안에 들어가면 비쳐 보이게 맵 바탕에서는 숨기고(visibility) 게임이 따로 그림. 전체 지도 그림에는 build_v13_occ.py 가 얹음
BUDDY_O = (106.75, 154.8)
_bx, _by = _cxy(*BUDDY_O)
_bv = open(os.environ['BUDDY_SVG'], encoding='utf-8').read()
_bv = _bv[_bv.index('>', _bv.index('<svg')) + 1:_bv.rindex('</svg>')].replace('<defs></defs>', '')
_rf = grab_group(_bv, 'buddy-roof')
_bv = _bv.replace(_rf, f'<g visibility="hidden">{_rf}</g>', 1)
s = s.replace(grab_group(s, 'placed-club_cottage_01'), f'<g id="placed-buddy" transform="translate({_bx - 350:.2f} {_by - 150:.2f})">{_bv}</g>', 1)
s = strip_group(s, 'placed-club_cottage_02')
def _bp(*q):
    return ' '.join('%.2f,%.2f' % _cxy(BUDDY_O[0] + x, BUDDY_O[1] + y) for x, y in q)
_bs = (f'<g id="shadow-buddy" opacity="0.17"><polygon points="{_bp((0, 0), (6.7, 0), (6.7, .9), (8.7, .9), (8.7, 9.5), (6.7, 9.5), (6.7, 10.4), (0, 10.4))}" fill="#29402D"/>'
       f'<polygon points="{_bp((7.14, -.35), (8.3, -.35), (8.3, 1.45), (7.14, 1.45))}" fill="#29402D" opacity=".7"/></g>')
s = s.replace(grab_group(s, 'shadow-club_cottage_01'), _bs, 1)
s = strip_group(s, 'shadow-club_cottage_02')
print('버디 매칭방', BUDDY_O)

# 전광판 하나 더 (2026-12-08 사용자 요청, 12-09 길 건너편 왼쪽 잔디로 옮김): 강의실 왼쪽 옆길(위에서 내려오는 길) 건너편 잔디에, 푸드코트 쪽 전광판(billboard_01, 8×4.5 m)과
# 같은 크기·같은 그림, 화면 오른쪽(+x)을 보게 좌우 뒤집음. 판은 y 방향(길과 나란히). 걷기 막힘·가림은 tools/build_v13.py·build_v13_occ.py 의 BB09 와 같은 값
BB09 = (77.5, 127.0)   # 판 가운데 땅 자리 (m)
def _span(s, j):
    d = 0
    for m in re.finditer(r'<(/?)g\b[^>]*?(/?)>', s[j:]):
        if m.group(1):
            d -= 1
            if d == 0:
                return j + m.end()
        elif not m.group(2):
            d += 1
_b1 = s.rfind('<g', 0, s.index('id="billboard_01"'))
_b1g = s[_b1:_span(s, _b1)]
_B1 = (2052 + 32 * (170 - 154.5), 4 + 16 * (170 + 154.5))
_BX, _BY = 2052 + 32 * (BB09[0] - BB09[1]), 4 + 16 * (BB09[0] + BB09[1])
_inner9 = _b1g[_b1g.index('>') + 1:-len('</g>')].replace('billboard_01', 'billboard_09')
# 판 전체를 좌우로 뒤집으면 광고 그림 글씨도 뒤집힘 → 그림 면만 다시 뒤집어 바로 읽히게 (판 가로 8 m)
_inner9 = re.sub(r'(<g id="billboard_09-photo-plane" transform="matrix\([^)]*\))"', r'\1 matrix(-1 0 0 1 8 0)"', _inner9)
assert 'matrix(-1 0 0 1 8 0)' in _inner9
_g9 = f'<g xmlns:xlink="http://www.w3.org/1999/xlink" id="billboard_09" transform="translate({_BX:.2f} {_BY:.2f}) scale(-1 1)">{_inner9}</g>'
# 그림자: billboard_01 그림자를 같은 방식으로 뒤집어 옮김
_sh1 = s.index('<g id="shadow-billboard_01"')
_sh1g = s[_sh1:_span(s, _sh1)]
_sh9 = (f'<g id="shadow-billboard_09" transform="translate({_BX:.2f} {_BY:.2f}) scale(-1 1) translate({-_B1[0]:.2f} {-_B1[1]:.2f})"'
        + _sh1g[len('<g id="shadow-billboard_01"'):].replace('billboard_01', 'billboard_09'))
s = s[:_sh1] + _sh9 + s[_sh1:]
# 건물 층(mobile-dummies) 안 앞뒤 깊이 자리에 넣기
_md = s.index('<g id="mobile-dummies"')
_mde = _span(s, _md)
_pos = None
for m in re.finditer(r'<g id="([^"]+)" transform="([^"]+)"', s[_md + 10:_mde]):
    ty = sum(float(b_) for _, b_ in re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2)))
    if ty > _BY:
        _pos = _md + 10 + m.start(); break
s = s[:_pos] + _g9 + s[_pos:]
# 판 뒤(깊이가 판보다 작은)에 있으면서 화면에서 판과 겹치는 식물은 판보다 먼저 그리게 건물 층으로 옮김
_bb9 = (_BX - 140, _BX + 140, _BY - 320, _BY + 70)
_mv9 = []
for m in list(re.finditer(r'<g id="((?:nature|landscape)-[^"]+)" transform="([^"]+)"', s)):
    pass
_pl = s.index('<g id="landscape-rocks-flowerpots-and-tropical-plants"')
_ple = _span(s, _pl)
_cands = []
for m in re.finditer(r'<g id="((?:nature|landscape)-[^"]+)" transform="([^"]+)"', s[_pl:_ple]):
    tr = re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2))
    tx = sum(float(a_) for a_, _ in tr); ty = sum(float(b_) for _, b_ in tr)
    if ty < _BY and _bb9[0] - 60 < tx < _bb9[1] + 60 and _bb9[2] < ty < _bb9[3]:
        _cands.append(m.group(1))
for gid in _cands:
    a_ = s.index(f'<g id="{gid}"'); b_ = _span(s, a_); g = s[a_:b_]
    s = s[:a_] + s[b_:]
    k = s.index('<g xmlns:xlink="http://www.w3.org/1999/xlink" id="billboard_09"')
    s = s[:k] + g + s[k:]
    _mv9.append(gid)
print('전광판 billboard_09', BB09, '판 뒤로 옮긴 식물', _mv9)

# 나무·돌 그리는 순서 정리 (2026-12-08 사용자 요청 '겹쳐진 나무와 돌 정비'):
# V1.3 식물 층(landscape-rocks-flowerpots-and-tropical-plants)은 앞뒤 깊이 순서가 아니라 뒤쪽 나무·돌이 앞 나무를 덮는 곳이 있었고,
# 새 건물 뒤로 옮긴 식물(건물 층)보다 그 뒤에 있는 식물이 나중에 그려져 앞 나무를 덮었음.
# → ① 건물 층으로 옮긴 식물과 화면에서 겹치면서 더 뒤에 있는 식물도 같이 그 앞으로 옮기고 ② 두 층 모두 땅 자리(화면 y) 순서로 그림
def _kids(s, gid):
    j = s.index(f'<g id="{gid}"')
    k = s.index('>', j) + 1
    out, d, st = [], 0, None
    for m in re.finditer(r'<(/?)(\w+)([^>]*?)(/?)>', s[k:]):
        if m.group(1):
            if d == 0:
                break
            d -= 1
            if d == 0:
                out.append((st, k + m.end()))
        else:
            if d == 0:
                st = k + m.start()
                if m.group(4):
                    out.append((st, k + m.end())); continue
            if not m.group(4):
                d += 1
    return out
def _info(g):
    m = re.match(r'<g id="([^"]+)" transform="([^"]+)"', g)
    if not m:
        return None
    tx = ty = 0.0
    for a_, b_ in re.findall(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', m.group(2)):
        tx += float(a_); ty += float(b_)
    ms = re.search(r'scale\(([-\d.]+)\)', m.group(2))
    sc = float(ms.group(1)) if ms else 1.0
    mu = re.search(r'<use[^>]*transform="translate\(([-\d.]+) ([-\d.]+)\)', g)
    ox, oy = (float(mu.group(1)) * sc, float(mu.group(2)) * sc) if mu else (-100.0, -250.0)
    return dict(id=m.group(1), x0=tx + ox, x1=tx - ox, y0=ty + oy, y1=ty, dep=ty)
_SMALL = re.compile(r'(nature|landscape)-')
def _ovl(a_, b_):
    return min(a_['x1'], b_['x1']) > max(a_['x0'], b_['x0']) and min(a_['y1'], b_['y1']) > max(a_['y0'], b_['y0'])
PL = 'landscape-rocks-flowerpots-and-tropical-plants'
_moved_total = []
while True:
    dk = [(a_, b_, _info(s[a_:b_])) for a_, b_ in _kids(s, 'mobile-dummies')]
    dk = [t for t in dk if t[2] and _SMALL.match(t[2]['id'])]
    pk = [(a_, b_, _info(s[a_:b_])) for a_, b_ in _kids(s, PL)]
    hit = None
    for a_, b_, P in pk:
        for _, _, Q in dk:
            if P['dep'] < Q['dep'] and _ovl(P, Q):
                hit = (a_, b_, P, Q); break
        if hit:
            break
    if not hit:
        break
    a_, b_, P, Q = hit
    g = s[a_:b_]
    s = s[:a_] + s[b_:]
    s = s.replace(f'<g id="{Q["id"]}"', g + f'<g id="{Q["id"]}"', 1)
    _moved_total.append(P['id'])
print('건물 층으로 같이 옮긴 식물', _moved_total)
def _sort_runs(s, gid, whole):
    kids = _kids(s, gid)
    runs, cur = [], []
    for a_, b_ in kids:
        inf = _info(s[a_:b_])
        if inf and (whole or _SMALL.match(inf['id'])):
            cur.append((a_, b_, inf))
        else:
            if cur: runs.append(cur)
            cur = []
    if cur: runs.append(cur)
    n = 0
    for run in reversed(runs):
        order = sorted(run, key=lambda t: (t[2]['dep'], t[2]['x0']))
        if [t[0] for t in order] != [t[0] for t in run]:
            n += 1
        a0, b0 = run[0][0], run[-1][1]
        s = s[:a0] + ''.join(s[t[0]:t[1]] for t in order) + s[b0:]
    return s, n
s, _n1 = _sort_runs(s, 'mobile-dummies', False)
s, _n2 = _sort_runs(s, PL, True)
print('식물 순서 정리', _n1, _n2)

# 산호밭 (2026-12-02 텍스처 → 2026-12-03 V1.3 산호 소품 5종 03_Props/01_Code_Vector/Corals/coral_1~5.svg 로 바꿈)
# 해변 앞 얕은 물속(물가에서 5~19m)에 무리 지어 놓음. 물속이라 반투명. 보트·부이 주변은 비움.
# 게임은 이 구간(물가~20m)까지 걸어 들어갈 수 있음 (tools/build_v13.py 칸 13)
import os, json, math, random
root = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[1])))
M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'WHALES_Resort_V1.3.json')))
sea = [r for r in M['regions'] if r['id'] == 'sea'][0]['polygonM'][0]['outer']
shore = sorted([p for p in sea if p[1] > 55])
def shore_y(x):
    for (x0, y0), (x1, y1) in zip(shore, shore[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0 or 1)
    return shore[0][1] if x < shore[0][0] else shore[-1][1]
boats = [b['centerM'] for f in M['facilities'] for b in f.get('boats', [])]
buoys = [list(b) for b in BUOY_POS]
# 2026-12-23 사용자: 보트 둘레와 가는 길만 산호를 비우고(폭 8 m) 나머지는 더 풍부하게. 길 = 게임 index.html BOP(게임 좌표 ÷ 2 = m): 선착장 → 앞으로 → 왼쪽
LANES = [[(81, 65.3), (81, 24), (55, 24)], [(72, 65.3), (72, 27), (39, 27)]]
def seg_d(px_, py_, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; t = max(0, min(1, ((px_ - a[0]) * dx + (py_ - a[1]) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px_ - a[0] - t * dx, py_ - a[1] - t * dy)
def near_lane(px_, py_):
    return any(seg_d(px_, py_, a, b) < 4 for L in LANES for a, b in zip(L, L[1:])) or any(math.hypot(px_ - L[0][0], py_ - L[0][1]) < 6 for L in LANES)
CORAL = {}
for n in range(1, 6):
    t = open(os.path.join(root, '03_Props/01_Code_Vector/Corals', f'coral_{n}.svg'), encoding='utf-8').read()
    CORAL[n] = t[t.index('<g'):t.rindex('</svg>')]
# 2026-12-03 '실제 바다처럼 풍부하게': 산호 무리(패치)를 여러 개 두고, 무리 안은 빽빽하게·무리 사이는 모래 길.
# 물가 쪽(5~8m)은 작고 드문드문, 바깥(12~19m)으로 갈수록 크고 빽빽함. 깊을수록 조금 더 흐리게(물 색).
rng = random.Random(261203)
def ok_pt(px_, py_):
    d = shore_y(px_) - py_                      # 물가에서 바다 쪽 거리(m)
    if not (4.5 < d < 19.5):
        return None
    if OLD and any(math.hypot(px_ - bx, py_ - by) < 7 for bx, by in boats) or any(math.hypot(px_ - bx, py_ - by) < 3.5 for bx, by in buoys):
        return None
    if not OLD and near_lane(px_, py_):
        return None
    return d
items = []
x = shore[0][0] + 2
while x < shore[-1][0] - 2:
    for _ in range(rng.randint(1, 2) if OLD else rng.randint(2, 3)):          # 같은 x 근처에 무리 1~2개 (가깝게·멀게), 2026-12-23 '풍부하게' 2~3개
        cxm = x + rng.uniform(-1.5, 1.5); dd = rng.uniform(6, 17); cym = shore_y(cxm) - dd
        R = rng.uniform(2.2, 4.8) * (0.7 + dd / 30)
        n = int(R * R * (rng.uniform(1.6, 2.4) if OLD else rng.uniform(2.0, 2.9)))
        for _ in range(n):
            a_, r_ = rng.uniform(0, math.tau), R * math.sqrt(rng.random())
            px_, py_ = cxm + r_ * math.cos(a_), cym + r_ * math.sin(a_) * .8
            d = ok_pt(px_, py_)
            if d is None:
                continue
            sc = rng.uniform(.38, .62) + (d - 5) / 14 * rng.uniform(.15, .4)   # 바깥일수록 큼
            items.append((px_, py_, rng.choices([1, 2, 3, 4, 5], [3, 3, 3, 2, 2])[0], sc, rng.random() < .5, d))
    x += rng.uniform(4, 7)
for _ in range(220 if OLD else 380):            # 무리 사이 홀로 있는 작은 산호
    px_ = rng.uniform(shore[0][0] + 1, shore[-1][0] - 1); py_ = shore_y(px_) - rng.uniform(5, 19)
    d = ok_pt(px_, py_)
    if d is not None:
        items.append((px_, py_, rng.randint(1, 5), rng.uniform(.3, .5), rng.random() < .5, d))
items.sort(key=lambda q: q[0] + q[1])
defs = '<defs>' + ''.join(f'<symbol id="coral-p{k}" overflow="visible">{v}</symbol>' for k, v in CORAL.items()) + '</defs>'
reef = defs + '<g id="coral-reef-beds">' + ''.join(
    f'<use href="#coral-p{k}" opacity="{.86 - (d - 5) / 14 * .3:.2f}" transform="translate({2052 + 32 * (cx_ - cy_):.1f} {4 + 16 * (cx_ + cy_):.1f}) scale({sc * (-1 if fl else 1):.3f} {sc:.3f})"/>'
    for cx_, cy_, k, sc, fl, d in items) + '</g>'
print('산호', len(items))
i = s.index('<g id="beach"')
s = s[:i] + reef + s[i:]
if os.environ.get('NOBOAT') == '1':     # 보트는 게임이 따로 그림(m13/boat): 맵 조각과 비교할 때 보트를 뺀 그림으로
    for gid in ('boat-blue', 'boat-orange', 'boat-water-shadows'):
        s = strip_group(s, gid)
open(sys.argv[2], 'w', encoding='utf-8').write(s)
print('ok', len(s))
