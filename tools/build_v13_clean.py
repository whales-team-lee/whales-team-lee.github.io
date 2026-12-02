"""V1.3 맵 SVG에서 게임이 따로 그리는 것을 뺀 SVG 만들기 → 브라우저로 2배 PNG 그리기
빼는 것
- 입구 표식(entrance-markers): 게임이 떠서 도는 입구 스팟을 직접 그림
- 광장 가운데 크기 비교용 사람 그림 (원 + 몸통 + 다리 + 그림자, x=1540 근처)
- 주울 수 있는 쓰레기 14개와 그 그림자(collectible-trash-land-beach, shadow-trash-###): 게임이 하루 10개를 해변에 무작위로 놓음
- 조약돌 135개(commemorative-pebbles): 게임이 하나씩 그리고 들어서 옮김
더하는 것: 보트 물 그림자 진하게, 요가 매트 6개(양옆 빈 줄)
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
open(sys.argv[2], 'w', encoding='utf-8').write(s)
print('ok', len(s))
