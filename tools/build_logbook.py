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
  9~12. 날짜칸 겹침 · 필수 표시 강하게 · 자동완성 바로 펼치기 · GPS 가까운 장소 (2026-12-21)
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

# ── 2026-12-21 사용자 아이폰 점검 ──
CSS = """
/* 날짜칸과 세션 수: 겹치지 않게 칸을 나누고 높이를 같게 (아이폰 날짜칸은 제 폭을 고집해 넘쳤음) */
.daterow{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px;align-items:end}.daterow .field{margin:0}.daterow .field>span,.daterow .sl{display:flex;align-items:center;height:20px;margin:0 0 4px;font-size:11px;color:var(--ink)}.daterow .sl{justify-content:center}
.daterow input[type=date]{display:block;-webkit-appearance:none;appearance:none;width:100%;max-width:100%;min-width:0;height:40px;min-height:40px;margin:0}.daterow input::-webkit-date-and-time-value{text-align:left}
.daterow .counter{height:40px;padding:0 4px;border:1px solid #a6c4c3;border-radius:8px;background:#fffefd}
/* 필수 표시 */
.req>.labelicon{vertical-align:middle}.req>.reqb{vertical-align:middle}
.reqb{display:inline-block;margin-left:4px;padding:1px 6px;border-radius:6px;background:#d9363e;color:#fff;font:800 10px/1.5 system-ui,sans-serif;vertical-align:middle}.field>span.req,.drow .req{color:var(--ink);font-weight:800}
input.missing:not([type=range]):not([type=checkbox]),.time:has(input.missing){border:2px solid #d9363e!important;background:#ffe9e7!important}.time input.missing:not([type=range]):not([type=checkbox]){border:0!important;background:transparent!important}
input.missing::placeholder,.time:has(input.missing) input::placeholder{color:#b3262e!important}
#valid .notice{display:block;margin:4px 0 8px;padding:9px 10px;border:1px solid #f3b9ae;border-radius:9px;background:#fff1ee;color:#a32830;font-size:13px;font-weight:700;text-align:center}
.save.off{opacity:.6}@keyframes need{0%,100%{transform:none}25%{transform:translateX(-4px)}75%{transform:translateX(4px)}}.shake{animation:need .18s 2}
/* 누르면 바로 펼쳐지는 목록 */
.autocomplete button.dropbutton{pointer-events:auto;height:100%;z-index:1}.aclist{position:absolute;z-index:20;left:0;right:0;top:calc(100% + 4px);max-height:236px;overflow:auto;border:1.5px solid var(--accent);border-radius:10px;background:#fffefd;box-shadow:0 8px 22px #123f5033}.aclist[hidden]{display:none}.aclist button{width:100%;min-height:44px;justify-content:flex-start;padding:8px 12px;border:0;border-bottom:1px solid #dce9e3;border-radius:0;background:transparent;font-size:15px;font-weight:700}.aclist button:last-child{border-bottom:0}.aclist button.on{background:#c9f1e8}
/* GPS 가까운 장소 */
.gpsbox{margin:6px 0;border:1.5px solid var(--accent);border-radius:10px;overflow:hidden;background:#fffefd}.gpsbox p{margin:0;padding:10px 12px;font-size:13px;text-align:center}.gpsbox p.fine{padding:6px 10px;border-top:1px solid #dce9e3;font-size:11px;color:var(--muted)}.gpsbox button{width:100%;min-height:44px;justify-content:space-between;gap:10px;padding:8px 12px;border:0;border-bottom:1px solid #dce9e3;border-radius:0;background:transparent;font-size:14px;font-weight:700;text-align:left}.gpsbox button small{flex:none;color:var(--muted);font-weight:600}
</style></head>"""
rep('</style></head>', CSS)
# 9. 날짜칸
rep("""<div class="row"><div class="datefield">${field(L('calendar','날짜'),'date',draft.date,'day','date')}</div><div><div class="muted">세션 수</div>${counter('session',draft.sessions.length)}</div></div>""",
    """<div class="daterow">${field(L('calendar','날짜')+RQ,'date',draft.date,'day','date')}<div><div class="sl">세션 수</div>${counter('session',draft.sessions.length)}</div></div>""")
