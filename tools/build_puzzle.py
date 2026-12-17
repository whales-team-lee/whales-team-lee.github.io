"""오락실 퍼즐(WHALES Puzzle V08.6) → whales-puzzle/ (2026-12-09)
원본: 원본보관/오락실_퍼즐/WHALES_V086_Final_Project.zip
      안의 02_Current_Game/WHALES_V086_Play.html (그림 288장이 HTML 안에 들어 있는 20MB 한 파일)
직접 고치지 말고 이 스크립트에 단계를 추가한다 (deep.html·logbook 과 같은 방식).

단계
 1. 그림 나누기: HTML 안 base64 그림을 whales-puzzle/a/<내용 해시>.<확장자> 파일로 빼고 주소로 바꿈 (같은 그림은 한 파일)
    그림이 data: 주소인지 검사하던 곳은 파일 주소도 받게 고침
 (다음 단계는 아래 STEPS 에 차례로)

사용: PYTHONPATH=<PIL 있는 곳> python3 tools/build_puzzle.py <WHALES_V086_Play.html>  (아이콘 줄이기에 PIL 필요)
"""
import sys, os, re, base64, hashlib

SRC = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'whales-puzzle')
A = os.path.join(OUT, 'a')
EXT = {'image/webp': 'webp', 'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif'}

s = open(SRC, encoding='utf-8').read()


def rep(a, b, n=1):
    """정확히 n번 있는 글을 바꿈 (원본이 바뀌어 위치를 못 찾으면 멈춤)"""
    global s
    c = s.count(a)
    if c != n:
        raise SystemExit(f'찾는 글이 {c}번 있음 (기대 {n}번): {a[:80]!r}')
    s = s.replace(a, b)


# 잠금 이모지 → 메타버스와 같은 그림 아이콘 (2026-12-17)
rep('<span class="footerNote">🔒</span>', '<span class="footerNote"><img src="../logbook/icons/e_lock.svg" alt="잠김" style="width:18px;height:18px"></span>')

# ---- 1. 그림 나누기
os.makedirs(A, exist_ok=True)
for f in os.listdir(A):
    os.remove(os.path.join(A, f))
R = re.compile(r'data:(image/(?:webp|png|jpeg|gif));base64,([A-Za-z0-9+/=]+)')
files = {}


def cut(m):
    raw = base64.b64decode(m.group(2))
    name = hashlib.sha1(raw).hexdigest()[:16] + '.' + EXT[m.group(1)]
    if name not in files:
        open(os.path.join(A, name), 'wb').write(raw)
        files[name] = len(raw)
    return 'a/' + name


s = R.sub(cut, s)
# data: 주소만 받던 검사 → 파일 주소도 받음
rep("p.assets[k].length<80000&&p.assets[k].startsWith('data:image/webp;base64,')&&/^[A-Za-z0-9+/]+={0,2}$/.test(p.assets[k].slice('data:image/webp;base64,'.length))",
    "/^(a\\/[0-9a-f]{16}\\.webp|data:image\\/webp;base64,[A-Za-z0-9+/]+={0,2})$/.test(p.assets[k])")
# 아쿠아리움 화면은 글자(srcdoc) 안에 들어 있어 \/ 가 풀려 버림 → 슬래시 없는 식으로
s = s.replace(".startsWith('data:image/webp;base64,')", ".match(/^(a.[0-9a-f]{16}[.]webp|data:image.webp;base64,)/)")
print('1. 그림', len(files), '장', round(sum(files.values()) / 1e6, 1), 'MB')

# ---- 1b. 바꾼 그림: tools/puzzle_art/ (사용자가 준 새 그림)
#  스테이지 실패 움직이는 그림 V02 (WHALES_Stage_Fail_V02_4_PNG.zip, 2026-12-09): 실패 창 4장을 통째로 바꿈
import shutil
ART = os.path.join(ROOT, 'tools', 'puzzle_art')
i = s.find('V083_FRAMES='); j = s.find('}', i) + 1
fr = s[i:j]
old_fail = re.findall(r'a/[0-9a-f]{16}\.png', fr.split('"fail"')[1])
assert len(old_fail) == 4, old_fail
new_fail = []
for n in range(1, 5):
    raw = open(os.path.join(ART, f'stage_fail_0{n}.png'), 'rb').read()
    name = hashlib.sha1(raw).hexdigest()[:16] + '.png'
    open(os.path.join(A, name), 'wb').write(raw)
    new_fail.append('a/' + name)
