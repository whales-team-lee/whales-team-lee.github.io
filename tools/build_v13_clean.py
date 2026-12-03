"""V1.3 맵 SVG에서 게임이 따로 그리는 것을 뺀 SVG 만들기 → 브라우저로 2배 PNG 그리기
빼는 것
- 입구 표식(entrance-markers): 게임이 떠서 도는 입구 스팟을 직접 그림
- 광장 가운데 크기 비교용 사람 그림 (원 + 몸통 + 다리 + 그림자, x=1540 근처)
- 주울 수 있는 쓰레기 14개와 그 그림자(collectible-trash-land-beach, shadow-trash-###): 게임이 하루 10개를 해변에 무작위로 놓음
- 조약돌 135개(commemorative-pebbles): 게임이 하나씩 그리고 들어서 옮김
- 숙소(개인홈피) 길 끝 공사중 차단대·라바콘(exit-south-east) (2026-12-03)
더하는 것: 보트 물 그림자 진하게, 요가 매트 5개(양옆 빈 줄), 보트 지붕 FREEDIVE 글씨, 해변 앞 산호밭(V1.3 산호 소품 5종)
사용: python3 -I tools/build_v13_clean.py <V1.3.svg> <출력 clean.svg>

PNG 그리기 (macOS 미리보기 도구는 45MB SVG를 못 그려서 Chrome으로 그림):
  clean.svg 를 로컬 서버에 두고 같은 주소의 페이지 콘솔에서
    const i=new Image();i.src='/clean.svg';await i.decode();
    const c=document.createElement('canvas');c.width=4104*2;c.height=6408*2;
    c.getContext('2d').drawImage(i,0,0,c.width,c.height);
    c.toBlob(b=>{const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='clean_2x.png';a.click()},'image/png')
  → python3 tools/build_v13.py <WHALES_Resort_Final> clean_2x.png
"""
import re, sys

s = open(sys.argv[1], encoding='utf-8').read()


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
s, n = re.subn(r'<ellipse id="shadow-trash-\d+"[^>]*/>', '', s)
assert n == 14, n
a = s.index('<ellipse cx="1540" cy="4916"')
b = s.index('<g id="resort-street-furniture">', a)
assert b - a < 1000, '사람 그림 범위가 예상과 다름'
s = s[:a] + s[b:]

# 보트 물 그림자 진하게 (0.17 → 0.32)
assert s.count('<g id="boat-water-shadows" opacity=".17"') == 1
s = s.replace('<g id="boat-water-shadows" opacity=".17"', '<g id="boat-water-shadows" opacity=".32"')

# 요가 매트: 4열×3줄 양옆 빈 줄(x 157.5m, 170.5m)에 추가 → 17개. 왼쪽 맨 위(mat_01 옆, 데크 밖으로 삐져나옴)는 2026-12-03 뺌
# 매트 로컬 좌표는 1m = x축 (32,16) px. 1열(mat_01·05·09)은 왼쪽으로 2.6m, 4열(mat_04·08·12)은 오른쪽으로 2.6m 옮겨 복사
COLORS = ['#C7B6E6', '#F7C59F', '#A8E0D2', '#F2A7A7', '#BFD7F2', '#E9E39A']
mats = []
for k, (src, sgn) in enumerate([('01', -1), ('05', -1), ('09', -1), ('04', 1), ('08', 1), ('12', 1)]):
    if k == 0:
        continue
    m = re.search(r'<g id="yoga-mat_%s"><polygon points="([^"]+)" fill="#[0-9A-Fa-f]+"' % src, s)
    pts = [tuple(map(float, p.split(','))) for p in m.group(1).split()]
    dx, dy = 83.2 * sgn, 41.6 * sgn
    np_ = ' '.join(f'{x + dx:.2f},{y + dy:.2f}' for x, y in pts)
    mats.append(f'<g id="yoga-mat_{13 + k}"><polygon points="{np_}" fill="{COLORS[k]}" stroke="#494642" stroke-width="1.1"/></g>')
i = s.index('<g id="yoga-mat_12">')
j = s.index('</g>', i) + 4
s = s[:j] + ''.join(mats) + s[j:]

# 보트 지붕에 FREEDIVE 글씨 (2026-12-02, 12-03 지붕 가운데로). 지붕은 수평면: 글씨 가로 = 보트 길이 방향(-Y, 화면 (32,-16)), 세로 = +X (32,16)
for col in ('blue', 'orange'):
    i = s.index(f'<g id="{col}-canopy">')
    j = s.index('</g>', i)
    txt = ('<text x="0" y="0" text-anchor="middle" dominant-baseline="central" transform="translate(-19.8 -104.9) matrix(1 -0.5 1 0.5 0 0)" '
           'font-family="Arial Black, Arial, Helvetica, sans-serif" font-weight="900" font-size="25" letter-spacing="1.5" fill="#FFFFFF" '
           'stroke="#0B2A44" stroke-width="3" paint-order="stroke" stroke-linejoin="round">FREEDIVE</text>')
    s = s[:j] + txt + s[j:]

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
buoys = [b['worldCenterM'][:2] for b in M['divingBuoys']]
CORAL = {}
for n in range(1, 6):
    t = open(os.path.join(root, '03_Props/01_Code_Vector/Corals', f'coral_{n}.svg'), encoding='utf-8').read()
    CORAL[n] = t[t.index('<g'):t.rindex('</svg>')]
rng = random.Random(261203)
items = []
x = shore[0][0] + 3
while x < shore[-1][0] - 3:
    cy = shore_y(x) - rng.uniform(7, 16)
    for _ in range(rng.randint(3, 6)):
        px_, py_ = x + rng.uniform(-2.2, 2.2), cy + rng.uniform(-2, 2)
        if not (shore_y(px_) - 19 < py_ < shore_y(px_) - 5):
            continue
        if any(math.hypot(px_ - bx, py_ - by) < 8 for bx, by in boats) or any(math.hypot(px_ - bx, py_ - by) < 4 for bx, by in buoys):
            continue
        items.append((px_, py_, rng.randint(1, 5), rng.uniform(.55, .85), rng.random() < .5))
    x += rng.uniform(3.5, 5.5)
items.sort(key=lambda q: q[0] + q[1])
reef = '<g id="coral-reef-beds" opacity=".72">' + ''.join(
    f'<g transform="translate({2052 + 32 * (cx_ - cy_):.1f} {4 + 16 * (cx_ + cy_):.1f}) scale({sc * (-1 if fl else 1):.3f} {sc:.3f})">{CORAL[k]}</g>'
    for cx_, cy_, k, sc, fl in items) + '</g>'
print('산호', len(items))
i = s.index('<g id="beach"')
s = s[:i] + reef + s[i:]
open(sys.argv[2], 'w', encoding='utf-8').write(s)
print('ok', len(s))
