# -*- coding: utf-8 -*-
"""마린커넥트(오락실 새 사천성) → 사이트 폴더 marine-connect/ 만들기 (2026-12-19)

받은 원본 zip은 고치지 않고, 이 스크립트가 풀어서 아래 단계를 고친 뒤 빌드한다.
받은 새 버전이 오면 zip만 바꿔 다시 돌리고, 맞지 않는 단계는 여기서 고친다(게임 파일을 직접 고치지 말 것).

쓰는 법 (저장소 맨 위에서):
  LC_ALL=en_US.UTF-8 python3 -I tools/build_marine.py <zip> <node의 bin 폴더> <임시 작업 폴더(비어 있는 새 폴더)>
  예: zip = 원본보관/사천성_새로제작/MarineConnect_최종_2026-12-19.zip

하는 일
  1) zip 풀기 → 2) 아래 PATCH 적용 → 3) npm ci --ignore-scripts · npm run build · npm test(46개)
  4) dist → marine-connect/ (안 쓰는 PNG 8장 빼기, UNUSED)

리조트 연결 (CLAUDE.md 5장·V87)
  - 진주: 리조트 parent.WR_PEARL.add 가 게임마다 하루 20·오락실 합산 40에서 자름. 깎이면 게임 화면에 '오늘 오락실 진주는 다 받았어요'
  - 대전 목표 보상(첫 승 20 … 100승 100)과 방생 1마리 진주 1은 상한 밖: WR_PEARL.add(n,true)
  - 방생: 하루 10 제한 없음(방생할 때마다 1, 2026-12-19 사용자 '나'), 누적 보너스는 하루 20 안
  - 판 성공 XP: 스테이지를 깰 때 WR_PEARL.win() (게임마다 10판, 판마다 XP 3)
  - 실시간 대전·타임어택·주간 순위: 오픈 전까지 '준비중이에요.'
운영전고칠것: 대전·타임어택·순위 '준비중' 풀기 (실제 대전 서버·주간 순위 보상 서버 연결 뒤, PATCH의 SOON 3개 지우기)
운영전고칠것: 광고 하트(하루 3번, rewards.ts adHeart)는 데모 — 실제 광고로
운영전고칠것: 상점 묶음 구매는 기기 안 지갑(하트·아이템) — 서버 저장·검증
마린커넥트 기록(whales: 로 시작)은 2026-12-19부터 회원 기록에 함께 저장됨(account.js MINE, 이 기기에만 둘 것은 LOCAL).
운영전고칠것: 마린커넥트 하트·아이템·생물이 기기가 계산한 값 그대로 저장됨 → 서버에서 검증
"""
import os, sys, shutil, subprocess, zipfile

ZIP, NODEBIN, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, 'marine-connect')