fr2 = fr.split('"fail"')[0] + '"fail"' + fr.split('"fail"')[1]
for o, nw in zip(old_fail, new_fail):
    fr2 = fr2.replace(o, nw)
s = s[:i] + fr2 + s[j:]
for o in old_fail:  # 다른 곳에서 안 쓰면 옛 그림 파일 지움
    if o not in s:
        os.remove(os.path.join(OUT, o))
print('1b. 실패 그림 V02')

#  아이콘 2개 (2026-12-09 사용자 그림): 스톱워치 = 타임어택, 자물쇠 물고기 = 도감·아쿠아리움의 미발견 생물
#  원본 icon_*_src.webp 의 투명한 바깥을 잘라 긴 변 160px webp 로
def icon(srcname):
    from PIL import Image
    im = Image.open(os.path.join(ART, srcname)).convert('RGBA')
    im = im.crop(im.getchannel('A').getbbox())
    k = 160 / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    import io
    b = io.BytesIO(); im.save(b, 'WEBP', quality=90, method=6); raw = b.getvalue()
    name = hashlib.sha1(raw).hexdigest()[:16] + '.webp'
    open(os.path.join(A, name), 'wb').write(raw)
    return 'a/' + name
TA_ICON = icon('icon_timeattack_src.webp')
LOCK_ICON = icon('icon_locked_fish_src.webp')
# 미발견 생물: 원본 SVG 자물쇠 물고기(4곳 모두 '미발견' 자리) → 새 그림. 도감의 '흐리게 칠하기'는 이 그림에는 안 씀
k0 = s.find("data-act=\"species:${k}\">${S.fish[k]?img('01_tiles/'+k+'.png'):'<img class=\"uiGlyph\" src=\"")
g = re.search(r'src="(data:image/svg\+xml,[^"]+)"', s[k0:]).group(1)
rep(g, LOCK_ICON, 4)
rep(".species.locked img{filter:brightness(0) opacity(.4)}", ".species.locked img{filter:brightness(0) opacity(.4)}.species.locked img.uiGlyph{filter:none;object-fit:contain}")
# 타임어택: 게임 중 단계 표시, 홈 시작 버튼, 랭킹 카드 제목 앞에 스톱워치
TA = '<img class="taIco" src="' + TA_ICON + '" alt="">'
rep("${game?.type==='attack'?tr('타임어택','Time attack')+' '+game.attackStage:stageLabel()}", "${game?.type==='attack'?'" + TA + "'+tr('타임어택','Time attack')+' '+game.attackStage:stageLabel()}")
rep("${isAttackStage(S.stage)?' · '+tr('타임어택','Time attack'):''}", "${isAttackStage(S.stage)?' · " + TA + "'+tr('타임어택','Time attack'):''}")
rep("<h3>${tr('단계별 타임어택','Stage time attack')}</h3>", "<h3>" + TA + "${tr('단계별 타임어택','Stage time attack')}</h3>")
rep("</head>", "<style>.taIco{height:1.25em;width:auto;vertical-align:-.28em;margin-right:.2em}</style></head>")
print('1c. 아이콘 2개')

# ---- 2. 메타버스 진주·XP와 연결 (docs/진주경제_상점.md)
#  메타버스(index.html)가 오락실 iframe 부모로 window.WR_PEARL 을 준다. 없으면(퍼즐만 따로 열면) 원래대로.
#  퍼즐의 S.pearls 는 save() 때마다 바뀐 만큼 메타버스 진주에 더하고/빼고, 다시 메타버스 값으로 맞춤.
#  판 성공: 하루 처음 10판만 진주 2·XP 3 (WR_PEARL.win). 퍼즐에서 얻는 진주는 모두 하루 20까지 (WR_PEARL.add)
rep("function save(){try{if(testOriginal!==null",
    "function wrApi(){try{return parent!==window&&parent.WR_PEARL||null}catch(e){return null}}"
    "var wrLast=null;function wrSync(){const W=wrApi();if(!W||(typeof testOriginal!=='undefined'&&testOriginal!==null))return;"
    "const d=S.pearls-(wrLast??S.pearls);if(d)W.add(d);S.pearls=wrLast=W.get()}"
    "function save(){wrSync();try{if(testOriginal!==null")