# 10. 필수 표시: 빨간 '필수', 빈칸은 굵은 빨간 테두리, 저장을 누르면 첫 빈칸으로
rep("const G=()=>({name:''", """const RQ='<b class="reqb">필수</b>',G=()=>({name:''""")
rep("""${L('fins','다이빙 형태 *')}</span>""", """${L('fins','다이빙 형태')}${RQ}</span>""")
rep("field('기타 형태 *','otherPurpose',s.otherPurpose)", """`<label class="field"><span class="req">기타 형태${RQ}</span><input data-s="s" data-k="otherPurpose" value="${E(s.otherPurpose)}" class="${s.otherPurpose.trim()?'':'missing'}"></label>`""")
rep("""units.depth+'/'+units.distance}) *</span>""", """units.depth+'/'+units.distance})${RQ}</span>""")
rep("""다이빙 타임 *<br>""", """다이빙 타임${RQ}<br>""")
rep("field('프리셋 이름 *','name'", "field('프리셋 이름'+RQ,'name'")
rep("class=\"${required&&!typeOK(S())?'missing':''}\"", "class=\"${required&&!S().purpose.length?'missing':''}\"")
rep("el.classList.toggle('missing',k==='type'&&!typeOK(S()))", "el.classList.toggle('missing',k==='type'&&!S().purpose.length)")
rep("""`<span class="notice">${a.join(' · ')} *</span>`""", """`<span class="notice">필수 칸을 채워 주세요<br>${a.join(' · ')}</span>`""")
rep("""<button class="primary wide save" data-a="save" id="save" ${valid()?'':'disabled'}>""", """<button class="primary wide save ${valid()?'':'off'}" data-a="save" id="save">""")
rep("if(b)b.disabled=!valid()}", "if(b)b.classList.toggle('off',!valid())}")
rep("case'save':if(!valid())return;", "case'save':if(!valid()){goMissing();return}")
rep("function saveLog(){", """function goMissing(){if(draft.date){let i=draft.sessions.findIndex(s=>!typeOK(s)||s.dives.some(d=>!diveOK(d)));if(i>=0&&(i!==active||!opened)){active=i;opened=true;render()}}let el=draft.date?R.querySelector('main input.missing'):R.querySelector('.daterow input');if(!el)return;let box=el.closest('.time')||el;el.scrollIntoView({block:'center',behavior:'smooth'});box.classList.remove('shake');void box.offsetWidth;box.classList.add('shake');setTimeout(()=>{if(!el.dataset.auto&&el.type!=='date')el.focus({preventScroll:true})},420)}
function saveLog(){""")
rep("if(el.tagName==='TEXTAREA')grow(el);", "if(k==='otherPurpose')el.classList.toggle('missing',!el.value.trim());if(k==='date')el.classList.toggle('missing',!el.value);if(el.tagName==='TEXTAREA')grow(el);")
# 11. 자동완성: 칸을 누르면 바로 목록, 글자를 치면 걸러짐
i = s.index("""<span class="dropbutton iconbtn" aria-hidden="true">"""); j = s.index("""</div>`}""", i)
s = s[:i] + """<button type="button" class="dropbutton iconbtn" data-acb="${k}" aria-label="${name} 목록" tabindex="-1">${I('down')}</button><div class="aclist" data-acl="${k}" role="listbox" aria-label="${name}" hidden></div>""" + s[j:]
rep("""'data-auto="'+k+'" list="native-list-'+k+'"'""", """'data-auto="'+k+'"'""")
rep("function commitAuto(k,v){", """function acShow(k,q=''){let L=R.querySelector(`[data-acl="${k}"]`);if(!L)return;let [ls,v]=autoData(k),t=q.trim().toLowerCase(),m=ls.filter(x=>!t||x.slice(1).some(y=>y.toLowerCase().includes(t)));R.querySelectorAll('.aclist').forEach(x=>{if(x!==L)x.hidden=true});L.innerHTML=m.map(x=>`<button type="button" role="option" class="${x[0]===v?'on':''}" data-acv="${x[0]}">${E(x[1])}</button>`).join('');L.hidden=!m.length;if(!L.hidden)setTimeout(()=>{if(!L.hidden){let b=L.getBoundingClientRect(),n=R.querySelector('nav').getBoundingClientRect().top;if(b.bottom>n)window.scrollBy({top:b.bottom-n+10,behavior:'smooth'})}},60)}
const acHide=()=>R.querySelectorAll('.aclist').forEach(x=>x.hidden=true);
R.addEventListener('focusin',e=>{let k=e.target.dataset.auto;if(k)acShow(k);else if(!e.target.closest('.autocomplete'))acHide()});
R.addEventListener('pointerdown',e=>{if(e.target.closest('.aclist button,.dropbutton'))return;if(!e.target.closest('.autocomplete'))acHide()});
R.addEventListener('mousedown',e=>{if(e.target.closest('.aclist button,.dropbutton'))e.preventDefault()});/* 목록을 눌러도 칸이 먼저 닫히지 않게 */
R.addEventListener('click',e=>{let o=e.target.closest('[data-acv]'),d=e.target.closest('[data-acb]'),i=e.target.closest('input[data-auto]');if(o){let k=o.closest('.aclist').dataset.acl;acHide();commitAuto(k,o.dataset.acv);document.activeElement?.blur?.()}else if(d){let k=d.dataset.acb,L=R.querySelector(`[data-acl="${k}"]`);if(L.hidden)acShow(k);else acHide()}else if(i){let L=R.querySelector(`[data-acl="${i.dataset.auto}"]`);if(L.hidden)acShow(i.dataset.auto)}});
function commitAuto(k,v){""")
rep(",pick=R.querySelector(`[data-native-auto=\"${k}\"]`)", "")
rep("if(pick)pick.value=v;", "")
rep("if(el.dataset.auto||el.dataset.nativeAuto)return;", "if(el.dataset.auto){acShow(el.dataset.auto,el.value);return}")
rep("if(el.dataset.nativeAuto){commitAuto(el.dataset.nativeAuto,el.value);return}", "")
rep(".autocomplete .dropbutton{pointer-events:none}.autocomplete .native-picker{position:absolute;right:0;top:0;height:100%;width:32px;min-width:0;opacity:0;cursor:pointer;padding:0;border:0;appearance:none;z-index:1}.autocomplete input::-webkit-calendar-picker-indicator{display:none!important}", "")
# 12. GPS: 이 기기에서 거리만 계산해 가까운 풀장·바다 5곳 (위치는 보내지도 저장하지도 않음). 자료는 풀장가이드(국내)·로컬다이버 해수욕장 목록
rep("""${gpsMsg?'<div class="notice">GPS 연동 준비 중입니다.</div>':''}""", "${gpsMsg?gpsBox():''}")
rep("GPS 현재 위치", "내 위치에서 가까운 장소")
rep("case'gps':gpsMsg=!gpsMsg;break;", "case'gps':gpsMsg=!gpsMsg;if(gpsMsg)gpsFind();break;case'gpsPick':S().site=GP.l[n].n;gpsMsg=false;break;")
rep("function envBody(){", """const KRR=['서울','경기','인천','강원','대전','세종','충북','충남','광주','전남','전북','대구','경북','부산','울산','경남','제주','울릉'];let GP={st:'',l:[]},gpsP=null;
function gpsPlaces(){return gpsP||(gpsP=Promise.all([fetch('../pools.html?v=1221').then(r=>{if(!r.ok)throw 0;return r.text()}),fetch('../beach.json?v=1218').then(r=>{if(!r.ok)throw 0;return r.json()})]).then(([h,b])=>[...[...h.matchAll(/\\{"id":"wp\\d+","name":"([^"]+)","region":"([^"]+)","lat":([\\d.]+),"lon":([\\d.]+)/g)].filter(m=>KRR.includes(m[2])).map(m=>({n:m[1],a:+m[3],o:+m[4]})),...b.b.map(x=>({n:x[0]+(x[3]?'':'해수욕장'),a:x[1],o:x[2]}))]).catch(e=>{gpsP=null;throw e}))}
const km=(a,o,p)=>{let r=Math.PI/180,x=Math.sin((p.a-a)*r/2),y=Math.sin((p.o-o)*r/2);return 12742*Math.asin(Math.sqrt(x*x+Math.cos(a*r)*Math.cos(p.a*r)*y*y))};
function gpsFind(){GP={st:'load',l:[]};let my=GP,done=(st,l=[])=>{if(my!==GP)return;GP.st=st;GP.l=l;if(gpsMsg){let b=R.querySelector('.gpsbox');if(b)b.outerHTML=gpsBox()}};if(!navigator.geolocation)return done('off');navigator.geolocation.getCurrentPosition(p=>{let a=p.coords.latitude,o=p.coords.longitude;gpsPlaces().then(l=>{let m=l.map(x=>({...x,d:km(a,o,x)})).filter(x=>x.d<=50).sort((x,y)=>x.d-y.d).slice(0,5);done(m.length?'ok':'none',m)}).catch(()=>done('net'))},e=>done(e.code===1?'off':'fail'),{maximumAge:60000,timeout:15000})}
function gpsBox(){let t={load:'가까운 장소를 찾는 중…',off:'위치를 쓸 수 없어요. 휴대폰 설정에서 위치를 허용하거나 장소를 직접 적어 주세요.',fail:'위치를 찾지 못했어요. 다시 눌러 주세요.',net:'장소 목록을 받지 못했어요. 다시 눌러 주세요.',none:'50km 안에 등록된 장소가 없어요. 장소를 직접 적어 주세요.'}[GP.st];return `<div class="gpsbox">${t?`<p>${t}</p>`:GP.l.map((x,i)=>B(`<span>${E(x.n)}</span><small>${x.d<10?x.d.toFixed(1):Math.round(x.d)} km</small>`,'gpsPick','',id(i))).join('')+'<p class="fine">위치는 이 기기에서만 쓰고 저장하지 않아요.</p>'}</div>`}
function envBody(){""")

