#!/usr/bin/env python3
"""저승사자 한복 그림 만들기: char2/js/ (2026-12-29)
쓰는 법: python3 tools/build_js.py <원본 폴더(남자·여자가 든 곳)> <나올 폴더, 보통 char2/js>
크롬(화면 없음)으로 원본 svg를 그려 동작마다 [창백한 몸 + 옷 + 신발]을 한 장으로 굽고, 절반 크기 webp로 줄인다. Pillow가 필요하다.
  m/ 바지형, f/ 치마형. hair_* 머리(f는 족두리까지), m/hat_* 갓(마스크 위에 따로 그림), nori.webp 노리개(웨이트벨트 위에 다시 그림)
끝에 나오는 JSP(그릴 자리)와 JSN(노리개 자리)을 index.html의 JSP·JSN과 맞춘다.
OFF = 기준몸(char2/body)이 원본 512x600 판에서 놓이는 자리. 몸과 옷이 가장 잘 겹치는 곳을 찾아 적어 둔 값."""
import base64, functools, http.server, io, json, os, re, subprocess, sys, tempfile, threading
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
OFF = {'standF': [94, 30], 'standB': [94, 30], 'standS': [186, 25], 'walkF_0': [79, 35], 'walkF_1': [89, 34], 'walkF_2': [110, 35], 'walkF_3': [105, 34], 'walkB_0': [81, 21], 'walkB_1': [91, 22], 'walkB_2': [124, 21], 'walkB_3': [91, 22], 'walkS_0': [43, 22], 'walkS_1': [102, 20], 'walkS_2': [43, 22], 'walkS_3': [101, 20], 'sitF_squat': [90, 93], 'sitF_cross': [83, 205], 'sitB_squat': [90, 92], 'sitB_cross': [73, 203], 'wave_0': [41, 0], 'wave_1': [82, 7], 'ok': [81, 24], 'vee': [80, 6], 'heart': [122, 24]}
DIRS = ('front', 'back', 'left', 'right')


def pick(src, name):
    """index.html에서 함수 하나를 그대로 꺼냄"""
    i = src.index('function ' + name + '('); j = src.index('{', i); d = 0
    for q in range(j, len(src)):
        d += (src[q] == '{') - (src[q] == '}')
        if not d:
            return src[i:q + 1]


def groups(s):
    st, out = [], []
    for m in re.finditer(r'<g\b[^>]*?(/?)>|</g>', s):
        if m.group(0) == '</g>':
            a, t = st.pop(); out.append((a, m.end(), t))
        elif not m.group(1):
            st.append((m.start(), m.group(0)))
    return out


def norigae(s):
    """옷 svg에서 노리개 묶음을 찾아 (그림, 자리)로. 없으면 None"""
    gs = groups(s); c = [g for g in gs if '#9A1D28' in s[g[0]:g[1]] and 'transform' in g[2] and '#101016' not in s[g[0]:g[1]]]
    if not c:
        return None
    g = min(c, key=lambda x: x[1] - x[0])
    a, e, t = [q for q in gs if q[0] < g[0] and q[1] >= g[1] and 'transform' in q[2] and q[2] != '<g transform="translate(0 0)">'][0]
    b = re.sub(r'<g transform="translate\(0 0\)">([\s\S]*)</g>$', r'\1', s[a + len(t):e - 4].strip()).strip()
    m = re.search(r'translate\(([-\d.]+) ([-\d.]+)\)(?: rotate\(([-\d.]+)\))?(?: scale\(1 ([-\d.]+)\))?', t)
    return b, [float(m[1]), float(m[2]), float(m[3] or 0), float(m[4] or 1)]