rep("let pearls=game.type==='pearl'?6:3;S.pearls+=pearls;",
    "let pearls=wrApi()?wrApi().win():(game.type==='pearl'?6:3);S.pearls+=pearls;")
rep("const initial=()=>({stage:1,hearts:5,charge:0,pearls:100,", "const initial=()=>({stage:1,hearts:5,charge:0,pearls:0,")
rep("updateHearts();\n\nconst PACK_KEY", "wrSync();updateHearts();\n\nconst PACK_KEY")
rep("Lv.${1+Math.floor(S.xp/100)}", "Lv.${wrApi()?wrApi().lv():1+Math.floor(S.xp/100)}")
# 성공 창 글씨: 메타버스 기준(진주 2·XP 3, 10판 뒤에는 안내). 퍼즐 자체 XP의 LEVEL UP 은 메타버스 안에서는 숨김
rep("${modal.levelUp?v083Word('LEVEL UP!','#FFDA36'):''}", "${modal.levelUp&&!wrApi()?v083Word('LEVEL UP!','#FFDA36'):''}")
rep("<p>+${modal.pearls} ${tr('진주','pearls')} · +10 XP</p>",
    "<p>${wrApi()?(modal.pearls?'+'+modal.pearls+' '+tr('진주','pearls')+' · +3 XP':tr('오늘 진주 보상(10판)은 모두 받았어요','Today\\'s pearl rewards (10 games) are done')):'+'+modal.pearls+' '+tr('진주','pearls')+' · +10 XP'}</p>")
rep("${modal.progressed?'<p>+3 '+tr('진주','pearls')+' · +10 XP</p>':''}", "${modal.progressed&&!wrApi()?'<p>+3 '+tr('진주','pearls')+' · +10 XP</p>':''}")
print('2. 진주 연결')

# ---- 3. 가격·아쿠아리움 단계 (docs/진주경제_상점.md 2장)
#  하트 5 · 되돌리기 2 · 섞기 3 · 지우개 5 · 폭탄 8. 아쿠아리움 단계 가격 0·30·50·80·120·160·200·250·300·400,
#  다음 단계 조건은 '스테이지 성공 수' 대신 '발견한 종 수' 5·10·…·45
rep("const SHOP_PRICE=[10,3,5,7,10]", "const SHOP_PRICE=[5,2,3,5,8]")
COST_OLD, COST_NEW = "[0,50,100,150,200,300,400,500,600,800]", "[0,30,50,80,120,160,200,250,300,400]"
REQ_OLD, REQ_NEW = "[0,20,50,100,200,300,450,600,800,999]", "[0,5,10,15,20,25,30,35,40,45]"
rep("MARINE_REQUIREMENTS=" + REQ_OLD + ",MARINE_COSTS=" + COST_OLD, "MARINE_REQUIREMENTS=" + REQ_NEW + ",MARINE_COSTS=" + COST_NEW)
rep("LEVEL_REQUIREMENTS=" + REQ_OLD + ",LEVEL_COSTS=" + COST_OLD, "LEVEL_REQUIREMENTS=" + REQ_NEW + ",LEVEL_COSTS=" + COST_NEW)
rep("state.wins>=MARINE_REQUIREMENTS[n]", "marineCount(state)>=MARINE_REQUIREMENTS[n]")
rep("tr('다음 레벨 조건: 스테이지','Next level: clear stage')+' '+MARINE_REQUIREMENTS[S.aquarium]+' · '+tr('현재 성공','Current clears')+' '+S.wins",
    "tr('다음 레벨 조건: 발견','Next level: discover')+' '+MARINE_REQUIREMENTS[S.aquarium]+tr('종 · 현재 ',' species · now ')+marineCount(S)+tr('종','')")
rep("cleared(s)>=LEVEL_REQUIREMENTS[s.level]", "found(s)>=LEVEL_REQUIREMENTS[s.level]")
rep("'\\uc2a4\\ud14c\\uc774\\uc9c0 '+LEVEL_REQUIREMENTS[S.level]+' \\uc131\\uacf5 \\u00b7", "'\\ubc1c\\uacac '+LEVEL_REQUIREMENTS[S.level]+'\\uc885 \\u00b7")
rep("'\\uc2a4\\ud14c\\uc774\\uc9c0 '+LEVEL_REQUIREMENTS[i]+' \\uc131\\uacf5 \\u00b7", "'\\ubc1c\\uacac '+LEVEL_REQUIREMENTS[i]+'\\uc885 \\u00b7")
print('3. 가격·아쿠아리움')

