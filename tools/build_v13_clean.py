"""V1.3 맵 SVG에서 게임이 따로 그리는 것을 뺀 SVG 만들기 → 브라우저로 2배 PNG 그리기
빼는 것
- 입구 표식(entrance-markers): 게임이 떠서 도는 입구 스팟을 직접 그림
- 광장 가운데 크기 비교용 사람 그림 (원 + 몸통 + 다리 + 그림자, x=1540 근처)
- 주울 수 있는 쓰레기 14개와 그 그림자(collectible-trash-land-beach, shadow-trash-###): 게임이 하루 10개를 해변에 무작위로 놓음
- 조약돌 135개(commemorative-pebbles): 게임이 하나씩 그리고 들어서 옮김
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
open(sys.argv[2], 'w', encoding='utf-8').write(s)
print('ok', len(s))
