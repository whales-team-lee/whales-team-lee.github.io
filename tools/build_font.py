"""공용 글씨체(Noto Sans KR) → fonts/noto/ (2026-12-28)

python3 -I tools/build_font.py 구글.css 조각폴더 OFL.txt

- 구글이 나눠 둔 조각 124개를 바꾸지 않고 그대로 씀(글자를 만나면 그 조각만 받음). 굵기 500·700·900은 같은 파일
- 조각마다 굵기 셋을 붙여 적음: 압축해 보낼 때 같은 글이 이어져 훨씬 작아짐. 조각 차례는 구글과 같게(겹치는 글자는 뒤의 것이 이김)
- 사용 조건은 SIL OFL 1.1: OFL.txt를 글씨체와 함께 둠
"""
import os, re, shutil, sys

css, raw, ofl = sys.argv[1:4]
D = 'fonts/noto'
os.makedirs(D, exist_ok=True)
t = open(css, encoding='utf-8').read()
face = {}
for name, b in re.findall(r'(?:/\* ([\w\[\]-]+) \*/\s*)?@font-face \{(.*?)\}', t, re.S):
    u = re.search(r'url\((.*?)\)', b)[1]
    n = re.search(r'\.(\d+)\.woff2$', u)
    k = n[1] if n else name
    r = re.sub(r'\s', '', re.search(r'unicode-range:(.*?);', b)[1])
    f = face.setdefault(k, (r, u, []))
    assert f[0] == r and f[1] == u, k
    f[2].append(int(re.search(r'font-weight: (\d+)', b)[1]))
assert len(face) == 124 and all(f[2] == [500, 700, 900] for f in face.values())
o = ['/* Noto Sans KR © 2014-2021 Adobe, SIL Open Font License 1.1 (OFL.txt). 만든 도구: tools/build_font.py */']
for k, (r, _, w) in face.items():
    shutil.copyfile(f'{raw}/{k}.woff2', f'{D}/{k}.woff2')
    o += [f"@font-face{{font-family:'Noto Sans KR';font-weight:{x};font-display:swap;src:url({k}.woff2)format('woff2');unicode-range:{r}}}" for x in w]
open(f'{D}/noto.css', 'w', encoding='utf-8').write('\n'.join(o) + '\n')
shutil.copyfile(ofl, f'{D}/OFL.txt')
print(len(face), '조각', sum(os.path.getsize(f'{D}/{k}.woff2') for k in face), '바이트, css', os.path.getsize(f'{D}/noto.css'))