# ---- 4. 난이도 곡선 (2026-12-09 사용자 확정 기준)
#  1~10단계 거의 다 깨는 연습 · 11~100단계 서서히 어려워짐 · 100단계 뒤에는 10단계마다(끝자리 1) 쉬운 판으로 숨 돌리기
#  판 만드는 규칙은 그대로 두고, 단계마다 '씨앗 번호'(0~35)를 골라 목표 난이도에 가장 가까운 판이 나오게 한다.
#  번호표는 tools/puzzle_salts.txt (999글자, 36진수). tools/puzzle_curve.html 로 다시 고른다.
SALTS = open(os.path.join(ROOT, 'tools', 'puzzle_salts.txt')).read().strip() if os.path.exists(os.path.join(ROOT, 'tools', 'puzzle_salts.txt')) else ''
rep("function stageSpecNew(stage,attack=false){\n const r=rng(stage*71237+981)",
    "const SALTS='" + SALTS + "';function SALT(s,attack){if(attack||s<=3)return 0;return parseInt(SALTS[s-1]||'0',36)||0}\n"
    "function stageSpecNew(stage,attack=false){\n const r=rng(stage*71237+981+SALT(stage,attack)*104729)")
rep("const spec=stageSpecNew(stage,attack),r=rng(stage*92821+1703)", "const spec=stageSpecNew(stage,attack),r=rng(stage*92821+1703+SALT(stage,attack)*7919)")
rep("const spec=stageSpecNew(stage,attack),profile=v086Profile(stage),r=rng(stage*92821+1703)", "const spec=stageSpecNew(stage,attack),profile=v086Profile(stage),r=rng(stage*92821+1703+SALT(stage,attack)*7919)")
print('4. 난이도 번호표', len(SALTS))

# ---- 5. 메타버스 복귀 버튼: 오락실 안에서 열렸으면 오락실 첫 화면으로 (없으면 원래 안내 창)
rep("case 'exit':modal={type:'exit'};break}", "case 'exit':{let x=null;try{x=parent!==window&&parent.WR_PUZZLE_EXIT}catch(e){}if(x){x();return}modal={type:'exit'};break}}")
print('5. 복귀 버튼')

# ---- 5b. 아쿠아빌라 MY 아쿠아리움: 메타버스가 ?view=my-aquarium 으로 열면 아쿠아리움만 보이고,
#  '돌아가기'는 MY HOME 첫 화면으로 (원본은 없는 파일 WHALES_V086_Play.html 로 가서 빈 화면이 됨)
rep("location.href='WHALES_V086_Play.html'}", "{let x=null;try{x=parent!==window&&parent.WR_PUZZLE_EXIT}catch(e){}if(x)x();else location.href='index.html?mode=normal'}}")
rep("tr('게임 홈으로 돌아가기','Return to game home')", "(new URLSearchParams(location.search).get('view')==='my-aquarium'?tr('MY HOME으로 돌아가기','Back to MY HOME'):tr('게임 홈으로 돌아가기','Return to game home'))")
print('5b. 아쿠아빌라 아쿠아리움')

# ---- 6. 운영 전 고칠 것 표시 (CLAUDE.md 14장)
MARK = """<!-- 운영전고칠것: 오락실 퍼즐 V08.6 (tools/build_puzzle.py 로 만듦, 직접 고치지 말 것)
 - 테스트 기능이 코드에 남아 있음(하트 무한·테스트 스테이지·'가상 테스트' 버튼). 오락실은 ?mode=normal 로 열지만 주소만 바꾸면 켜짐 → 지우기
 - 가상 광고 AD_TEST → 실제 광고 (광고 보상은 하트·다시하기만)
 - 랭킹·주간 리셋·보상이 기기 안 → 서버
 - 진주·기록이 기기 안(localStorage) → 서버 저장·검증
 - 난이도는 자동 풀이 기준으로만 맞춤 → 사람이 직접 하는 점검 -->
"""
rep("<!DOCTYPE html>", "<!DOCTYPE html>\n" + MARK) if s.count("<!DOCTYPE html>") == 1 else rep("<!doctype html>", "<!doctype html>\n" + MARK)
print('6. 운영 전 표시')

# ---- 끝: 저장
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(s)
print('index.html', round(len(s.encode()) / 1e3), 'KB')
