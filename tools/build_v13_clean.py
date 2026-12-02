"""V1.3 맵 SVG에서 게임이 따로 그리는 것을 뺀 SVG 만들기 → 브라우저로 2배 PNG 그리기
빼는 것
- 입구 표식(entrance-markers): 게임이 떠서 도는 입구 스팟을 직접 그림
- 광장 가운데 크기 비교용 사람 그림 (원 + 몸통 + 다리 + 그림자, x=1540 근처)
- 주울 수 있는 쓰레기 14개와 그 그림자(collectible-trash-land-beach, shadow-trash-###): 게임이 하루 10개를 해변에 무작위로 놓음
- 조약돌 135개(commemorative-pebbles): 게임이 하나씩 그리고 들어서 옮김
더하는 것: 보트 물 그림자 진하게, 요가 매트 6개(양옆 빈 줄), 보트 지붕 FREEDIVE 글씨, 해변 앞 산호밭(산호초 텍스처 C·D)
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
s, n = re.subn(r'<ellipse id="shadow-trash-\d+"[^>]*/>', '', s)
assert n == 14, n
a = s.index('<ellipse cx="1540" cy="4916"')
b = s.index('<g id="resort-street-furniture">', a)
assert b - a < 1000, '사람 그림 범위가 예상과 다름'
s = s[:a] + s[b:]

# 보트 물 그림자 진하게 (0.17 → 0.32)
assert s.count('<g id="boat-water-shadows" opacity=".17"') == 1
s = s.replace('<g id="boat-water-shadows" opacity=".17"', '<g id="boat-water-shadows" opacity=".32"')

# 요가 매트: 4열×3줄 양옆 빈 줄(x 157.5m, 170.5m)에 3개씩 추가 → 18개
# 매트 로컬 좌표는 1m = x축 (32,16) px. 1열(mat_01·05·09)은 왼쪽으로 2.6m, 4열(mat_04·08·12)은 오른쪽으로 2.6m 옮겨 복사
COLORS = ['#C7B6E6', '#F7C59F', '#A8E0D2', '#F2A7A7', '#BFD7F2', '#E9E39A']
mats = []
for k, (src, sgn) in enumerate([('01', -1), ('05', -1), ('09', -1), ('04', 1), ('08', 1), ('12', 1)]):
    m = re.search(r'<g id="yoga-mat_%s"><polygon points="([^"]+)" fill="#[0-9A-Fa-f]+"' % src, s)
    pts = [tuple(map(float, p.split(','))) for p in m.group(1).split()]
    dx, dy = 83.2 * sgn, 41.6 * sgn
    np_ = ' '.join(f'{x + dx:.2f},{y + dy:.2f}' for x, y in pts)
    mats.append(f'<g id="yoga-mat_{13 + k}"><polygon points="{np_}" fill="{COLORS[k]}" stroke="#494642" stroke-width="1.1"/></g>')
i = s.index('<g id="yoga-mat_12">')
j = s.index('</g>', i) + 4
s = s[:j] + ''.join(mats) + s[j:]

# 보트 지붕에 FREEDIVE 글씨 (2026-12-02). 지붕은 수평면: 글씨 가로 = 보트 길이 방향(-Y, 화면 (32,-16)), 세로 = +X (32,16)
for col in ('blue', 'orange'):
    i = s.index(f'<g id="{col}-canopy">')
    j = s.index('</g>', i)
    txt = ('<text x="0" y="0" text-anchor="middle" dominant-baseline="central" transform="translate(-17.3 -97.4) matrix(1 -0.5 1 0.5 0 0)" '
           'font-family="Arial Black, Arial, Helvetica, sans-serif" font-weight="900" font-size="25" letter-spacing="1.5" fill="#FFFFFF" '
           'stroke="#0B2A44" stroke-width="3" paint-order="stroke" stroke-linejoin="round">FREEDIVE</text>')
    s = s[:j] + txt + s[j:]

# 산호밭 (2026-12-02): V1.3 에 보관된 산호초 텍스처 C·D 를 해변 앞 얕은 물속(물가에서 5~20m)에 깖.
# GPT V1.1 산호 스크립트(05_Code/V1.1_Update_Scripts/resort_reef_texture_update.py)와 같은 자리 규칙, 보트·부이 주변은 비움
import os, json, math, random, base64
root = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[1])))
M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'WHALES_Resort_V1.3.json')))
sea = [r for r in M['regions'] if r['id'] == 'sea'][0]['polygonM'][0]['outer']
shore = sorted([p for p in sea if p[1] > 55])
def shore_y(x):
    for (x0, y0), (x1, y1) in zip(shore, shore[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0 or 1)
    return shore[0][1] if x < shore[0][0] else shore[-1][1]
xs = [x / 2 for x in range(int(shore[0][0] * 2), int(shore[-1][0] * 2) + 1)]
band = [(x, shore_y(x) - 5) for x in xs] + [(x, shore_y(x) - 20) for x in reversed(xs)]
boats = [b['centerM'] for f in M['facilities'] for b in f.get('boats', [])]
buoys = [b['worldCenterM'][:2] for b in M['divingBuoys']]
rng = random.Random(261202)
pats = {}
for k in 'CD':
    data = base64.b64encode(open(os.path.join(root, '04_Textures/Unused_Coral_Reef', f'coral_reef_{k}_seamless_v001.png'), 'rb').read()).decode()
    pats[k] = f'<pattern id="coral-reef-{k}" patternUnits="userSpaceOnUse" width="10.6" height="10.6"><image width="10.6" height="10.6" href="data:image/png;base64,{data}"/></pattern>'
blobs = {'C': [], 'D': []}
for n, x in enumerate([7, 17, 29, 35, 48, 60, 68, 83, 96, 110, 119, 132]):
    y = shore_y(x) + 1.2 * math.sin((x - 6) * math.tau / 64) - rng.uniform(8.7, 16.4)
    if any(math.hypot(x - bx, y - by) < 9 for bx, by in boats + buoys):
        continue
    rx, ry, rot = rng.uniform(4, 6.3), rng.uniform(3, 5.4), rng.uniform(-35, 35)
    x2, y2 = x + rng.uniform(-3, 3), y + rng.uniform(-2, 2)
    blobs['C' if n in (1, 3, 6, 8, 10) else 'D'].append(
        f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" transform="rotate({rot:.1f} {x:.2f} {y:.2f})"/>'
        f'<ellipse cx="{x2:.2f}" cy="{y2:.2f}" rx="{rng.uniform(2, 3.3):.2f}" ry="{rng.uniform(1.7, 3):.2f}"/>')
bandpath = 'M' + ' L'.join(f'{x:.2f},{y:.2f}' for x, y in band) + ' Z'
reef = ('<defs>' + ''.join(pats.values()) +
        '<filter id="reef-feather" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="0.9"/></filter>'
        f'<clipPath id="reef-band"><path d="{bandpath}"/></clipPath>' +
        ''.join(f'<mask id="reef-mask-{k}" maskUnits="userSpaceOnUse" x="-40" y="-40" width="320" height="320"><g fill="#fff" filter="url(#reef-feather)">{"".join(v)}</g></mask>' for k, v in blobs.items()) +
        '</defs><g id="coral-reef-beds" transform="matrix(32 16 -32 16 2052 4)" clip-path="url(#reef-band)">' +
        ''.join(f'<rect x="-40" y="-40" width="320" height="320" fill="url(#coral-reef-{k})" mask="url(#reef-mask-{k})" opacity="{.5 if k == "C" else .45}"/>' for k in blobs) +
        '</g>')
i = s.index('<g id="beach"')
s = s[:i] + reef + s[i:]
open(sys.argv[2], 'w', encoding='utf-8').write(s)
print('ok', len(s))
