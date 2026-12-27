# 트리플매치 대전 서버 파일 만들기: 게임과 같은 규칙(tools/triple/src/tmEngine.mjs · tmMatch.mjs)을 server.ts에 넣어 index.ts로. 쓰는 법: python3 -I tools/tm-match/make.py
import os, re
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, '..', 'triple', 'src')
r = lambda *p: open(os.path.join(*p), encoding='utf-8').read()
e = r(S, 'tmEngine.mjs').replace('export default api', 'return api'); m = r(S, 'tmMatch.mjs')
assert m.count("import E from './tmEngine.mjs'\n") == 1
m = m.replace("import E from './tmEngine.mjs'\n", 'const E=(()=>{\n' + e.rstrip() + '\n})()\n')
t = r(H, 'server.ts'); assert t.count('/*RULES*/') == 1
open(os.path.join(H, 'index.ts'), 'w', encoding='utf-8').write('// deno-lint-ignore-file\n// @ts-nocheck 자동으로 만든 파일 (tools/tm-match/make.py)\n' + t.replace('/*RULES*/', m))