def main(orig, out):
    src = open(ROOT + '/index.html', encoding='utf8').read()
    c2k = lambda k: k + '_suit' if k.startswith('wave') else re.sub(r'(_\d)?$', lambda m: '_suit' + (m.group(1) or ''), k, count=1)
    jobs, jsn, art = [], {}, None
    for g, d, su, sh in (('m', '남자', 'suit', 'shoe'), ('f', '여자', 'suit_skirt', 'shoe_skirt')):
        for k, (ox, oy) in OFF.items():
            jobs.append([g + '_' + k, 512, 600, ['/o/남자/body_ok/ok.png' if k == 'ok' else '/r/char2/body/' + c2k(k) + '.webp', ox, oy], [[f'/o/{d}/{su}/{k}.svg', 512, 600], [f'/o/{d}/{sh}/{k}.svg', 512, 600]]])
            n = norigae(open(f'{orig}/{d}/{su}/{k}.svg', encoding='utf8').read())
            if n:
                v = [n[1][0] - ox, n[1][1] - oy, n[1][2], n[1][3]]
                assert jsn.get(k, v) == v and art in (None, re.sub(r'\s+', ' ', n[0])), k
                jsn[k] = v; art = re.sub(r'\s+', ' ', n[0])
        for v in DIRS:
            for f in ('behind', 'front'):
                L = [[f"/o/{d}/{'hair_fixed' if g == 'm' else 'hair_b'}/{v}_face_{f}.svg", 512, 768]]
                if g == 'f' and f == 'front':
                    L.append([f'/o/{d}/jokduri/{v}.svg', 512, 512])
                jobs.append([f'{g}_hair_{v}_{f}', 512, 768, None, L])
            if g == 'm':
                jobs.append([f'm_hat_{v}', 512, 768, None, [[f'/o/{d}/gat/{v}.svg', 512, 512]]])
    tmp = tempfile.mkdtemp()
    open(tmp + '/nori.svg', 'w').write('<svg xmlns="http://www.w3.org/2000/svg" width="56" height="124" viewBox="-28 -20 56 124"><g stroke-linejoin="round" stroke-linecap="round">' + art + '</g></svg>')
    jobs.append(['nori', 56, 124, None, [['/t/nori.svg', 56, 124]]])
    # 맨몸: 피부는 창백하게(236,229,229), 남은 색은 옷과 비슷한 검정으로
    open(tmp + '/a.html', 'w', encoding='utf8').write('<!doctype html><meta charset=utf-8><script>' + pick(src, 'c2IsSkin') + pick(src, 'c2SkinPx') + 'const J=' + json.dumps(jobs) + ''';
const L=u=>new Promise((a,b)=>{const i=new Image();i.onload=()=>a(i);i.onerror=()=>b(u);i.src=u}),C=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
(async()=>{let o='';for(const[n,w,h,bd,ls]of J){const c=C(w,h),x=c.getContext('2d');if(bd){const b=await L(bd[0]),q=C(b.width,b.height),y=q.getContext('2d');y.drawImage(b,0,0);const D=y.getImageData(0,0,q.width,q.height),d=D.data;
c2SkinPx(d,[236,229,229]);for(let i=0;i<d.length;i+=4){const mx=Math.max(d[i],d[i+1],d[i+2]),mn=Math.min(d[i],d[i+1],d[i+2]);if(mx>40&&(mx-mn)/mx>.45){const t=mx/255;d[i]=Math.round(26*t);d[i+1]=Math.round(26*t);d[i+2]=Math.round(33*t)}}y.putImageData(D,0,0);x.drawImage(q,bd[1],bd[2])}
for(const[u,a,b]of ls)x.drawImage(await L(u),0,0,a,b);o+=n+' '+c.toDataURL('image/png').split(',')[1]+'\\n'}await fetch('/done',{method:'POST',body:o})})().catch(e=>fetch('/done',{method:'POST',body:'!'+e}))</script>''')
    got, ev = [], threading.Event()

    class H(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, p):
            p = http.server.urllib.parse.unquote(p.split('?')[0]); return {'/o/': orig, '/r/': ROOT, '/t/': tmp}.get(p[:3], tmp) + '/' + p[3:]

        def do_POST(self):
            got.append(self.rfile.read(int(self.headers['content-length'])).decode()); self.send_response(200); self.end_headers(); ev.set()

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    p = subprocess.Popen([CHROME, '--headless=new', '--no-first-run', '--user-data-dir=' + tmp + '/c', f'http://127.0.0.1:{s.server_port}/t/a.html'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ev.wait(180); p.terminate(); assert got and got[0][0] != '!', got
    im = {n: Image.open(io.BytesIO(base64.b64decode(b))).convert('RGBA') for n, b in (l.split(' ') for l in got[0].split('\n') if l)}
    sv = lambda q, f, z=90: q.save(f'{out}/{f}.webp', 'WEBP', quality=z, alpha_quality=100, method=6)
    half = lambda q, w, h: q.convert('RGBa').resize((w, h), Image.LANCZOS).convert('RGBA')
    jsp = {'m': {}, 'f': {}}
    for g in 'mf':
        os.makedirs(f'{out}/{g}', exist_ok=True)
        for k, (ox, oy) in OFF.items():
            q = im[g + '_' + k]; x0, y0, x1, y1 = q.getbbox(); x0 -= x0 % 2; y0 -= y0 % 2; x1 += (x1 - x0) % 2; y1 += (y1 - y0) % 2
            q = q.crop((x0, y0, x1, y1)); jsp[g][k] = [x0 - ox, y0 - oy]; sv(half(q, q.width // 2, q.height // 2), f'{g}/{k}')
        for n in im:
            if n.startswith((g + '_hair_', g + '_hat_')):
                sv(half(im[n], 256, 384), g + '/' + n[2:])
    sv(im['nori'], 'nori', 92)
    print('JSP=' + json.dumps(jsp, separators=(',', ':')).replace('"', '')); print('JSN=' + json.dumps(jsn, separators=(',', ':')).replace('"', ''))


if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