# 13. 뒤로는 게임 위쪽 '← 뒤로' 하나로 (2026-12-21 사용자): 안쪽 화살표는 숨기고, 게임이 lbBack()을 부름. 홈이면 false → 게임이 로그북을 닫음
rep("${!['home','logs','pb','gear'].includes(page)?IB('back','back','','','뒤로'):''}", '<button type="button" data-a="back" hidden></button>')
rep("function grow(el){", "window.lbBack=()=>{if(R.querySelector('dialog[open]'))return true;if(page==='home')return false;R.querySelector('header [data-a=back]').click();return true};function grow(el){")

# 14. 숨긴 뒤로 버튼의 빈 테두리 지움 · 넓은 화면에서 양옆을 방 배경과 이어지게 · '준비중' (2026-12-22 사용자)
rep(".header::before,.header::after{", ".header [hidden]{display:none!important}.header::before,.header::after{")
rep("body{margin:0;background:#e6f3ef;", "body{margin:0;background:transparent;")
rep("min-height:100dvh;background:var(--bg);box-shadow:0 0 28px #174d5020;", "min-height:100dvh;background:var(--bg);")
rep("준비 중입니다.", "준비중")

# 15. (2026-12-23 V160 사용자) '필수'는 모두 항목 이름 바로 오른쪽 · 다이빙 줄의 톱니바퀴 → 화살표(SESSION 카드와 같은 모양), 분류·속도 칸은 처음부터 펼침
#     expanded 는 이제 '접은' 다이빙 목록 (비어 있으면 모두 펼침)
rep("""수심/거리<br>(${units.depth===units.distance?units.depth:units.depth+'/'+units.distance})${RQ}</span>""",
    """수심/거리${RQ}<br><span class="muted">(${units.depth===units.distance?units.depth:units.depth+'/'+units.distance})</span></span>""")
rep("""${IB('settings','diveOpen',expanded.has(d.id)?'selected':'',id(d.id),'다이빙 상세 설정')}</div>${expanded.has(d.id)?`""",
    """${IB(expanded.has(d.id)?'down':'up','diveOpen','ghost',id(d.id)+` aria-expanded="${!expanded.has(d.id)}"`,'다이빙 상세 설정')}</div>${!expanded.has(d.id)?`""")
rep("/* 필수 표시 */", "/* 필수 표시 */\n.drow .req .reqb{margin-left:3px;padding:1px 5px}")

# 16. (2026-12-28) 공용 글씨체 Noto Sans KR (fonts/noto, tools/build_font.py). 숫자 칸의 ui-monospace(폭이 같은 숫자)는 그대로
rep('</title><style>', '</title><link rel="stylesheet" href="../fonts/noto/noto.css?v=1"><style>')
n = len(re.findall(r"(?<=[ :])system-ui(?=,)", s)); assert n == 3, n
s = re.sub(r"(?<=[ :])system-ui(?=,)", "'Noto Sans KR',system-ui", s)

assert 'mark(' not in s and 'seed' not in s and 'demo-' not in s

open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(s)
print('logbook', len(s.encode()) // 1024, 'KB, 그림', len(assets))
