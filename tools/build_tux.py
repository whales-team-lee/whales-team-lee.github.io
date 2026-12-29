#!/usr/bin/env python3
"""정장 슈트 그림 만들기: char2/tux.json (2026-12-29)
쓰는 법: python3 tools/build_tux.py <원본 폴더(suit/ svg 24개와 colors.json이 든 곳)>
  svg 24동작에서 빈칸과 설명만 빼고 한 파일로 모은다. off = 기준몸 왼쪽 위에서 옮긴 자리(한복과 같음).
  색은 게임이 그릴 때 바꾼다(index.html TXC·TXK). 끝에 나오는 색 표가 index.html과 같은지 본다."""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_js import OFF, ROOT  # noqa: E402

src = sys.argv[1]
C = json.load(open(src + '/colors.json', encoding='utf8'))
svg = {}
for k in OFF:
    s = open(f'{src}/suit/{k}.svg', encoding='utf8').read()
    s = re.sub(r'<!--.*?-->', '', re.sub(r'<\?xml.*?\?>\s*', '', s), flags=re.S)
    s = re.sub(r'[ \t\n]+', ' ', re.sub(r'>\s+<', '><', s).strip())
    assert 'href="http' not in s and '<script' not in s, k
    svg[k] = s
json.dump({'off': OFF, 'svg': svg}, open(os.path.join(ROOT, 'char2/tux.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
T = {'s': {k: [v['suit'], v['suitShade'], v['suitLight'], v['seam'], v['name']] for k, v in C['suits'].items()},
     't': {k: [v['tie'], v['tieLight'], v['name']] for k, v in C['ties'].items()}}
K = [C['replace'][x].lower() for x in ('suit', 'suitShade', 'suitLight', 'seam', 'tie', 'tieLight')]
h = open(os.path.join(ROOT, 'index.html'), encoding='utf8').read()
print('색 표가 index.html과', '같음' if json.dumps(T, ensure_ascii=False, separators=(',', ':')) + ',TXK=' + json.dumps(K) in h else '다름')
