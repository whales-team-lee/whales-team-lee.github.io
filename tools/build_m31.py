#!/usr/bin/env python3
"""3·1절 세트 그림 만들기: char2/m31/ (2026-12-29)
쓰는 법: python3 tools/build_m31.py <원본 폴더(남자·여자·shoe·flag_hand·flag_sit이 든 곳)> <나올 폴더, 보통 char2/m31>
크롬(화면 없음)으로 원본 svg를 그려 절반 크기 webp로 줄인다. Pillow가 필요하다.
  m/ 두루마기+신발, f/ 저고리·치마+신발 (맨살 몸 char2/tank/body 위에 얹음 → 피부색은 게임이 입힘), hand/ 손 태극기, sit/ 앉을 때 옆에 세우는 큰 태극기
끝에 나오는 M3P(그릴 자리: 기준몸 왼쪽 위에서 옮긴 [x,y])와 M3F(큰 태극기 [x,y,폭,높이])를 index.html과 맞춘다.
큰 태극기는 대표 결정(2026-12-29)으로 깃대 맨 위가 앉은 어깨 높이에 오게 같은 비율로 줄인다. 깃대 아래 끝은 그대로 바닥. 원본은 고치지 않는다."""
import base64, http.server, io, json, os, re, subprocess, sys, tempfile, threading, unicodedata
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_js import CHROME, OFF, ROOT  # noqa: E402

HAND = float(os.environ.get('M31_HAND', 1.5))   # 손 태극기 배율(2026-12-29 대표 1.5배): 쥔 손 자리(원본 묶음의 원점)를 붙잡고 깃발과 깃대를 같은 비율로. 손 모양으로 뚫어 둔 곳은 그대로
PAD = 200   # 커진 태극기가 512x600 판 밖으로 나가도 잘리지 않게 둘레를 넓힘


def big(s):
    s, n = re.subn(r'(transform="translate\([\d.]+ [\d.]+\) rotate\(-?\d+\))(?: scale\(1\.0\))?(?=[ "])', lambda m: f'{m[1]} scale({HAND})', s)
    assert n, s[:300]
    for a, b in (('M0 0H512', f'M-{PAD} -{PAD}H{512 + PAD}'), ('V600H0Z', f'V{600 + PAD}H-{PAD}Z'), ('304H0Z', f'304H-{PAD}Z'), ('M0 322H512', f'M-{PAD} 322H{512 + PAD}')):
        s = s.replace(a, b)
    return s.replace('width="512" height="600" viewBox="0 0 512 600"', f'width="{512 + 2 * PAD}" height="{600 + 2 * PAD}" viewBox="-{PAD} -{PAD} {512 + 2 * PAD} {600 + 2 * PAD}"', 1)


UP = 14   # 어깨 = 목 자리보다 이만큼 아래


def main(orig, out):
    at = {unicodedata.normalize('NFC', d): d for d in os.listdir(orig)}
    J = []
    for g, d, su in (('m', '남자', 'suit'), ('f', '여자', 'suit_skirt')):
        J += [[f'{g}/{k}', 512, 600, [f'/o/{at[d]}/{su}/{k}.svg', f'/o/shoe/{k}.svg']] for k in OFF]
    J += [[f'sit/{k}', 1000, 980, [f'/o/flag_sit/{k}.svg']] for k in OFF if k.startswith('sit')]
    tmp = tempfile.mkdtemp()
    for k in OFF:
        if not k.startswith('sit') and k not in ('vee', 'heart'):
            open(f'{tmp}/{k}.svg', 'w', encoding='utf8').write(big(open(f'{orig}/flag_hand/{k}.svg', encoding='utf8').read())); J.append([f'hand/{k}', 512 + 2 * PAD, 600 + 2 * PAD, [f'/t/{k}.svg']])
    open(tmp + '/a.html', 'w', encoding='utf8').write('<!doctype html><meta charset=utf-8><script>const J=' + json.dumps(J) + ''';
const L=u=>new Promise((a,b)=>{const i=new Image();i.onload=()=>a(i);i.onerror=()=>b(u);i.src=u});
(async()=>{let o='';for(const[n,w,h,ls]of J){const c=document.createElement('canvas');c.width=w;c.height=h;for(const u of ls)c.getContext('2d').drawImage(await L(u),0,0,w,h);o+=n+' '+c.toDataURL('image/png').split(',')[1]+'\\n'}await fetch('/done',{method:'POST',body:o})})().catch(e=>fetch('/done',{method:'POST',body:'!'+e}))</script>''')
    got, ev = [], threading.Event()

    class H(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, p):
            p = http.server.urllib.parse.unquote(p.split('?')[0]); return {'/o/': orig, '/t/': tmp}.get(p[:3], tmp) + '/' + p[3:]

        def do_POST(self):
            got.append(self.rfile.read(int(self.headers['content-length'])).decode()); self.send_response(200); self.end_headers(); ev.set()

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    p = subprocess.Popen([CHROME, '--headless=new', '--no-first-run', '--user-data-dir=' + tmp + '/c', f'http://127.0.0.1:{s.server_port}/t/a.html'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ev.wait(180); p.terminate(); assert got and got[0][0] != '!', got
    meta = json.load(open(ROOT + '/char2/meta.json')); P, F = {'m': {}, 'f': {}, 'hand': {}}, {}
    for l in got[0].split('\n'):
        if not l:
            continue
        n, b = l.split(' '); g, k = n.split('/'); q = Image.open(io.BytesIO(base64.b64decode(b))).convert('RGBA'); ox, oy = OFF[k]
        os.makedirs(f'{out}/{g}', exist_ok=True); x0, y0, x1, y1 = q.getbbox()
        if g == 'sit':   # 깃대 아래 가운데를 붙잡고 줄임
            q = q.crop((x0, y0, x1, y1)); m = meta['body'][k.split('_')[0] + '_suit_' + k.split('_')[1]] if 'body' in meta else next(v for z, v in meta.items() if z.replace('_suit', '') == k)
            a = q.getchannel('A'); w, h = q.size; fb = a.crop((0, h - 6, w, h)).getbbox(); cx = (fb[0] + fb[2]) / 2
            top, bot = m['neck'][1] + UP, y1 - 380 - oy; r = (bot - top) / h; W, HH = round(w * r), round(h * r)
            F[k] = [round(x0 - 244 - ox + cx * (1 - r)), round(bot - HH), W, HH]; q = q.convert('RGBa').resize((W, HH), Image.LANCZOS).convert('RGBA'); print(k, '비율 %.2f' % r, file=sys.stderr)
        else:
            x0 -= x0 % 2; y0 -= y0 % 2; x1 += (x1 - x0) % 2; y1 += (y1 - y0) % 2; d = PAD if g == 'hand' else 0; P[g][k] = [x0 - d - ox, y0 - d - oy]
            q = q.crop((x0, y0, x1, y1)).convert('RGBa').resize(((x1 - x0) // 2, (y1 - y0) // 2), Image.LANCZOS).convert('RGBA')
        q.save(f'{out}/{n}.webp', 'WEBP', quality=90, alpha_quality=100, method=6)
    js = lambda v: json.dumps(v, separators=(',', ':')).replace('"', '')
    print('M3P=' + js(P) + ',M3F=' + js(F))


if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