SOON = "tr('준비중이에요.','Coming soon.')"
PATCH = [
  # 1. 지갑: 상한에 깎이면 안내 · 상한 밖 보상(bonus)
  ('src/wallet.ts',
   "export type Resort={get():number,lv():number,add(n:number):number,win?():number,face?():string}",
   "export type Resort={get():number,lv():number,add(n:number,free?:boolean):number,win?():number,face?():string}"),
  ('src/wallet.ts',
   " if(R){const d=w.pearls-before;if(d)R.add(d);w.pearls=R.get()}",
   " if(R){const d=w.pearls-before;if(d){const got=R.add(d);if(d>0&&got<d)capNote()}w.pearls=R.get()}"),
  ('src/wallet.ts',
   "/** 리조트 레벨 (단독 실행이면 저장값, 없으면 1) */",
   "/** 리조트 오락실 하루 진주를 다 받아 깎였을 때 (WHALES 리조트 연결, 2026-12-19) */\n"
   "function capNote(){const t=document.createElement('div');t.textContent=tr('오늘 오락실 진주는 다 받았어요','You have collected all of today\\'s arcade pearls');"
   "t.style.cssText='position:fixed;left:50%;top:16%;transform:translateX(-50%);z-index:9999;background:#FFFDF8;border:2px solid #008183;border-radius:14px;padding:10px 16px;font:700 14px/1.45 sans-serif;color:#123F50;text-align:center;max-width:80vw;box-shadow:0 4px 14px #0003;pointer-events:none';"
   "document.body.append(t);setTimeout(()=>t.remove(),2800)}\n"
   "/** 하루 상한 밖 보상 (대전 목표 보상) */\n"
   "export function bonus(n:number){const R=resort();if(R){R.add(n,true);const w=read();localStorage.setItem(storageKey,JSON.stringify(w));return}change(w=>{w.pearls+=n})}\n"
   "/** 리조트 레벨 (단독 실행이면 저장값, 없으면 1) */"),
  # 2. 대전: 판 보상은 하루 상한 안, 목표 보상은 밖
  ('src/battleRewards.ts', "import {change} from './wallet'", "import {change,read,bonus as free} from './wallet'"),
  ('src/battleRewards.ts',
   " const total=give+goals.reduce((a,g)=>a+g.pearls,0)\n save(BK,s)\n if(total)change(w=>{w.pearls+=total})",
   " const extra=goals.reduce((a,g)=>a+g.pearls,0)\n save(BK,s)\n if(give)change(w=>{w.pearls+=give})\n if(extra)free(extra)"),
  # 2-1. 방생: 1마리마다 진주 1 (하루 제한 없음·상한 밖), 누적 보너스는 하루 20 안
  ('src/battleRewards.ts', " return {pearl:today<RELEASE_DAILY?1:0,left:", " return {pearl:1,left:"),
  ('src/battleRewards.ts', " const pearl=s.today<RELEASE_DAILY?1:0\n", " const pearl=1\n"),
  ('src/battleRewards.ts', " if(pearl+bonus)change(w=>{w.pearls+=pearl+bonus})", " free(pearl)\n if(bonus){const b0=read().pearls;change(w=>{w.pearls+=bonus});bonus=Math.max(0,read().pearls-b0)}"),  # 상한에 깎이면 '방생 보너스!' 창은 실제로 받은 만큼만(0이면 안 뜸)
  # 3. 판 성공 XP (리조트 WR_PEARL.win, 게임마다 하루 10판)
  ('src/play.ts', "import {change,read,en as english} from './wallet'", "import {change,read,resort,en as english} from './wallet'"),
  ('src/play.ts',
   "   lootEarned=change(w=>clearLoot(w,level,current.stars,poolFor(level)))\n",
   "   lootEarned=change(w=>clearLoot(w,level,current.stars,poolFor(level)))\n   try{resort()?.win?.()}catch{}\n"),
  # 4. 대전·타임어택·순위: 오픈 전까지 준비중 (SOON)
  ('src/home.ts',
   "id('rank').onclick=async()=>{",
   "for(const k of ['tt','bt'])id(k).addEventListener('click',e=>{e.preventDefault();show(id(k).querySelector('span')!.textContent||'',"+SOON+");close()})\n"
   "id('rank').onclick=()=>{show(rank,"+SOON+");close()}\n"
   "const rankLater=async()=>{"),
]
UNUSED = ['ui/shell-button.png','ui/popup.png','ui/mint-button.png','ui/shell-panel.png','ui/ocean.png','ui/star.png','ui/wave.png','ui/bubbles.png']

def main():
    assert os.path.isdir(WORK) and not os.listdir(WORK), '임시 작업 폴더는 비어 있는 새 폴더여야 함'
    with zipfile.ZipFile(ZIP) as z:
        for n in z.namelist():
            assert not n.startswith('/') and '..' not in n.split('/'), n
        z.extractall(WORK)
    top = [d for d in os.listdir(WORK) if os.path.isdir(os.path.join(WORK, d))][0]
    M = os.path.join(WORK, top, 'marine-connect')
    for f, a, b in PATCH:
        p = os.path.join(M, f); s = open(p, encoding='utf-8').read()
        assert s.count(a) == 1, (f, a[:60], s.count(a))
        open(p, 'w', encoding='utf-8').write(s.replace(a, b))
    env = dict(os.environ, PATH=NODEBIN + os.pathsep + os.environ.get('PATH', ''))
    run = lambda *c: subprocess.run(c, cwd=M, env=env, check=True)
    run('npm', 'ci', '--ignore-scripts', '--no-audit', '--no-fund')
    run('npm', 'run', 'build')
    run('npm', 'test')
    D = os.path.join(M, 'dist')
    for u in UNUSED:
        os.remove(os.path.join(D, u))
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(D, OUT)
    n = sum(len(f) for _, _, f in os.walk(OUT)); sz = sum(os.path.getsize(os.path.join(r, x)) for r, _, f in os.walk(OUT) for x in f)
    print('ok', OUT, n, 'files', round(sz / 1048576, 1), 'MB')

main()
