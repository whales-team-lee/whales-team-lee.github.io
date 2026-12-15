"""로그북 원본(GPT, WHALES_Cute_Marine_V05.html) → 게임용 logbook/ (2026-12-09)

python3 -I tools/build_logbook.py 원본.html logbook

- 파일 안에 들어 있던 그림 25개(256px PNG)를 logbook/icons/*.webp(96px)로 빼서 가볍게 함
- 고친 점 (원본은 그대로 두고 여기서 고침. 새 원본을 받으면 이 스크립트를 다시 돌리고, 안 맞는 곳은 assert 로 멈춤)
  1. 예시 기록 12개 자동 저장 없앰 + 전에 들어간 예시 기록(demo)은 읽을 때 뺌
  2. 하루 로그 삭제 (기록 보기 화면 맨 아래, 두 번 눌러 확인)
  3. STA 는 수심/거리 없이 타임만으로 저장
  4. 아래 메뉴(홈·로그북·PB·장비)를 화면 아래에 붙임
  5. 공개 설정(비공개·친구·전체)은 서버 작업 전까지 숨김
  6. 저장 이름은 게임 규칙대로 wr_logbook
  8. 입력칸을 누를 때 화면 자동 확대 막기 (maximum-scale=1, 2026-12-15)
  7. 안 쓰는 코드(PB 모드·로그 필터·feedback·mark) 정리
"""
import base64, io, json, os, re, sys
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()
os.makedirs(os.path.join(out, 'icons'), exist_ok=True)


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:80])
    s = s.replace(a, b)


# 그림 빼기
m = re.search(r'const ASSETS=(\{.*?\});[^\n]*', s)
assets = json.loads(m.group(1))
for k, v in assets.items():
    im = Image.open(io.BytesIO(base64.b64decode(v.split(',', 1)[1]))).convert('RGBA').resize((96, 96), Image.LANCZOS)
    im.save(os.path.join(out, 'icons', k + '.webp'), quality=92, method=6)
s = s[:m.start()] + "const ASSETS={};const IV='?v=1209';" + s[m.end():]
rep("src=\"${ASSETS?.[k]||'icons/'+k+'.png'}\"", "src=\"icons/${k}.webp${IV}\"")

# 6. 저장 이름 (옛 시험판 이름은 읽지 않음)
rep("const KEY='whales-cute-marine-v01';let db={};try{for(let k of [KEY,'whales-v010','whales-v09','whales-v08','whales-v07']){let x=localStorage.getItem(k);if(x){db=JSON.parse(x);break}}}catch(e){}",
    "const KEY='wr_logbook';let db={};try{let x=localStorage.getItem(KEY);if(x)db=JSON.parse(x)}catch(e){}")
# 1. 예시 기록 빼기
rep("let logs=Array.isArray(db.logs)?db.logs:[]", "let logs=Array.isArray(db.logs)?db.logs.filter(l=>!l.demo):[]")
rep("localStorage.setItem(KEY,JSON.stringify({logs,presets,units,seeded}))", "localStorage.setItem(KEY,JSON.stringify({logs,presets,units}))")
i = s.index('function seed(){'); j = s.index('\n', i)
s = s[:i] + s[j:]
rep("if(!seeded){let ids=new Set(logs.map(l=>l.id));logs.push(...seed().filter(l=>!ids.has(l.id)));seeded=true;persist()}\n", "")
rep(",seeded=!!db.seeded;", ";")

# 3. STA: 수심/거리 칸 없음
rep("const measure=d=>dynamic(d.discipline)?'distance':'depth',measurementOK=d=>{let k=measure(d),v=d[k];",
    "const measure=d=>dynamic(d.discipline)?'distance':'depth',measurementOK=d=>{if(d.discipline==='STA')return true;let k=measure(d),v=d[k];")
rep("function diveRow(d,i){let sc='d'+i,k=measure(d);return `<div class=\"drow\"><span class=\"dive-index\">${String(i+1).padStart(2,'0')}</span><input",
    "function diveRow(d,i){let sc='d'+i,k=measure(d);return `<div class=\"drow\"><span class=\"dive-index\">${String(i+1).padStart(2,'0')}</span>${d.discipline==='STA'?'<input aria-label=\"STA는 수심 없음\" value=\"—\" disabled>':`<input")
rep("placeholder=\"${k==='distance'?'거리':'수심'}\" class=\"${measurementOK(d)?'':'missing'}\"><div>${timeInputs(d,sc,i)}",
    "placeholder=\"${k==='distance'?'거리':'수심'}\" class=\"${measurementOK(d)?'':'missing'}\">`}<div>${timeInputs(d,sc,i)}")
rep("<div class=\"g2\">${num(k==='distance'?'거리':'수심',k,d[k],k,'r')}<div class=\"field\"><span>다이빙 타임</span>",
    "<div class=\"g2\">${d.discipline==='STA'?'<label class=\"field\"><span>수심</span><input value=\"— (STA)\" disabled></label>':num(k==='distance'?'거리':'수심',k,d[k],k,'r')}<div class=\"field\"><span>다이빙 타임</span>")
# 종목을 바꾸면 수심 칸이 바뀌므로 다시 그림 (select 는 원래 render 함)

# 2. 하루 로그 삭제
rep("${B(I('memo')+' 수정','resume','primary wide')}${B('목록','nav','wide',id('logs'))}`}",
    "${B(I('memo')+' 수정','resume','primary wide')}${B('목록','nav','wide',id('logs'))}${logs.some(l=>l.id===draft.id)?B(deleteConfirm?'한 번 더 누르면 이 날 기록을 모두 지워요':'이 날 로그 삭제','logDelete','danger wide'):''}`}")
rep("case'resume':page='edit';", "case'logDelete':if(!deleteConfirm){deleteConfirm=true;break}logs=logs.filter(l=>l.id!==draft.id);persist();deleteConfirm=false;draft=null;page='logs';break;case'resume':page='edit';")
rep("case'openLog':draft=C(logs.find(l=>l.id===v));", "case'openLog':deleteConfirm=false;draft=C(logs.find(l=>l.id===v));")

# 4. 아래 메뉴 고정
rep("nav{display:grid;", "nav{position:sticky;bottom:0;z-index:5;display:grid;")

# 5. 공개 설정 숨김 (서버 작업 때 다시)
rep("<div class=\"row\" style=\"margin-top:5px\">${B(I('lock')+' 공개 설정','privacyToggle','ghost small',`aria-expanded=\"${privacyOpen}\" aria-controls=\"privacy-options\"`)}</div>${privacyOpen?extra('privacy'):''}", "")

# 7. 안 쓰는 코드
rep(",logFilter='all',pbMode=logs.some(l=>!l.demo)?'real':'demo'", "")
rep("case'pbMode':pbMode=v;pbFilter='';break;", "")
rep("case'feedback':panel=panel==='feedback'?'':'feedback';break;", "")
rep("case'logFilter':logFilter=v;break;", "")
rep("${mark(draft)}", "", 3)
rep("${mark(l)}", "")
rep("const mark=l=>'',stars=", "const stars=")
# 8. 입력칸을 누를 때 아이폰이 화면을 키우지 않게 (2026-12-15 사용자 요청: 글씨 적을 때 화면이 커짐)
rep('initial-scale=1,viewport-fit=cover', 'initial-scale=1,maximum-scale=1,viewport-fit=cover')

assert 'mark(' not in s and 'seed' not in s and 'demo-' not in s

open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(s)
print('logbook', len(s.encode()) // 1024, 'KB, 그림', len(assets))
