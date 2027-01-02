# -*- coding: utf-8 -*-
"""마린커넥트(오락실 새 사천성) → 사이트 폴더 marine-connect/ 만들기 (2026-12-19)

받은 원본 zip은 고치지 않고, 이 스크립트가 풀어서 아래 단계를 고친 뒤 빌드한다.
받은 새 버전이 오면 zip만 바꿔 다시 돌리고, 맞지 않는 단계는 여기서 고친다(게임 파일을 직접 고치지 말 것).

쓰는 법 (저장소 맨 위에서):
  LC_ALL=en_US.UTF-8 python3 -I tools/build_marine.py <zip> <node의 bin 폴더> <임시 작업 폴더(비어 있는 새 폴더)>
  예: zip = 원본보관/사천성_새로제작/MarineConnect_최종_2026-12-19.zip

  (타일 전용 그림을 만들려면 Pillow가 든 파이썬으로 돌릴 것)

하는 일
  1) zip 풀기 → 2) 아래 PATCH 적용 → 3) npm ci --ignore-scripts · npm run build · npm test(46개)
  4) dist → marine-connect/ (안 쓰는 PNG 8장 빼기, UNUSED · 가벼운 그림으로 바꾸기, light_art)

리조트 연결 (CLAUDE.md 5장·V87)
  - 진주: 리조트 parent.WR_PEARL.add 가 게임마다 하루 20·오락실 합산 40에서 자름. 깎이면 게임 화면에 '오늘 오락실 진주는 다 받았어요'
  - 대전 목표 보상(첫 승 20 … 100승 100)과 방생 1마리 진주 1은 상한 밖: WR_PEARL.add(n,true)
  - 방생: 하루 10 제한 없음(방생할 때마다 1, 2026-12-19 사용자 '나'), 누적 보너스는 하루 20 안
  - 판 성공 XP: 스테이지를 깰 때 WR_PEARL.win() (게임마다 10판, 판마다 XP 3)
  - 실시간 대전·타임어택·주간 순위: 오픈 전까지 '준비중'
운영전고칠것: 실시간 대전 서버(tools/mc-match)는 Edge Function 무료 한도 월 50만 번(약 1,000판) — 넘으면 유료. 타임어택 기록은 V157부터 서버가 판을 다시 풀어 보고 서버가 잰 시간으로 올림(36). 주간 순위 보상(특별 생물)은 아직 없음
짧은 광고는 tools/triple/src/tmAd.ts(2027-01-02부터 실제 광고). 광고 하트는 하루 3번(rewards.ts adHeart, 서버 mc_check도 3번)
마린커넥트 기록(whales: 로 시작)은 2026-12-19부터 회원 기록에 함께 저장됨(account.js MINE, 이 기기에만 둘 것은 LOCAL).
하트·아이템·생물·깬 단계·아쿠아리움 단계는 저장할 때 서버가 검사(docs/supabase_mcsave.sql, 38). 상점 가격·수조 가격·판 보상 규칙을 바꾸면 그 SQL도 같이 (실시간 대전 진주·목표 보상은 V156부터 서버 mc_battle_pay)
"""
import os, sys, shutil, subprocess, zipfile

ZIP, NODEBIN, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, 'marine-connect')

SOON = "tr('준비중','Coming soon')"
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
   "   lootEarned=change(w=>clearLoot(w,level,current.stars,poolFor(level),Math.random,ALL_IDS.filter(id=>!(had[id]>0)&&!met.includes(id))))\n   try{resort()?.win?.()}catch{}\n"),
  # 4. (2026-12-21 베타) 대전·타임어택·순위 모두 엶. 실시간 대전은 리조트 parent.WR_MC → Supabase Edge Function mc-match (아래 10)
  # 9. 주간 타임어택 (2026-12-21 베타): 판은 휴대폰에서 돌림(받은 대전 규칙 match.mjs 그대로, 컴퓨터 연습처럼), 끝난 기록·주간 순위는 리조트 parent.WR_TA → Supabase (docs/supabase_ta.sql)
  ('src/arena.ts',
   "import {newCode,avatar,mcb,card,el,invite,info,result,ui,RULES} from './battleUi'",
   "import {newCode,avatar,mcb,card,el,invite,info,result,ui,RULES} from './battleUi'\nimport {service as localMatch} from './match.mjs'"),
  ('src/arena.ts',
   "async function api(data:object){\n",
   "const LOCAL=trial?localMatch():null/* 타임어택은 이 기기에서, 순위는 리조트 서버 */\nasync function api(data:object){\n if(LOCAL){if((data as any).op==='rank'){const TA=(window.parent as any).WR_TA;if(!TA)throw Error('rank');return TA.rank((data as any).id)}return LOCAL({token,...data})}\n if((data as any).op!=='rank'){const MC=(window.parent as any).WR_MC;if(!MC)throw Error('mc');return MC.api({token,...data})}/* 실시간 대전 = 리조트 서버 */\n"),
  # 10. 실시간 대전 서버 (Edge Function, 무료 한도 때문에 0.18초 → 0.5초마다), 비회원은 로그인 안내
  ('src/arena.ts',
   "setInterval(()=>{if(playing&&!busy)queue=queue.then(()=>send({op:'poll'}))},180)",
   "setInterval(()=>{if(playing&&!busy)queue=queue.then(()=>send({op:'poll'}))},trial?180:500)"),
  ('src/arena.ts',
   "await send({op:'poll'})\n }catch{error()}",
   "await send({op:'poll'})\n }catch(e:any){if(e?.message==='login'){playing=false;main.classList.remove('playing');info(pop,tr('카카오 회원만','Members only'),tr('실시간 대전은 카카오 로그인 뒤에 할 수 있어요.','Log in with Kakao to play live battles.'));pop.onclose=()=>location.reload()}else if(e?.message==='full'){playing=false;main.classList.remove('playing');info(pop,tr('들어갈 수 없어요','Room full'),tr('이 방은 이미 가득 찼거나 경기가 시작됐어요.','This room is full or already playing.'));pop.onclose=()=>location.reload()}else error()}"),
  ('src/arena.ts',
   "  trialDone(r.elapsed,payLine(battleReward(matchKey,'clear')));return",
   "  try{(window.parent as any).WR_TA?.submit(r.elapsed)}catch{}\n  trialDone(r.elapsed,payLine(battleReward(matchKey,'clear')));return"),
  ('src/home.ts',
   " const {list,previous,mine,entitlements}=await (await fetch('/match',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'rank',id:player})})).json()",
   " const TA=(window.parent as any).WR_TA;if(!TA)throw 0\n const {list,previous,mine,entitlements}=await TA.rank(player)"),
  # 5. 아쿠아리움 아래 이름표: 처음엔 아래에 숨김, 빈 곳을 탭하면 올라옴, 다시 탭하거나 4초 뒤 내려감 (2026-12-21 사용자: 바닥 생물이 가려짐)
  ('src/home.ts',
   "id('vclose').onclick=()=>{",
   "{let vt=0;const vc=()=>viewer.querySelector('.vcount') as HTMLElement,hideV=()=>{clearTimeout(vt);vc()?.classList.add('vhide')},showV=()=>{const v=vc();if(!v)return;v.classList.remove('vhide');clearTimeout(vt);vt=window.setTimeout(hideV,4000)}\n"
   " viewer.addEventListener('pointerdown',e=>{const t=e.target as HTMLElement,v=vc();if(!v||v.classList.contains('vempty'))return;if(t.closest('.vcount')){showV();return}if(t.closest('.aq-fish,.aq-tip,#vclose,#vdex,#decor'))return;if(v.classList.contains('vhide'))showV();else hideV()})\n"
   " id('aqua').addEventListener('click',()=>setTimeout(hideV,0))}\n"
   "id('vclose').onclick=()=>{"),
  ('src/home.ts',
   " if(!owned.length){v.textContent=tr('스테이지를 깨면 생물이 찾아와요','Clear stages to meet creatures');return}",
   " v.classList.toggle('vempty',!owned.length);if(!owned.length){v.classList.remove('vhide');v.textContent=tr('스테이지를 깨면 생물이 찾아와요','Clear stages to meet creatures');return}"),
  ('src/mc.css',
   "#viewer .vcount .star.on{background:#ffd12e;color:#5a2a05}",
   "#viewer .vcount .star.on{background:#ffd12e;color:#5a2a05}\n"
   "#viewer .vcount{transition:transform .28s ease,opacity .28s ease}#viewer .vcount.vhide{transform:translateY(calc(100% + max(20px,env(safe-area-inset-bottom)) + 8px));opacity:0;pointer-events:none}/* 2026-12-21 WHALES: 탭하면 올라옴 */"),
  # 6. 위쪽 지갑 칸: 얼굴은 왼쪽 끝에 붙이고, Lv · 하트 · 진주는 남은 자리를 세 칸으로 똑같이 나눠 가운데 (2026-12-21 사용자)
  ('src/walletPill.ts',
   "</span><b class=\"lv\">Lv'+level()+'</b>'+i('heart')+'<b>'+w.hearts+'</b>'+(w.hearts<5?'<small>'+Math.floor(time/60)+':'+String(time%60).padStart(2,'0')+'</small>':'')+i('pearl')+'<b>'+w.pearls+'</b>'",
   "</span><span class=\"wg\"><b class=\"lv\">Lv'+level()+'</b></span><span class=\"wg\">'+i('heart')+'<span class=\"hv\"><b>'+w.hearts+'</b>'+(w.hearts<5?'<small>'+Math.floor(time/60)+':'+String(time%60).padStart(2,'0')+'</small>':'')+'</span></span><span class=\"wg'+(String(w.pearls).length>4?' lg':'')+'\">'+i('pearl')+'<b>'+w.pearls+'</b></span>'"),
  ('src/mc.css',
   ".mc-pill b.lv{font-size:14px;color:#2a86d6;margin-right:6px}",
   ".mc-pill b.lv{font-size:14px;color:#2a86d6;margin-right:6px}\n"
   "/* 2026-12-21 WHALES: 얼굴 왼쪽 끝, 나머지 세 칸 균등 */.mc-pill .wg{flex:0 1 auto;min-width:0;display:flex;align-items:center;justify-content:center;gap:4px;white-space:nowrap}.mc-pill:has(.wg){justify-content:space-evenly!important}.mc-pill .wg.lg b{font-size:.84em;letter-spacing:-.03em}/* 하트 충전 시간은 하트 숫자 밑에 가운데로 (2026-12-21 사용자) */.mc-pill .wg .hv{display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1}.mc-pill .wg .hv small{font-size:9.5px!important;line-height:1;margin:1px 0 0!important}.mc-pill .wg b{margin-right:0!important}.mc-pill .wg small{margin:0!important}.mc-pill:has(.wg){padding-left:3px!important;gap:2px!important}.wrow .mc-pill:has(.wg){width:100%;max-width:270px}html body.ocean.mcp main header>div.wallet .wp .wg{flex:0 0 auto!important;margin:0 3px!important}html body.ocean.mcp main header>div.wallet .wp .wg>img{width:24px!important;height:24px!important}/* 게임 중 위쪽 칸: 그림 크기는 그대로, 간격만 같게 */.mc-pill:has(.wg) .face{margin-left:0!important}"),
  # 11. 타일 크기 (2026-12-21 사용자: 아이폰에서 작고, 대전과 스테이지가 다름). 스테이지 판은 위아래 남기는 자리를 230→205px로 줄여 더 크게,
  #     대전·타임어택 판은 스테이지 판과 같은 타일 크기가 되게(스테이지 판 폭 × 0.86 ≈ 6칸 폭). 리조트 쪽은 게임 틀을 화면 폭 가득으로(index.html .mcw)
  ('src/play2.css',
   "width:min(100%,calc((100dvh - 230px) * .8727))!important",
   "width:min(100%,calc((100dvh - 205px) * .8727))!important"),
  # 아래 안내 줄이 있을 때(1~3스테이지·새 장애물)는 그 줄 높이만큼 판을 작게: 단추 잘림·파란 띠 (2026-12-29 감사). 트리플매치(.tm)는 판 크기를 따로 정함
  ('src/play2.css', "html body.ocean.mcp.lesson main #name{",
   "html:not(.tablet) body.ocean.mcp.lesson:not(.tm):has(#items) main #board{width:min(100%,calc((100dvh - 245px) * .8727))!important}\nhtml body.ocean.mcp.lesson main #name{"),
  ('src/arena2.css',
   "width:min(100%,calc((100dvh - 300px)*.835))",
   "width:min(calc(min(100%,calc((100dvh - 205px) * .8727)) * .88),calc((100dvh - 260px) * .837))"),# 뒤쪽 값: 짧은 화면(360×640)에서 판이 왼쪽 아래 뒤로 버튼 위에서 끝나게 (2026-12-21)
  # 12. 결과 창: 짧은 화면에서 위쪽 SUCCESS 글자가 잘리던 것 → 가운데 그림을 화면 높이에 맞춰 줄임
  ('src/arena2.css',
   "html body dialog#pop.battleRes[open] .resultChar{display:block;width:118px;",
   "html body dialog#pop.battleRes[open] .resultChar{display:block;width:min(118px,15dvh);"),
  # 13. 타임어택에도 대전과 같은 연결선 효과 (2026-12-21 사용자: 연결 효과가 안 나옴). 끝 소리는 타임어택 결과 창이 따로 내므로 out은 넘기지 않음
  ('src/arena.ts',
   " if(trial){\n  if(!timer.classList.contains('trialHud'))",
   " if(trial){\n  effects({...r,out:undefined},rev)\n  if(!timer.classList.contains('trialHud'))"),
  # 14. 스테이지 콤보 글씨는 한곳(판 위쪽 가운데)에 고정 (2026-12-21 사용자: 판 가장자리에서 글씨가 잘림)
  ('src/play.ts',
   "else comboPop(el('board'),(pa.x+pb.x)/2/960*100,(pa.y+pb.y)/2/1100*100,combo)",
   "else comboPop(el('board'),50,9,combo)"),
  # 15. 새 생물 연출과 다음 판이 겹치던 것 (2026-12-21 사용자): 새 생물을 얻은 판은 생물 연출을 먼저 보여 주고, 다 닫은 뒤 성공 창.
  #     연출·창 애니메이션이 끝나기 전에는 넘어가지 않음 — 생물 연출은 '화면을 눌러 계속' 글씨가 나오는 1.7초 뒤부터,
  #     성공 창 버튼은 별 애니메이션이 끝나는 2.3초 뒤부터, 실패 창 버튼은 1.5초 뒤부터 눌림(그 전엔 흐림)
  ('src/play.ts',
   "  function result(){\n   const won=state==='won'\n",
   "  function result(){\n   const won=state==='won'\n   if(won&&freshIds.length){const ids=freshIds;freshIds=[];void newCreatures(ids,lang==='en',(n,d)=>sound.sfx(n,d)).then(()=>result());return}\n"),
  ('src/play.ts',
   "     if(freshIds.length){const ids=freshIds;freshIds=[];setTimeout(()=>void newCreatures(ids,lang==='en',(n,d)=>sound.sfx(n,d)),1900)}\n",
   ""),
  ('src/play.ts',
   "won?'':'♥1']])\n  }\n  function updateTime(){",
   "won?'':'♥1']])\n   sheet.classList.add('wait');clearTimeout((sheet as any)._w);(sheet as any)._w=setTimeout(()=>sheet.classList.remove('wait'),won?2300:1500)\n  }\n  function updateTime(){"),
  ('src/play2.css',
   "/* 게임 판 새 그림체 (body.ocean.mcp) */",
   "/* 결과 창: 애니메이션이 끝나기 전엔 버튼이 흐리고 눌리지 않음 */\nhtml body dialog#sheet.wait button{pointer-events:none!important;opacity:.45!important}\n/* 게임 판 새 그림체 (body.ocean.mcp) */"),
  ('src/newFx.ts',
   "let ok=false;setTimeout(()=>ok=true,reduced()?200:1500)",
   "let ok=false;setTimeout(()=>ok=true,reduced()?200:1700)"),
  # 16. 새 생물 화면 글씨 겹침 (2026-12-21 사용자 아이폰): '화면을 눌러 계속'이 화면 아래 고정이라 짧은 화면에서 설명 글과 겹침
  #     → 설명 글 바로 아래(글 흐름 안)로 옮기고, 짧은 화면에서는 생물 그림·글을 위로 올림
  ('src/newFx.ts',
   "<br><small>${en?'Added to your Collection and Aquarium':'도감과 아쿠아리움에 들어갔어요'}</small></p></div>\n<div class=\"nfx-tap\">${n>1?`<span>${i+1} / ${n}</span>`:''}${en?'Tap to continue':'화면을 눌러 계속'}</div>`",
   "<br><small>${en?'Added to your Collection and Aquarium':'도감과 아쿠아리움에 들어갔어요'}</small></p><div class=\"nfx-tap\">${n>1?`<span>${i+1} / ${n}</span>`:''}${en?'Tap to continue':'화면을 눌러 계속'}</div></div>`"),
  ('src/newFx.css',
   ".nfx-tap{position:absolute;bottom:calc(46px + env(safe-area-inset-bottom));left:0;right:0;",
   ".nfx-tap{position:static;margin-top:16px;"),
  ('src/newFx.css',
   ".nfx.out{opacity:0;transition:opacity .35s}",
   ".nfx.out{opacity:0;transition:opacity .35s}\n@media (max-height:720px){.nfx-stage{top:34%}.nfx-text{top:calc(34% + 112px)}.nfx-ball{transform-origin:50% 50%}.nfx-ball img{width:170px;height:170px;inset:20px}}"),
  # 7. 판 위 아이템 타일: 한 판에 1쌍까지, 5~10단계마다 한 번 (2026-12-21 사용자: 너무 많이 나옴). 나오는 단계는 모든 기기에서 같음(고정 씨앗)
  ('src/rewards.ts',
   " if(level<3)return slots\n",
   " if(!rewardLevel(level))return slots\n"),
  ('src/rewards.ts',
   " const count=Math.min(eligible.length,1+Math.floor(random()*3)),seen=new Set<string>()",
   " const count=Math.min(eligible.length,1),seen=new Set<string>()"),
  ('src/rewards.ts',
   "// Stable slot identities prevent repeated retries from issuing the same reward twice.",
   "/** 아이템 타일이 나오는 단계: 3단계부터, 다음은 5~10단계 뒤 (WHALES 2026-12-21) */\n"
   "const RL=new Set<number>();let rlTop=0,rlR=20261221\n"
   "export function rewardLevel(level:number){if(level<3)return false;if(!rlTop){rlTop=3;RL.add(3)}while(rlTop<level){rlR=(Math.imul(rlR,1664525)+1013904223)>>>0;rlTop+=5+Math.floor(rlR/4294967296*6);RL.add(rlTop)}return RL.has(level)}\n"
   "// Stable slot identities prevent repeated retries from issuing the same reward twice."),
  ('tests/followup.test.js',
   "  if(n>=3)assert(slots.size>=2&&slots.size<=6)\n",
   "  if(n>=3)assert(slots.size===0||slots.size===2)/* WHALES: 한 판 1쌍까지 */\n  if(slots.size){if(globalThis.__rl)assert(n-globalThis.__rl>=5&&n-globalThis.__rl<=10);globalThis.__rl=n}/* 5~10단계마다 */\n"),
  # 8. 수조 생물: 헤엄·기어다니는 생물은 방향을 바꾸지 않고 한쪽으로만, 화면 끝에서 밖으로 나갔다가 반대편에서 다시 들어옴 (2026-12-21 사용자). 해초 곁(G) 생물은 그대로
  ('src/aquarium.ts',
   "  const f:Fish={el,img,x:tx,y:ty,alive:true,s}\n",
   "  const f:Fish={el,img,x:tx,y:ty,alive:true,s}\n"
   "  {const m=life(id)[2];if((m==='s'||m==='c')&&life(id)[1]!=='G'){f.dir=opts.enter==='left'?1:opts.enter==='right'?-1:(Math.random()<.5?1:-1);img.style.transform=face(id,f.dir)}}\n"),
  ('src/aquarium.ts',
   "  let nx=Math.max(0,Math.min(w,f.x+(Math.random()-.5)*w*reach));if(life(id)[1]==='G')nx=sideX(w,nx)\n",
   "  const one=(mode==='s'||mode==='c')&&life(id)[1]!=='G'\n"
   "  if(one&&f.dir===undefined)f.dir=Math.random()<.5?1:-1\n"
   "  let nx=one?f.x+f.dir!*w*reach*(.25+Math.random()*.75):Math.max(0,Math.min(w,f.x+(Math.random()-.5)*w*reach));if(life(id)[1]==='G')nx=sideX(w,nx)\n"),
  ('src/aquarium.ts',
   "  const wrap=mode==='s'&&!reduced()&&Math.random()<.22?(Math.random()<.5?-1:1):0\n  if(wrap)nx=wrap>0?this.host.clientWidth+12:-s-12\n",
   "  const wrap=one?((f.dir!>0&&nx>w)||(f.dir!<0&&nx<0)?f.dir!:0):(mode==='s'&&!reduced()&&Math.random()<.22?(Math.random()<.5?-1:1):0)\n  if(wrap)nx=wrap>0?this.host.clientWidth+12:-s-12\n"),
  ('src/aquarium.ts',
   "  const dir:1|-1=nx>f.x?1:-1,turn=(mode==='s'||mode==='c')&&f.dir!==undefined&&f.dir!==dir",
   "  const dir:1|-1=one?f.dir! as 1|-1:(nx>f.x?1:-1),turn=!one&&(mode==='s'||mode==='c')&&f.dir!==undefined&&f.dir!==dir"),
  # 난이도 (2026-12-27): 11단계부터 대표 속도(55단계 28초)로 잰 '보통 걸리는 시간'에 여유를 곱해 제한 시간을 정함. 숫자는 TEMPO 한 곳. 1~10단계는 그대로
  ('src/stages.ts', "export function stage(n:number,roll:number,ids:string[]){", """// ===== 난이도 숫자: 여기만 고치면 됨 =====
export const ITEM_MAX=2 // 한 판에 쓰는 아이템 (다섯 가지 합쳐서)
export const TEMPO={
 me:1,    // 기준 속도: 대표가 더 빠르면 줄이고 느리면 늘림 (모든 단계에 곱함)
 // [단계, 보통 걸리는 시간의 몇 배를 줄지] 사이는 고르게. 1.3배 = 10판에 1번, 1.15배 = 4판에 1번, 1.08배 = 3판에 1번쯤 짐
 room:[[10,3.4],[20,1.3],[50,1.3],[60,1.15],[150,1.15],[165,1.08],[999,1.08]] as [number,number][],
 hardEvery:10,hardFrom:20,hard:1, // 어려운 판: 20단계부터 10단계마다 (1배 = 2판에 1번)
 least:20, // 가장 짧은 시간(초)
 add:[[51,1],[76,2],[111,3],[151,4],[201,5]] as [number,number][],  // [이 단계부터, 가장자리에 더 얹는 쌍 수]
 cover:[[81,1],[151,2],[251,3]] as [number,number][]                // [이 단계부터, 장애물이 있는 판에 더 놓는 수]
}
export const isHard=(n:number)=>n>=TEMPO.hardFrom&&n%TEMPO.hardEvery===0
const from=(a:[number,number][],n:number)=>a.reduce((v,[k,x])=>n>=k?x:v,0)
/** 51단계부터 두 종류를 반씩 섞음 (2026-12-27 대표 결정): 거짓 = 적은 타일·빠른 시간, 참 = 많은 타일과 장애물·긴 시간. 두 단계씩 짝지어 하나씩이라 같은 종류는 두 판까지만 이어지고, 단계만으로 정해져 모든 기기에서 같음. 어려운 판은 번갈아 */
export function thick(n:number):boolean{
 if(n<51)return false
 if(isHard(n))return n/TEMPO.hardEvery%2===1
 if(isHard(n+1))return !thick(n+1)
 const a=n%2?n:n-1,first=((Math.imul(a,2654435761)>>>0)>>>15)%2===1   // 짝의 앞쪽
 return n%2?first:!first
}
export function room(n:number){
 if(isHard(n))return TEMPO.hard
 const k=TEMPO.room;let v=k[k.length-1][1]
 for(let i=1;i<k.length;i++)if(n<=k[i][0]){const [a,u]=k[i-1],[b,w]=k[i];v=u+(w-u)*Math.max(0,n-a)/(b-a);break}
 return v
}
/** 단계마다 더하고 빼는 초: 판 모양 때문에 이길 비율이 튀는 것을 고름. tools/marine_tune.mjs 가 만듦 (11단계부터 한 글자씩, M=0) */
const TUNE='MMMMMMMMMMNMONKMNNKNKMOKNKLKNMRLMKLNMKNOKIIJKLKKKMMNNKLMNLMMMNKONOMOKMOMNLNNNOPGNNOPMROSPNOMKONQLQOILKLNLOMPKNMPNMONKMNLMMMMLMNOJNNMLQOMJNNPGLJNHMJNKOIOLLPPMKNLKMNLMNODKONOLOKSIPNKIOLSIOKRKMMRNOMNKNNNOMNMLNNRJMMEKNMQKPNCKNMUKQOOJPLRHMOOJMPLLNMQNONNHOMQNLLKGOMKJQNJIONSKMIQHNORKOMQJMNRJMNPINLPJQJSKPODIOISKOJIHNQSLMMDLNNOKNPRLNNNGOMQKMPIGNMQHNIJJNNPJMJHIOKPOLPEMLNRKKNDHLMOLMNQIOOQJPQRINOJHOKOJONIKMNQMNMDKNMOHOLCMOQTJLOCHONSHOLRGLPUHKKPLMNDJMQOLMMDHPROLNPEKLNPIOJIJPGNJLMQIMKPILNOJMLRLNNQINQDLNNQLOMEIPHQIMKHKLPPIMOSGONMKLNMJLORKMNSLNNPLNNQHPLJIMOQGOKIHNKPKNNNJMLRKMMQJOQPMMOKJOMLHPIOINQRKMKPHOJQJPMPJNMSKJRRGLNQKKOVKLMPGNNQIOOUIMKSHONRKPMJKMQOMMMRIPNRKMOPKMMOJNJTHPKSINNPJOLOHONOJMOSKLNQJLNTLONOJKLMFLOQIMMVLNKPKNLRHONLMMMPKOMKJOMQLLMULMSPGNOQIPKRHNITLOMQIOMNJQMTLLNRILNLLMNOLMNPKNMRHOKQGNOQGMNRJQMOHMNMOOLWJLMSNLOTJMKNNMJSIMPSKQKPKOJPIOPOJOKPKLORKPNULNKQOMMDLMNPNNLOHLKQHOOOGOLOHRMSOLNQHLLNNLNRKPNMMNMCIPKSKKPQHMMQHNMOIMQVKOMPKONQMQOJOKOMLNNUKMMJHOMPKOIJHOOLKQJQKMNQIOPPLMNRKMMNKPNSHQMPK'
export const tune=(n:number)=>n>10&&TUNE[n-11]?TUNE.charCodeAt(n-11)-77:0
/** 기준 속도로 보통 걸리는 시간(초): 판이 크고 장애물이 많을수록 짝을 찾기 어려워 쌍마다 시간이 늘어남 (tools/marine_level.mjs로 잼) */
export const usual=(pairs:number,covers:number)=>TEMPO.me*(.878*pairs+.043*pairs*pairs+1.111*covers)
/** 가장자리 타일 위에 한 장씩 더 얹음 (두 장까지, 왼쪽·오른쪽 같은 자리에). 세 장 더미 옆에는 얹지 않음: 비켜 그린 타일이 옆 타일을 다 가려 누를 수 없게 됨 */
export function pile(rows:string[],pairs:number,n:number){
 const g=rows.map(r=>[...r]),at=(x:number,y:number)=>g[y]?.[x]??'.',spot:[number,number][]=[]
 g.forEach((_,y)=>{for(let x=0;x<3;x++){const ok=(c:number)=>at(c,y)==='1'&&![-1,0,1].some(a=>[-1,0,1].some(b=>at(c+a,y+b)==='3'))&&[[c-1,y],[c+1,y],[c,y-1],[c,y+1]].some(([a,b])=>at(a,b)==='.')
  if(ok(x)&&ok(5-x))spot.push([x,y])}})
 const free=spot.map((p,i)=>({p,r:Math.imul(n*31+i,2654435761)>>>0})).sort((a,b)=>a.r-b.r)
 for(let k=0;k<pairs&&k<free.length;k++){const [x,y]=free[k].p;for(const c of [x,5-x])g[y][c]=String(+g[y][c]+1)}
 return g.map(r=>r.join(''))
}
export function stage(n:number,roll:number,ids:string[]){"""),
  ('src/stages.ts', "const L=layout(SHAPES[name].rows)", "const L=layout(pile(SHAPES[name].rows,thick(n)?from(TEMPO.add,n):0,n))"),
  ('src/stages.ts', "return Math.min(8,1+Math.floor((n-OBSTACLE_FROM)/18))", "return (thick(n)?from(TEMPO.cover,n):0)+Math.min(8,1+Math.floor((n-OBSTACLE_FROM)/18))"),
  ('src/stages.ts', "const seconds=Math.max(40,Math.round(cells.length/2*per+(fixed?0:cells.filter(c=>c.z).length*2+obstacleCount(n)*3)))",
   "const seconds=n>10?Math.max(TEMPO.least,Math.round(usual(kinds,obstacleCount(n))*room(n))+tune(n)):Math.max(40,Math.round(cells.length/2*per+(fixed?0:cells.filter(c=>c.z).length*2+obstacleCount(n)*3)))"),
  ('tests/obstacles.test.js', "assert.ok(c.size<=8)", "assert.ok(c.size<=11)"),   # TEMPO.cover로 최대 11개
  # 한 판에 아이템 ITEM_MAX개까지 (쓰였을 때만 셈, 튜토리얼 임무 판은 그대로)
  ('src/play.ts', "import {rotateArt,stage,award,", "import {ITEM_MAX,rotateArt,stage,award,"),
  ('src/play.ts', "rocks:Tile[]=[],extra=0,timeUses=0,", "rocks:Tile[]=[],extra=0,timeUses=0,used=0,"),
  ('src/play.ts', "finalItem='';extra=continues=timeUses=0;", "finalItem='';extra=continues=timeUses=used=0;"),
  ('src/play.ts', "  function spend(i:number){\n   return change(w=>{if(!w.items[i])return false;w.items[i]--;return true})",
   "  const usedUp=()=>used>=ITEM_MAX&&!resort()?.tut?.()\n  function spend(i:number){\n   if(usedUp()||!change(w=>{if(!w.items[i])return false;w.items[i]--;return true}))return false\n   used++;return true"),
  ('src/play.ts', "teaching||!tiles.length||!read().items[i])return", "teaching||!tiles.length||!read().items[i]||usedUp())return"),
  ('src/play.ts', "b.disabled=!w.items[i]||(i===3&&timeUses>=TIME_MAX)", "b.disabled=!w.items[i]||(i===3&&timeUses>=TIME_MAX)||usedUp()"),
  # 아이템 줄 위 알약: 남은 횟수 (자리를 차지하지 않게 떠 있음, 튜토리얼 안내가 나올 때는 숨김)
  ('src/play.ts', "   el('name').classList.toggle('quiet',!teaching?.length)",
   "   el('name').classList.toggle('quiet',!teaching?.length)\n   el('items').dataset.left=teaching?.length||resort()?.tut?.()?'':usedUp()?tr('아이템을 다 썼어요 (한 판에 ','No items left (')+ITEM_MAX+tr('개까지)',' per stage)'):tr('아이템 남은 횟수 ','Item uses left ')+(ITEM_MAX-used)"),
  ('src/play2.css', "html body #name.quiet{visibility:hidden}", "html body #name.quiet{visibility:hidden}\nhtml body.ocean.mcp:not(.tm) main #items{position:relative}\n#items[data-left]:not([data-left=''])::before{content:attr(data-left);position:absolute;left:50%;bottom:calc(100% + 11px);transform:translateX(-50%);padding:2px 12px;background:#fff;border:2px solid #050302;border-radius:14px;color:#14324d;font:900 13px/1.4 ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif;white-space:nowrap;pointer-events:none;z-index:4}"),
]
PATCH += [
  # ── 2026-12-21 사용자 휴대폰 점검 2차 ──
  # 17. 작은 버튼(빼기·방생·대표로 설정·모두 넣기 등) 글씨 위 흰 점, START·READY 글씨 위 흰 돌 = 반짝임 장식 → 뺌
  ('src/mc.css', ".mcb.sm::before{left:10px;top:5px;width:9px;height:4px}", ".mcb.sm::before{content:none}"),
  ('src/play2.css',
   "html body dialog#sheet.cue[open]::backdrop{",
   "html body dialog#sheet.cue[open]::before{content:none!important}\nhtml body dialog#sheet.cue[open]::backdrop{"),
  # 18. 타일 속 생물 크게: 타일 전용 그림(tiles/t, 아래 tile_art가 만듦)을 124 크기로. 도감·아쿠아리움은 원래 그림 그대로
  ('src/play.ts', "this.load.image(id,'./tiles/'+id+'.webp')}", "this.load.image(id,'./tiles/t/'+id+'.webp')}"),
  ('src/play.ts',
   "const image=this.add.image(x,y-(isItem?3:7),rocky?'base':a.id).setDisplaySize(isItem?90:106,isItem?90:106)",
   "const image=this.add.image(x,y-(isItem?3:6),rocky?'base':a.id).setDisplaySize(isItem?90:124,isItem?90:124)"),
  ('src/play.ts', "this.add.image(0,-7,tile.id).setDisplaySize(106,106)", "this.add.image(0,-6,tile.id).setDisplaySize(124,124)"),
  ('src/arena.ts', "img.src='./tiles/'+tile+'.webp'", "img.src='./tiles/t/'+tile+'.webp'"),
  ('src/battleEffects.ts', "image.src='./tiles/'+hit.id+'.webp'", "image.src='./tiles/t/'+hit.id+'.webp'"),
  ('src/arena2.css', "padding:12% 12% 15%;background:url(/ui/tile_base.png)", "padding:2.4% 4.4% 8.4%;background:url(/ui/tile_base.png)"),
  # 19. 아쿠아리움 꾸미기: 수조를 크게, 아래 창은 세 줄(수조 고르기·대표 / 생물 한 줄 옆으로 밀기 / 모두 넣기·빼기·저장).
  #     다음 수조 열기는 마지막 수조에서 ▶ 를 누르면 나옴(peek). 새 생물 등장 효과는 제목 줄 오른쪽
  ('src/home.ts',
   "'</h2><span></span></div><div class=\"aq-tank preview\"></div><section>",
   "'</h2><button class=\"mcb g sm fxbtn\"></button></div><div class=\"pwrap\"><div class=\"aq-tank preview\"></div><span class=\"dhint\">'+tr('누르면 1마리 넣기 · − 빼기','Tap to add · − to remove')+'</span></div><section>"),
  ('src/home.ts',
   "<b class=\"tiername\"></b><button class=\"mc-round nxt\" aria-label=\"다음\">▶</button></div><button class=\"mcb sm mainbtn\"></button><small class=\"tiernext\"></small><div class=\"up\"></div><div class=\"dn\"></div></div><div class=\"opt\"><b>'+tr('한꺼번에','All at once')+'</b><div class=\"seg\"></div></div><div class=\"opt\"><b class=\"cnt\"></b><small>'+tr('누르면 1마리 넣기 · − 빼기','Tap to add · − to remove')+'</small></div><div class=\"grid\"></div><div class=\"opt\"><b>'+tr('새 생물 등장 효과','New creature effect')+'</b><button class=\"mcb g sm fxbtn\"></button></div><button class=\"mcb y save\">'+tr('저장','Save')+'</button></section>'",
   "<span class=\"tn\"><b class=\"tiername\"></b><small class=\"cnt\"></small><small class=\"tiernext\"></small></span><button class=\"mc-round nxt\" aria-label=\"다음\">▶</button></div><div class=\"dn\"></div><button class=\"mcb sm mainbtn\"></button><div class=\"up\"></div></div><div class=\"grid\"></div><div class=\"opt last\"><div class=\"seg\"></div><button class=\"mcb y sm save\">'+tr('저장','Save')+'</button></div></section>'"),
  ('src/home.ts',
   " let cur=curTank(s),fx=s.fx\n",
   " let cur=curTank(s),fx=s.fx,peek=false\n"),
  ('src/home.ts', "url('+new URL(aquaBg(cur,!!aquaSettings()", "url('+new URL(aquaBg(cur+(peek?1:0),!!aquaSettings()"),
  ('src/home.ts',
   "textContent=cur+tr('번 아쿠아리움 · ',' · ')+sceneName(AQUA_TIERS[cur-1])",
   "textContent=(cur+(peek?1:0))+tr('번 · ',' · ')+sceneName(AQUA_TIERS[cur-1+(peek?1:0)]);panel.classList.toggle('peek',peek)"),
  ('src/home.ts',
   "'★ '+tr('대표 아쿠아리움','Main aquarium'):'☆ '+tr('대표로 설정','Set as main')",
   "'★ '+tr('대표','Main'):'☆ '+tr('대표로','Set main')"),
  ('src/home.ts', ".disabled=cur<=1\n", ".disabled=cur<=1&&!peek\n"),
  ('src/home.ts', ".disabled=cur>=tier\n", ".disabled=peek||(cur>=tier&&!next?.bg)\n"),
  ('src/home.ts', "const note=panel.querySelector('.tiernext')!;up.innerHTML=''", "const note=panel.querySelector('.tiernext')!;note.textContent='';up.innerHTML=''"),
  ('src/home.ts',
   "  if(!next){note.textContent=tr('모든 아쿠아리움을 열었어요','All aquariums opened');return}\n  if(!next.bg){note.textContent=tr('다음 아쿠아리움 · ','Next · ')+sceneName(next)+tr(' (배경 준비 중)',' (coming soon)');return}\n",
   "  if(!peek||!next)return\n"),
  ('src/home.ts',
   "note.textContent=tr('다음 아쿠아리움 · ','Next · ')+sceneName(next)+' · Lv'+next.lv+tr('에 열려요',' to unlock');return}\n  note.textContent=tr('다음 아쿠아리움 · ','Next · ')+sceneName(next)\n",
   "note.textContent='Lv'+next.lv+tr('에 열 수 있어요',' to unlock');return}\n  note.textContent=tr('진주로 열 수 있어요','Unlock with pearls')\n"),
  ('src/home.ts', "tier:tier+1});cur=tier+1;wallet()", "tier:tier+1});cur=tier+1;peek=false;wallet()"),
  ('src/home.ts', "tr('남은 생물 모두 넣기','Add all left')", "tr('모두 넣기','Add all')"),
  ('src/home.ts', "cnt.textContent=tr('이 아쿠아리움 ','This aquarium ')+n+tr('마리','')", "cnt.textContent=peek?'':n+tr('마리',' creatures')"),
  ('src/home.ts', "fxb.textContent=fx?tr('켜짐','On'):tr('꺼짐','Off')", "fxb.textContent=tr('등장 효과 ','Effect ')+(fx?tr('켜짐','On'):tr('꺼짐','Off'))"),
  ('src/home.ts',
   "  grid.innerHTML=''\n  for(const t of catalog){",
   "  const gx=grid.scrollLeft;grid.innerHTML=''\n  for(const t of [...catalog].sort((a,b)=>+owned.includes(b.id)-+owned.includes(a.id))){"),
  ('src/home.ts', "  preview.fill(tankList(T,cur).filter(id=>owned.includes(id)))", "  grid.scrollLeft=gx;preview.fill(peek?[]:tankList(T,cur).filter(id=>owned.includes(id)))"),
  ('src/home.ts', "onclick=()=>{if(cur>1){cur--;paintTier();draw()}}", "onclick=()=>{if(peek)peek=false;else if(cur>1)cur--;else return;paintTier();draw()}"),
  ('src/home.ts',
   "onclick=()=>{if(cur<(aquaSettings().tier??1)){cur++;paintTier();draw()}}",
   "onclick=()=>{const t=aquaSettings().tier??1;if(cur<t)cur++;else if(AQUA_TIERS[t]?.bg)peek=true;else return;paintTier();draw()}"),
  ('src/mc.css',
   "#decorpanel .cell .left{bottom:2px}",
   """#decorpanel .cell .left{bottom:2px}
/* 2026-12-21 WHALES: 수조 크게, 아래 창은 세 줄 */
#decorpanel .phead{padding-top:max(8px,env(safe-area-inset-top));padding-bottom:8px}#decorpanel .phead h2{text-align:left;font-size:17px;white-space:nowrap}#decorpanel .phead .fxbtn{flex:none;min-height:32px;padding:0 10px;font-size:12px}
#decorpanel .pwrap{position:relative;flex:1 1 0;min-height:0}#decorpanel .preview{position:absolute;inset:0;height:auto;min-height:0;background-position:center 60%}
#decorpanel .dhint{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);padding:5px 12px;border-radius:12px;background:#04294ab8;color:#fff;font-size:12px;font-weight:800;white-space:nowrap;pointer-events:none;animation:dhint 4.5s forwards}@keyframes dhint{0%,80%{opacity:1}100%{opacity:0}}
#decorpanel section{flex:none;overflow:visible;padding:8px 12px max(10px,env(safe-area-inset-bottom))}#decorpanel section>*+*{margin-top:6px}
#decorpanel .opt.tier{flex-direction:row;align-items:center;gap:8px;padding:0;background:none;border:0;border-radius:0}#decorpanel .opt.tier .tsw{flex:1;width:auto;min-width:0;gap:6px}#decorpanel .tn{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;line-height:1.2}#decorpanel .opt.tier .tsw .tn b{flex:none;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:15px}#decorpanel .tn small:empty{display:none}#decorpanel .opt.tier .mainbtn{flex:none;margin:0;min-height:36px;align-self:center}#decorpanel .opt.tier .up{width:auto;margin:0;flex:none}#decorpanel .opt.tier .up .mcb{width:auto;min-height:36px}#decorpanel .opt.tier .dn{width:auto;margin:0;flex:none;gap:4px}#decorpanel .opt.tier .dn .mcb{padding:0 8px;min-height:36px}
#decorpanel .grid{display:flex;gap:11px;overflow-x:auto;overflow-y:hidden;margin-left:-12px;margin-right:-12px;padding:9px 14px 5px;scrollbar-width:none;-webkit-overflow-scrolling:touch}#decorpanel .grid::-webkit-scrollbar{display:none}#decorpanel .grid .cell{flex:0 0 62px;width:62px}
#decorpanel .opt.last{gap:8px}#decorpanel .opt.last .seg{flex:2;gap:8px}#decorpanel .opt.last .seg .mcb{flex:1;min-width:0;min-height:42px;padding:0 6px;white-space:nowrap}#decorpanel .opt.last .save{flex:1.1;width:auto;margin:0;min-height:42px;font-size:16px}
#decorpanel.peek .mainbtn,#decorpanel.peek .dn{display:none}#decorpanel.peek .grid,#decorpanel.peek .seg{opacity:.35;pointer-events:none}#decorpanel.peek .preview::after{content:'';position:absolute;inset:0;background:#04294a66 url(/ui/lock.png) center/56px no-repeat}"""),
  # 20. 999단계까지 생물 100종 모두 (2026-12-21 사용자). 나올 확률과 개수는 그대로이고, 정해진 판에서 '아직 못 만난 생물'을 줌:
  #     50의 배수 판은 늘 · 10의 배수 판은 못 만난 종 수가 남은 10의 배수 판 수(999 포함) 이상일 때만 · 999판은 남은 종 모두
  ('src/rewards.ts', "ids:string[],roll=Math.random):Loot[]{", "ids:string[],roll=Math.random,unmet:string[]=[]):Loot[]{"),
  ('src/rewards.ts',
   " if(level%10===0||roll()<(high?.4:.2))grant(ids[Math.floor(roll()*ids.length)],1)\n",
   " const fresh=unmet.filter(id=>ids.includes(id))\n if(level===999&&fresh.length){for(const id of fresh)grant(id,1);return loot}\n"
   " const must=level%50===0||level%10===0&&unmet.length>=(1000-level)/10+1,from=must&&fresh.length?fresh:ids\n"
   " if(level%10===0||roll()<(high?.4:.2))grant(from[Math.floor(roll()*from.length)],1)\n"),
  ('tests/followup.test.js',
   "test('bundle purchase and local ad daily limit'",
   "test('WHALES: all 100 creatures by stage 999',()=>{\n const B=ids,U=Array.from({length:16},(_,i)=>'uri'+i),all=[...B,...U];let sum=0,last=0\n"
   " for(let g=0;g<1500;g++){const w=inventory(0),met=new Set();for(let n=1;n<=999;n++){const pool=n<151?B:all\n"
   "  const l=clearLoot(w,n,3,pool,Math.random,all.filter(x=>!met.has(x))).filter(x=>all.includes(x.id));for(const x of l){assert(pool.includes(x.id));sum+=x.count;if(n===999&&!met.has(x.id))last++;met.add(x.id)}}\n"
   "  assert.equal(met.size,100)}\n console.log('creatures per run',sum/1500,'given at 999',last/1500)\n})\ntest('bundle purchase and local ad daily limit'"),
  # 21. 리조트(방명록 수조의 톱니)에서 열었으면 아쿠아리움을 닫을 때 게임 첫 화면이 아니라 방명록으로 돌아감 (2026-12-22, 위쪽 띠를 숨긴 뒤)
  ('src/home.ts', "id('vclose').onclick=()=>{\n", "id('vclose').onclick=()=>{\n try{if((window.frameElement as HTMLElement|null)?.dataset.aq){(parent as any).WR_PUZZLE_EXIT();return}}catch{}\n"),
  # 22. 실시간 대전·타임어택·컴퓨터와 연습의 효과음을 스테이지와 같게 (2026-12-22 사용자): 고르면 tap, 다른 그림이거나 길이 막히면 wrong + 진동.
  #     서버 답을 기다리지 않고 이 기기에서 판단(소리만, 규칙은 그대로). 연습(demo.ts)도 큰 타일 그림을 씀
  ('src/battleEffects.ts', "  sound.sfx('click')\n", ""),
  ('src/battleEffects.ts', "import type {Point} from './engine'\n", """import {route,type Point} from './engine'
import {vibrate} from './preferences'
"""),
  ('src/battleEffects.ts', "type Hit={", """/** 누른 소리. pick = 내가 골라 둔 칸 (상태가 오면 sync로 맞춤, 대전은 2초 뒤 풀림) */
export function tapSounds(grid:HTMLElement,sound:Chimes,trial:()=>boolean){
 let pick=-1,at=0,cells:string[]=[]
 window.addEventListener('pointerdown',()=>sound.preload(['tap','wrong','match1','match2','match3','match4','match5','win','fail']),{once:true})
 grid.addEventListener('pointerdown',e=>{
  const i=[...grid.children].indexOf((e.target as Element).closest('button')!)
  if(i<0||!cells[i])return
  if(!trial()&&performance.now()-at>2000)pick=-1
  const board=cells.map((id,k)=>({id,x:k%6,y:Math.floor(k/6),z:0})).filter(t=>t.id),of=(k:number)=>board.find(t=>t.y*6+t.x===k)
  const a=pick>=0?of(pick):undefined,b=of(i)!,el=grid.children[i]
  if(!trial()&&el.hasAttribute('data-team')&&!el.classList.contains('mine')&&i!==pick){sound.sfx('tap');return}/* 다른 사람이 고른 칸 */
  if(!a||a===b){sound.sfx('tap');pick=a?-1:i;at=performance.now();return}
  if(a.id===b.id&&route(board,a,b)){pick=-1;return}/* 짝: 맞춤 소리는 연결선과 함께 */
  sound.sfx('wrong');vibrate(25);pick=a.id===b.id?-1:i;at=performance.now()
 })
 return (tiles:string[],mine:number)=>{cells=tiles;if(performance.now()-at>350)pick=mine}
}
type Hit={"""),
  ('src/arena.ts', "import {battleEffects} from './battleEffects'", "import {battleEffects,tapSounds} from './battleEffects'"),
  ('src/arena.ts', "const effects=battleEffects(grid,sound)\n", "const effects=battleEffects(grid,sound),tapSync=tapSounds(grid,sound,()=>trial)\n"),
  ('src/arena.ts', "  if(trial&&rev>=0)sound.sfx('tap')\n", ""),
  ('src/arena.ts', " for(const b of grid.children){b.removeAttribute('data-team');b.classList.remove('mine')}\n", " tapSync(r.tiles,r.locks[r.seat]?.[0]??-1)\n for(const b of grid.children){b.removeAttribute('data-team');b.classList.remove('mine')}\n"),
  ('src/demo.ts', "import {battleEffects} from './battleEffects'", "import {battleEffects,tapSounds} from './battleEffects'"),
  ('src/demo.ts', "const effects=battleEffects(grid,sound)\n", "const effects=battleEffects(grid,sound),tapSync=tapSounds(grid,sound,()=>false)\n"),
  ('src/demo.ts', "  Array.from(grid.children).forEach((b,i)=>{\n   const owner", "  tapSync(r.tiles,r.locks[0]?.[0]??-1)\n  Array.from(grid.children).forEach((b,i)=>{\n   const owner"),
  ('src/demo.ts', "pic.src='./tiles/'+id", "pic.src='./tiles/t/'+id"),
  # 23. 설정의 '기본값 복원'은 창을 닫지 않고 그 자리에서 값만 되돌림 (2026-12-22 사용자)
  ('src/settingsPop.ts', "()=>{savePreferences({...defaults});d.close()})\n", "()=>{savePreferences({...defaults});openSettings(d);const r=d.querySelector('[data-rst]') as HTMLButtonElement;r.textContent=tr('되돌렸어요','Restored');setTimeout(()=>{r.textContent=tr('기본값 복원','Restore defaults')},1400)})\n d.lastElementChild!.setAttribute('data-rst','')\n"),
  # 24. '준비중'으로 통일 (2026-12-22 사용자)
  ('src/dexPage.ts', "tr('정보 준비 중',", "tr('정보 준비중',"),
  # 25. 아쿠아리움 생물 말풍선 (2026-12-22 사용자): 꼬리가 '빼기' 버튼 위에 마름모로 보이던 것 → 상자 아래 세모. 상자는 화면 안에 머물고 꼬리만 생물을 가리킴, 위쪽 생물은 상자를 아래에
  ('src/home.ts', " tip.style.left=(r.left-v.left+r.width/2)+'px';tip.style.top=(r.top-v.top)+'px'\n viewer.append(tip);const t=tip;", """ viewer.append(tip);const t=tip,W=viewer.offsetWidth,z=v.width/W||1,tw=t.offsetWidth,th=t.offsetHeight/* z = PC에서 화면이 커진 배율 */
 const L=(r.left-v.left)/z,R=(r.right-v.left)/z,Y=(r.top-v.top)/z,cx=(Math.max(0,L)+Math.min(W,R))/2,x=Math.max(8,Math.min(W-tw-8,cx-tw/2)),down=Y-th-12<vtank.offsetTop
 t.classList.toggle('down',down);t.style.left=x+'px';t.style.top=(down?(r.bottom-v.top)/z+12:Y-th-12)+'px';t.style.setProperty('--tx',Math.max(22,Math.min(tw-22,cx-x))+'px')
 """),
  ('src/mc.css', ".aq-tip{position:absolute;z-index:3;transform:translate(-50%,-110%);", ".aq-tip{position:absolute;z-index:3;box-sizing:border-box;max-width:calc(100% - 16px);"),
  ('src/mc.css', ".aq-tip::after{content:'';position:absolute;left:50%;bottom:-8px;width:12px;height:12px;background:#fff;border-right:2.2px solid var(--ol);border-bottom:2.2px solid var(--ol);transform:translateX(-50%) rotate(45deg)}",
   ".aq-tip>span{min-width:0;overflow:hidden;text-overflow:ellipsis}.aq-tip>button{flex:none}.aq-tip::before,.aq-tip::after{content:'';position:absolute;left:calc(var(--tx,50%) - 2.2px);top:100%;transform:translateX(-50%);border:solid transparent;border-width:13px 11px 0;border-top-color:var(--ol)}.aq-tip::after{border-width:9.5px 8px 0;border-top-color:#fff}"
   ".aq-tip.down::before,.aq-tip.down::after{top:auto;bottom:100%;border-width:0 11px 13px;border-color:transparent transparent var(--ol)}.aq-tip.down::after{border-width:0 8px 9.5px;border-bottom-color:#fff}"),
  ('src/mc.css', "@keyframes aqTip{from{transform:translate(-50%,-80%) scale(.6);opacity:0}}", "@keyframes aqTip{from{transform:translateY(8px) scale(.9);opacity:0}}"),
]

PATCH += [
  # 26. 대전 초대 링크 (2026-12-22 사용자: 카카오톡에서 404) — 주소에 marine-connect/가 빠져 있었음. 리조트 주소로 보내
  #     리조트가 로그인 뒤 오락실 대전 화면에 그 방 코드를 넣어 엶(index.html goLink ?go=mc&code=)
  ('src/battleUi.ts', " const url=location.origin+'./arena.html?mode=2&code='+code\n", " const url=new URL('../?go=mc&code='+code,location.href).href\n"),
  # 27. 방 코드 칸이 입력칸으로 안 보임 (2026-12-22 사용자: 코드를 넣는 창이 없어요) → 안내 글·연필 그림, 누르면 글자 모두 선택, 사용법에 순서
  ('src/arena.ts', "c.append(el('p','label',tr('방 코드','Room code')),code,row)",
   "c.append(el('p','label',tr('방 코드 · 눌러서 친구 코드 입력','Room code · tap to enter a friend\\'s code')),code,row);code.onfocus=code.onclick=()=>setTimeout(()=>code.select(),0)"),
  ('src/arena.ts', ":RULES())", ":RULES()+tr('\\n\\n친구와 대전하는 법\\n1. 한 사람이 초대하기로 방 코드를 보내요.\\n2. 친구는 방 코드 칸을 눌러 같은 코드를 넣어요.\\n3. 두 사람 모두 1 : 1 대전을 누르면 시작해요.','\\n\\nPlay with a friend\\n1. One player sends the room code with Invite.\\n2. The friend taps the room code box and enters the same code.\\n3. Both tap 1 vs 1 to start.'))"),
  ('src/arena2.css', ".ar input.code:focus{border-color:#2a86d6}",
   ".ar input.code:focus{border-color:#2a86d6}.ar input.code{padding-right:44px;background-image:url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M4 20l1-4L16 5l3 3L8 19z' fill='%23ffd34d' stroke='%23123F50' stroke-width='1.8' stroke-linejoin='round'/%3E%3Cpath d='M14 7l3 3' stroke='%23123F50' stroke-width='1.8'/%3E%3C/svg%3E\");background-repeat:no-repeat;background-position:right 14px center;background-size:22px}"),
  # 28. 타임어택·대전 결과 창 SUCCESS! 글자가 왼쪽으로 치우침 (2026-12-22 사용자) → 가운데
  ('src/arena2.css', "html body dialog#pop.battleRes[open] h2.resultWord img{width:min(70%,240px);height:auto}",
   "html body dialog#pop.battleRes[open] h2.resultWord{text-align:center}html body dialog#pop.battleRes[open] h2.resultWord img{width:min(70%,240px);height:auto;display:block;margin:0 auto!important}"),
  # 29. 결과 창 WIN·LOSE 글자가 여전히 왼쪽 (2026-12-22 사용자) → 창 제목 공통 규칙의 폭 제한(max-width)이 제목 칸을 좁혀 왼쪽에 붙임. 결과 제목만 풀어 줌
  #     + 30번 카운트다운 글자 모양
  ('src/arena2.css', "html body dialog#pop.battleRes[open] h2.resultWord{text-align:center}html body dialog#pop.battleRes[open] h2.resultWord img{width:min(70%,240px)",
   "html body dialog#pop.battleRes[open] h2.resultWord{text-align:center;max-width:none!important;width:auto!important}"
   ".cdown{position:fixed;inset:0;z-index:80;display:flex;align-items:center;justify-content:center;background:#04294a99;color:#fff;font-family:inherit;font-weight:900;font-size:min(36vw,150px);line-height:1;letter-spacing:.02em;text-shadow:0 6px 0 #0b3a66,0 0 26px #0009;pointer-events:auto;user-select:none;-webkit-user-select:none}"
   ".cdown.word{font-size:min(18vw,80px);color:#FFD23F}.cdown.pop{animation:cdPop .45s cubic-bezier(.3,1.6,.5,1)}@keyframes cdPop{from{transform:scale(.35);opacity:0}}"
   "html body dialog#pop.battleRes[open] h2.resultWord img{width:min(70%,240px)"),
  # 30. 시작 신호 (2026-12-22 사용자: 접속자가 들어오면 3초 카운트 → READY → START). 대전은 서버가 정한 시작 시각(elapsed가 음수인 동안)을,
  #     타임어택은 이 기기에서 5초를 센 뒤 판을 받음. 그동안은 판을 가리고 누르기를 막음 (서버 tools/mc-match/index.ts CD와 같은 5초)
  ('src/arena.ts', " if(!r.started){waiting(r);return}",
   """ if(!r.started){waiting(r);return}
 if(!trial&&r.elapsed<0){waiting(r);cdRun(performance.now()-r.elapsed);return}"""),
  ('src/arena.ts', "function render(r:any){",
   """let cdEl:HTMLElement|null=null
function cdRun(at:number){
 if(cdEl)return
 const box=el('div','cdown');cdEl=box;document.body.append(box);let last=''
 const iv=setInterval(()=>{
  const left=at-performance.now()
  const t=left>4000?'3':left>3000?'2':left>2000?'1':left>0?'READY':'START!'
  if(t!==last){last=t;box.textContent=t;box.className='cdown'+(t.length>1?' word':'');void box.offsetWidth;box.classList.add('pop');sound.sfx(t==='START!'?'match3':'tap')}
  if(left<=0){clearInterval(iv);if(!trial&&playing&&!busy)queue=queue.then(()=>send({op:'poll'}));setTimeout(()=>{box.remove();cdEl=null},800)}
 },50)
}
function render(r:any){"""),
  ('src/arena.ts', " mode=n;lobby.replaceChildren();note.textContent=tr('연결 중…','Connecting…')\n",
   " mode=n;lobby.replaceChildren();note.textContent=tr('연결 중…','Connecting…')\n if(trial){note.textContent='';cdRun(performance.now()+5000);await new Promise(res=>setTimeout(res,5000))}\n"),
  # 31. 동시에 누르기 (2026-12-22 사용자: 한 명이 안 눌림): 누른 칸의 생물 이름(id)도 보내 서버가 판 번호가 바뀌어도 같은 생물이면 받음.
  #     먼저 누른 사람이 가져가 내 누르기가 진 경우(서버 답의 miss: 상대가 그 칸·마지막 두 칸·두 칸뿐인 같은 생물을 먼저 잡음)는 실패 소리 + 진동. 이미 상대 색이던 칸은 tapSounds가 소리를 냄
  ('src/arena.ts', "import {applyQuality} from './preferences'", "import {applyQuality,vibrate} from './preferences'"),
  ('src/arena.ts', " busy=true\n try{const r=await api(data);lastContact=Date.now();render(r)}catch{",
   " busy=true\n let out:any=null\n try{const r=await api(data);lastContact=Date.now();render(r);out=r}catch{"),
  ('src/arena.ts', "finally{busy=false}\n}", "finally{busy=false}\n return out\n}"),
  ('src/arena.ts', "b.append(img);b.onclick=()=>{const version=rev;queue=queue.then(()=>send({op:'tap',i,rev:version}))}",
   "b.append(img);b.onclick=()=>{const version=rev,taken=b.hasAttribute('data-team')&&!b.classList.contains('mine');queue=queue.then(()=>send({op:'tap',i,rev:version,id:tile})).then((x:any)=>{if(!trial&&!taken&&x?.miss){sound.sfx('wrong');vibrate(25)}})}"),
  # 32. 상대가 먼저 고른 칸을 누르면 실패 소리 + 진동 (전에는 고를 때와 같은 tap 소리)
  ('src/battleEffects.ts', "{sound.sfx('tap');return}/* 다른 사람이 고른 칸 */", "{sound.sfx('wrong');vibrate(25);return}/* 다른 사람이 고른 칸 */"),
  # 33. '다시 대전' (2026-12-22 사용자: 누르면 나가짐, 같은 상대와 한 번 더) → 첫 화면 대신 같은 방 코드·같은 인원으로 바로 다시 들어가 상대를 기다림
  ('src/arena.ts', "again:()=>location.href='./arena.html?mode=2&code='+code.value.toUpperCase(),",
   "again:()=>{sessionStorage.setItem('mc:again',String(mode));location.href='./arena.html?mode=2&code='+code.value.toUpperCase()},"),
  ('src/arena.ts', " battleLobby()\n try{",
   " battleLobby()\n {const ag=Number(sessionStorage.getItem('mc:again'));sessionStorage.removeItem('mc:again');if((ag===2||ag===4)&&!sessionStorage.getItem(sessionKey))void go(ag)}\n try{"),
]

PATCH += [
  # 34. (2026-12-23 튜토리얼 임무, 지침 1-3) 스테이지 한 판이 끝나면(이기든 지든) 리조트 WR_PEARL.played(), 임무 중(WR_PEARL.tut())에는 하트를 쓰지 않음
  ('src/wallet.ts',
   "win?():number,face?():string}",
   "win?():number,face?():string,played?():void,tut?():boolean}"),
  ('src/play.ts',
   "   change(w=>{if(w.hearts>0){if(w.hearts>=5)w.at=Date.now();w.hearts--}})\n",
   "   if(!resort()?.tut?.())change(w=>{if(w.hearts>0){if(w.hearts>=5)w.at=Date.now();w.hearts--}})\n"),
  ('src/play.ts',
   "   if(!read().hearts){\n",
   "   if(!read().hearts&&!resort()?.tut?.()){\n"),
  ('src/play.ts',
   "(n,d)=>sound.sfx(n,d)).then(()=>result());return}\n",
   "(n,d)=>sound.sfx(n,d)).then(()=>result());return}\n   try{resort()?.played?.()}catch{}\n"),
]

PATCH += [
  # 35. (2026-12-23 V156) 실시간 대전 보상은 서버가 셈: 경기가 끝나면 리조트 WR_MC.pay(경기 번호표) → 서버 mc_battle_pay(docs/supabase_mc.sql)가
  #     한 판 진주(하루 20)·목표 보상을 정함. 판 진주는 지갑(하루 상한 안), 목표 보상은 리조트가 서버 기록 뒤 바로 더함.
  #     비회원·서버 문장을 아직 안 돌렸으면(null) 예전처럼 기기 계산. 서버 오류면 보상 없음
  ('src/battleRewards.ts',
   "export const RELEASE_DAILY=10",
   "export async function battleRewardSrv(key:string,kind:keyof typeof BATTLE_PAY):Promise<BattleReward>{\n"
   " let d:any=null;try{d=await (parent as any).WR_MC?.pay?.(key)}catch{d={e:'net'}}\n"
   " if(!d)return battleReward(key,kind)\n"
   " if(d.e)return {pearls:0,capped:false,goals:[]}\n"
   " if(d.p>0)change(w=>{w.pearls+=d.p})\n"
   " const goals=(d.goals||[]).map((g:any)=>{const x=BATTLE_GOALS.find(b=>b[0]===g.k);return {ko:x?x[1]:g.k,en:x?x[2]:g.k,pearls:+g.p||0}})\n"
   " return {pearls:+d.p||0,capped:!!d.capped,goals}\n"
   "}\n\nexport const RELEASE_DAILY=10"),
  ('src/arena.ts',
   "import {battleReward,type BattleReward} from './battleRewards'",
   "import {battleReward,battleRewardSrv,type BattleReward} from './battleRewards'"),
  ('src/arena.ts', "function finish(r:any){\n const matchKey=", "async function finish(r:any){\n const matchKey="),
  ('src/arena.ts',
   " const pay=r.forfeited?'':payLine(battleReward(matchKey,win?'win':'lose'))",
   " const pay=r.forfeited?'':payLine(await battleRewardSrv(matchKey,win?'win':'lose'))"),
  # 36. (2026-12-23 V157) 타임어택 조작 막기: 판은 그대로 휴대폰에서 돌리고(한 주 같은 판), 시작할 때 리조트 WR_TA.start()가 서버(mc-match ta_start)에 시각을 적고,
  #     끝나면 WR_TA.end(시작 번호, 누른 순서 [칸, 판 번호])를 보냄 → 서버가 같은 판을 다시 풀어 본 뒤 서버가 잰 시간으로 순위에 올림.
  #     외우기 막기: 시작할 때마다 판의 생물 10종을 100종 중에서 새로 뽑아 바꿔 그림(자리·길은 그대로, 사용자 결정). 판 규칙은 원래 번호로 돌림
  ('src/arena.ts',
   "async function api(data:object){\n if(LOCAL){",
   "let TAPS:number[][]=[],TAMAP:Record<string,string>={},TARUN:Promise<any>|null=null\n"
   "function taNew(){TAPS=[];TAMAP={};const pool=catalog.map((t:any)=>t.id);for(let n=1;n<=10;n++){const k=Math.floor(Math.random()*pool.length);TAMAP[String(n).padStart(3,'0')]=pool.splice(k,1)[0]}\n"
   " try{const TA=(window.parent as any).WR_TA;TARUN=TA?.start?Promise.resolve(TA.start()).catch(()=>null):null}catch{TARUN=null}}\n"
   "function taView(r:any,data:any){if(data.op==='tap')TAPS.push([data.i,data.rev]);if(r?.tiles)r.tiles=r.tiles.map((t:string)=>t?TAMAP[t]||t:t);if(r?.hits)r.hits=r.hits.map((h:any)=>({...h,id:TAMAP[h.id]||h.id}));return r}\n"
   "async function api(data:object){\n if(LOCAL){"),
  ('src/arena.ts', "return LOCAL({token,...data})}", "return taView(LOCAL({token,...data}),data)}"),
  ('src/arena.ts',
   " if(trial){note.textContent='';cdRun(performance.now()+5000)",
   " if(trial){note.textContent='';taNew();cdRun(performance.now()+5000)"),
  ('src/arena.ts',
   "  try{(window.parent as any).WR_TA?.submit(r.elapsed)}catch{}\n",
   "  try{(window.parent as any).WR_TA?.end?.(TARUN,TAPS.slice())}catch{}\n"),
]

PATCH += [
  # 37. (2026-12-23 V160 사용자) 아쿠아리움 아래 이름표: 어느 수조든 크기·버튼 자리가 같고 글씨는 가운데 한 줄
  ('src/mc.css', "opacity:0;pointer-events:none}/* 2026-12-21 WHALES: 탭하면 올라옴 */",
   "opacity:0;pointer-events:none}/* 2026-12-21 WHALES: 탭하면 올라옴 */\n"
   "#viewer .vcount{box-sizing:border-box;width:min(350px,calc(100% - 16px));height:50px;padding:0 10px;gap:6px;justify-content:center;font-size:12px;line-height:1.2;white-space:nowrap}#viewer .vcount span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;text-align:center}#viewer .vcount .sw{flex:none;display:grid;place-items:center}#viewer .vcount .star{flex:none;display:grid;place-items:center;width:72px;padding:0}"),
]

PATCH += [
  # 40. (2026-12-26 사용자: 2:2 대전 렉) ① 누르기는 상태 확인(poll)을 기다리지 않고 바로 보냄(누르기끼리는 차례대로) ② 누르는 즉시 고른 표시(PEND·WANT), 서버 답이 오면 서버 값으로
  #     ③ 바뀐 칸만 다시 그림(전에는 42칸을 모두 새로 만들어 누르던 칸이 사라짐) ④ 늦게 온 옛 답은 버림(서버의 v). 서버 tools/mc-match/index.ts SEEN과 짝. 게임보다 서버를 먼저 올림
  ('src/arena.ts', "function render(r:any){\n if(!r.started)", """let PEND=0,WANT:number[]=[],TAPN=0,VER=-1,TEAM=0
function pickNow(i:number,tile:string){/* 누르는 즉시 보이는 고른 표시 */
 const old=[...grid.children].findIndex(b=>b.classList.contains('mine')),same=old>=0&&(grid.children[old] as HTMLElement).dataset.id===tile
 WANT=old===i?[]:same?[old,i]:[i];mark(WANT)
}
function mark(w:number[]){
 for(const b of grid.children)if(b.classList.contains('mine')){b.classList.remove('mine');b.removeAttribute('data-team')}
 for(const i of w){const b=grid.children[i];if(b&&!b.hasAttribute('data-team')){b.classList.add('mine');b.setAttribute('data-team',String(TEAM))}}
}
function render(r:any){
 if(!r.started)"""),
  ('src/arena.ts', "  rev=r.rev;grid.replaceChildren()\n  r.tiles.forEach((tile:string,i:number)=>{\n   const b=document.createElement('button')\n",
   "  rev=r.rev;const all=grid.children.length!==42;if(all)grid.replaceChildren()\n  r.tiles.forEach((tile:string,i:number)=>{\n   if(!all&&(grid.children[i] as HTMLElement).dataset.id===tile)return\n   if(!all)WANT=WANT.filter(k=>k!==i)\n   const b=document.createElement('button');b.dataset.id=tile\n"),
  ('src/arena.ts', "&&!b.classList.contains('mine');queue=queue.then(()=>send({op:'tap',i,rev:version,id:tile}))",
   "&&!b.classList.contains('mine');if(!trial){PEND++;TAPN++;if(!taken)pickNow(i,tile)}queue=queue.then(()=>send({op:'tap',i,rev:version,id:tile}))"),
  ('src/arena.ts', "   grid.append(b)\n", "   if(all)grid.append(b);else grid.children[i].replaceWith(b)\n"),
  ('src/arena.ts', " tapSync(r.tiles,r.locks[r.seat]?.[0]??-1)\n", " TEAM=r.team\n tapSync(r.tiles,PEND?WANT.length===1?WANT[0]:-1:r.locks[r.seat]?.[0]??-1)\n"),
  ('src/arena.ts', " for(const [i,team] of r.locks)if(i>=0)grid.children[i]?.setAttribute('data-team',String(team))\n",
   " for(const [i,team] of r.locks)if(i>=0)grid.children[i]?.setAttribute('data-team',String(team))\n if(PEND)mark(WANT)\n"),
  ('src/arena.ts', "async function send(data:object){\n if(!playing)return\n busy=true\n",
   "async function send(data:object){\n const tap=!trial&&(data as any).op==='tap'\n if(!playing){if(tap)PEND--;return}\n busy++;const n0=TAPN\n"),
  ('src/arena.ts', "const r=await api(data);lastContact=Date.now();render(r);out=r}catch{if(",
   "let r:any;try{r=await api(data)}finally{if(tap)PEND--}lastContact=Date.now();out=r;if(!playing)return out/* 다른 답으로 이미 끝난 판 */\n  if(!trial&&(r.v===undefined?!tap&&TAPN!==n0:r.v<VER))return out/* 늦게 온 옛 답 */\n  VER=r.v??-1;render(r)}catch{if(!playing)return out;if("),
  ('src/arena.ts', "finally{busy=false}", "finally{busy--}"),
  ('src/arena.ts', "playing=false,busy=false\n", "playing=false,busy=0\n"),
  ('src/arena.ts', "setInterval(()=>{if(playing&&!busy)queue=queue.then(()=>send({op:'poll'}))},trial?180:500)",
   "setInterval(()=>{if(playing&&!busy){if(trial)queue=queue.then(()=>send({op:'poll'}));else void send({op:'poll'})}},trial?180:500)"),
  ('src/arena.ts', "if(!trial&&playing&&!busy)queue=queue.then(()=>send({op:'poll'}));", "if(!trial&&playing&&!busy)void send({op:'poll'});"),
]

PATCH += [
  # 41. (2026-12-26 비서 전달) 하던 대전이 있을 때 다른 방 초대를 열면 옛 방으로만 가던 문제: 경기 중이면 마치거나 나간 뒤 초대받은 방으로, 상대를 기다리던 중이면 바로 초대받은 방으로.
  #     들어간 방 코드를 주소에도 적어 새로 고침을 초대로 잘못 보지 않게 함
  ('src/arena.ts', "let PEND=0,", "let INV=''/* 하던 경기를 마치면 갈 초대받은 방 */\nconst invUrl=()=>'./arena.html?mode=2&code='+INV\nfunction invNote(){const t=document.createElement('div');t.className='invNote';t.textContent=tr('하던 경기를 마치면 초대받은 방으로 가요','Finish this match, then join the invited room');t.style.cssText='position:fixed;left:50%;bottom:3.5%;transform:translateX(-50%);z-index:60;box-sizing:border-box;width:max-content;max-width:86vw;background:#FFFDF8;border:2px solid #008183;border-radius:14px;padding:7px 11px;font:700 13px/1.4 sans-serif;color:#123F50;text-align:center;box-shadow:0 4px 14px #0003;pointer-events:none';document.body.append(t);setTimeout(()=>t.remove(),4500)}\nlet PEND=0,"),
  ('src/arena.ts', "main.classList.add('playing');lobby.replaceChildren();note.textContent=''}",
   "main.classList.add('playing');lobby.replaceChildren();note.textContent='';if(INV)invNote()}"),
  ('src/arena.ts', "again:()=>{sessionStorage.setItem('mc:again',String(mode));",
   "againLabel:INV?tr('초대받은 방으로','Go to invited room'):undefined,again:()=>{if(INV){location.href=invUrl();return}sessionStorage.setItem('mc:again',String(mode));"),
  ('src/arena.ts', "sessionStorage.removeItem(sessionKey);location.href='./index.html'\n}", "sessionStorage.removeItem(sessionKey);location.href=INV?invUrl():'./index.html'\n}"),
  ('src/arena.ts', "code:code.value.toUpperCase()}));await send(", "code:code.value.toUpperCase()}));if(!trial)history.replaceState(null,'','?mode=2&code='+code.value.toUpperCase());await send("),
  ('src/arena.ts', "if(saved?.token){token=saved.token;mode=saved.mode;code.value=saved.code;lobby.replaceChildren();playing=true;lastContact=Date.now();void send({op:'poll'})}",
   "if(saved?.token){const asked=(params.get('code')||'').toUpperCase();if(/^[0-9A-Z]{4,8}$/.test(asked)&&asked!==saved.code)INV=asked\n"
   "  token=saved.token;mode=saved.mode;code.value=saved.code;lobby.replaceChildren();playing=true;lastContact=Date.now()\n"
   "  void send({op:'poll'}).then(async(r:any)=>{if(!INV||!r||r.started||!playing)return\n"
   "   playing=false;try{await api({op:'leave'})}catch{}\n"
   "   sessionStorage.removeItem(sessionKey);location.replace(invUrl())})}"),
]

PATCH += [
  # 42. (2026-12-27 감사) 서버에 내 번호표가 없을 때(session: 오래 자리를 비운 사이 다시 대전이 여러 번 지나감) 10초 기다려 '접속 실패'만 보이던 것:
  #     그 번호표로 진주를 한 번 요청해 승패를 보여 줌. 점수는 모르므로 –. 두 번 지급은 서버(mc_bpaid)가 막음. 보통의 빠른 다시 대전은 서버가 직전 경기 결과(prev)를 주므로 여기까지 오지 않음
  ('src/arena.ts', "async function finish(r:any){\n",
   "async function lost(){\n playing=false;const key=token;token='';sessionStorage.removeItem(sessionKey)\n"
   " const d=await battleRewardLost(key);if(!d){error();return}\n"
   " main.classList.remove('playing');document.body.classList.remove('ar-urgent');grid.replaceChildren();timer.replaceChildren();timer.className='';rem.textContent=''\n"
   " over(d.win,['–','–'],tr('자리를 비운 사이 경기가 끝났어요','The match ended while you were away')+payLine(d))\n}\n"
   "async function finish(r:any){\n"),
  ('src/arena.ts', " result(pop,{win,score:r.score,sub,againLabel:", " over(win,r.score,sub)\n}\nfunction over(win:boolean,score:any[],sub:string){\n result(pop,{win,score,sub,againLabel:"),
  ('src/arena.ts', "VER=r.v??-1;render(r)}catch{if(!playing)return out;", "VER=r.v??-1;render(r)}catch(e:any){if(!playing)return out;if(!trial&&e?.message==='session'){void lost();return out}"),
  ('src/arena.ts', "import {battleReward,battleRewardSrv,type BattleReward}", "import {battleReward,battleRewardSrv,battleRewardLost,type BattleReward}"),
  ('src/battleRewards.ts', "export const RELEASE_DAILY=10\n",
   "/** 결과를 못 받은 경기: 서버에 남은 결과로 받음. 서버가 준 것이 없으면 null (기기에서 셈하지 않음) */\n"
   "export async function battleRewardLost(key:string):Promise<(BattleReward&{win:boolean})|null>{\n"
   " let d:any=null;try{d=await (parent as any).WR_MC?.pay?.(key)}catch{}\n if(!d?.ok)return null\n return {...paid(d),win:!!d.win}\n}\n"
   "function paid(d:any):BattleReward{\n if(d.p>0)change(w=>{w.pearls+=d.p})\n"
   " const goals=(d.goals||[]).map((g:any)=>{const x=BATTLE_GOALS.find(b=>b[0]===g.k);return {ko:x?x[1]:g.k,en:x?x[2]:g.k,pearls:+g.p||0}})\n return {pearls:+d.p||0,capped:!!d.capped,goals}\n}\n\n"
   "export const RELEASE_DAILY=10\n"),
  ('src/battleRewards.ts', " if(d.p>0)change(w=>{w.pearls+=d.p})\n const goals=(d.goals||[]).map((g:any)=>{const x=BATTLE_GOALS.find(b=>b[0]===g.k);return {ko:x?x[1]:g.k,en:x?x[2]:g.k,pearls:+g.p||0}})\n return {pearls:+d.p||0,capped:!!d.capped,goals}\n}\n\n/** 결과를", " return paid(d)\n}\n\n/** 결과를"),
]

PATCH += [
  # 43. (2026-12-27 사용자: 코드로 들어가는 법을 모르겠다, 2:2는 내 팀을 모르겠고 팀을 못 바꾼다) 첫 화면을 '방 만들기'·'코드로 들어가기' 둘로,
  #     초대 링크로 오면 '들어가기' 하나. 대기 화면은 빨강·파랑 팀 칸에 닉네임, '나는 ○○ 팀', 2:2는 방장이 두 자리를 눌러 바꾸고 '시작'. 카운트다운과 점수판에도 내 팀.
  #     시작 전에는 인터넷이 끊기거나 카톡에 다녀와도 방으로 돌아옴. 새 대전 서버(make·enter·swap·start, 답의 room)가 먼저 있어야 함
  ('src/arena2.css', r'''uced-motion:reduce){#lobby>.hero,.ar .hero{animation:none}}
''',
   r'''uced-motion:reduce){#lobby>.hero,.ar .hero{animation:none}}
/* 대전 방 (2026-12-27): 첫 화면 큰 버튼, 대기 화면 팀 칸 */
.ar .door{display:flex;flex-direction:column;gap:16px}
.ar .door h3{margin:4px 0 0}
.ar .door .backBtn{align-self:center;width:auto;min-width:112px}
.ar input.code::placeholder{color:#b9cbd6;opacity:1}
.ar .wait{padding:12px 12px 16px;display:flex;flex-direction:column;gap:9px}
.ar .codeLine{display:flex;align-items:center;justify-content:center;gap:10px;font-family:ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif}
.ar .codeLine small{font-weight:900;font-size:14px;color:#2b6a96}
.ar .codeLine b{font-weight:900;font-size:28px;line-height:1;letter-spacing:5px}
.ar .mine{align-self:center;margin:0;padding:7px 18px;border-radius:18px;border:2.2px solid var(--ol);color:#fff;background:#e8434f;font:900 17px/1.2 ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif}
.ar .mine.t1{background:#2a86d6}
.ar .wait .sides{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px}
.ar .wait .side{display:flex;flex-direction:column;gap:8px;padding:8px;border-radius:18px;border:2.2px solid #e8434f;background:#ffeceb;min-width:0}
.ar .wait .side.t1{border-color:#2a86d6;background:#e6f2fd}
.ar .wait h4{margin:0;text-align:center;font:900 15px/1.2 ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif;color:#d9343f}
.ar .wait .t1 h4{color:#1f6fb8}
.ar .seat{display:flex;flex-direction:column;align-items:center;gap:6px;width:100%;box-sizing:border-box;min-height:98px;margin:0;padding:8px 4px;border:2px solid transparent;border-radius:14px;background:#fff;color:var(--ink);font-family:ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif;text-align:center;box-shadow:none}
.ar button.seat{cursor:pointer;-webkit-tap-highlight-color:transparent}
.ar button.seat:not(.none){border-color:#d8cfae}
.ar .seat.me{background:#fff6cf}
.ar .seat.pick{border-color:#f59a12;box-shadow:0 0 0 3px #ffd12e}
.ar .seat .who{display:block;width:100%;min-width:0}
.ar .seat .who b{display:block;font-weight:900;font-size:14px;line-height:1.25;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ar .seat.none .who b{color:#6f8699}
.ar .seat .who small{display:block;margin-top:2px;font-weight:900;font-size:12px;line-height:1.2;color:#8a5a00}
.ar .seat .who small.away{color:#c9343a}
.ar .wait .tip{margin:0;font:800 13px/1.4 ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif;color:#2b6a96}
.cdTeam{position:fixed;left:50%;top:64%;transform:translateX(-50%);z-index:81;padding:9px 22px;border-radius:22px;border:2.4px solid var(--ol,#14324d);background:#e8434f;color:#fff;font:900 20px/1.2 ui-rounded,'Apple SD Gothic Neo',system-ui,sans-serif;white-space:nowrap}
.cdTeam.t1{background:#2a86d6}
.battleHud .mySide .who b{display:inline-block;padding:2px 8px;border-radius:9px;color:#fff!important;background:#e8434f}
.battleHud .side1.mySide .who b{background:#2a86d6}
.ar .wait .row{margin:0;gap:10px}
.ar .wait .row .mcb{padding-left:8px;padding-right:8px;white-space:nowrap;min-width:0}
'''),
  ('src/arena.ts', r'''\n\n친구와 대전하는 법\n1. 한 사람이 초대하기로 방 코드를 보내요.\n2. 친구는 방 코드 칸을 눌러 같은 코드를 넣어요.\n3. 두 사람 모두 1 : 1 대전을 누르면 시작해요.','\n\nPlay with a friend\n1. One player sends the room code with Invite.\n2. The friend taps the room code box and enters the same code.\n3. Both tap 1 vs 1 to start.'))
const code=document.createElement('input')
code.className='code';code.maxLength=5;code.autocapitalize='characters';code.spellcheck=false
code.value=(params.get('code')||newCode()).toUpperCase().slice(0,8)
''',
   r'''\n\n친구와 대전하는 법\n1. 한 사람이 방 만들기를 누르고 친구를 초대해요.\n2. 친구는 초대 링크를 열거나 코드로 들어가요.\n3. 1 : 1은 둘이 모이면 바로 시작해요.\n4. 2 : 2는 방장이 팀을 정하고 시작해요.','\n\nPlay with friends\n1. One player creates a room and invites the others.\n2. They open the invite link or enter the code.\n3. 1 vs 1 starts as soon as both are in.\n4. In 2 vs 2 the host picks the teams and starts.'))
const code=document.createElement('input')
code.className='code';code.maxLength=5;code.autocapitalize='characters';code.spellcheck=false
code.value=(params.get('code')||'').toUpperCase().slice(0,8);code.placeholder='1234A'
'''),
  ('src/arena.ts', "'Connection failed'),tr('방 코드나 서버를 확인해 주세요.','Check the room code and server.'))\n pop.onclose=()=>location.reload()\n}\n/* ---------- 로비 ---------- */\nfunction battleLobby(){\n lobby.replaceChildren()\n const art=new Image();art.className='hero';art.alt='';art.src=ui('battle')\n const c=card()\n const row=el('div','row')\n row.append(mcb(tr('바꾸기','New'),'w sm','retry',()=>{code.value=newCode()}),mcb(tr('초대하기','Invite'),'b sm','share',()=>invite(code.value,note)))\n c.append(el('p','label',tr('방 코드 · 눌러서 친구 코드 입력','Room code · tap to enter a friend\\'s code')),code,row);code.onfocus=code.onclick=()=>setTimeout(()=>code.select(),0)\n lobby.append(art,c,\n  mcb(tr('1 : 1 대전','1 vs 1'),'y big','battle',()=>go(2)),\n  mcb(tr('2 : 2 팀 대전','2 vs 2'),'b',null,()=>go(4)),\n  mcb(tr('컴퓨터와 연습','Practice vs CPU'),'g','play',()=>location.href='./arena.html?mode=demo'))\n note.textContent=tr('같은 방 코드로 들어온 친구와 대결해요','Battle friends who enter the same room code')\n}\nfunction waiting(r:any){\n title.textContent=tr('대전 준비','Get ready')\n note.textContent=tr('TIP · 콤보를 이으면 점수가 더 빨리 올라가요','TIP · Keep combos going to pull ahead')\n lobby.replaceChildren()\n const c=card()\n const slots=el('div','slots')\n const side=(team:number)=>{\n  const box=el('div','team')\n  for(let i=team;i<mode;i+=2){\n   const s=el('div','slot t'+team)\n   const filled=i<r.count\n   s.innerHTML=avatar(team,mode===2?84:58,!filled)\n   s.append(el('small','',i===r.seat?tr('나','Me'):filled?(team===r.team?tr('우리 팀','Ally'):tr('상대','Rival')):tr('기다리는 중','Waiting')))\n   box.append(s)\n  }\n  return box\n }\n slots.append(side(0),el('b','vsTxt','VS'),side(1))\n const dots=el('div','dots');dots.innerHTML='<i></i><i></i><i></i>'\n c.append(el('h3','',tr('상대를 기다리는 중…','Waiting for players…')),slots,dots,el('p','label',tr('방 코드 ','Room ')+code.value.toUpperCase()+' · '+r.count+' / '+mode),\n  mcb(tr('친구 초대하기','Invite a friend'),'b','share',()=>invite(code.value.toUpperCase(),note)))\n lobby.append(c)\n}\n",
   "'Connection failed'),tr('인터넷 연결을 확인하고 다시 해 주세요.','Check your internet connection and try again.'))\n pop.onclose=()=>trial?location.reload():location.replace('./arena.html?mode=2')\n}\n/* ---------- 로비 ---------- */\nconst LEFT=()=>tr('상대가 시작 전에 나갔어요','Your rival left before the start')\nconst CODE_OK=/^[0-9A-Z]{4,8}$/\n/** 첫 화면: 방 만들기 · 코드로 들어가기 (초대 링크로 왔으면 들어가기 하나) */\nfunction battleLobby(view:'home'|'make'|'enter'=CODE_OK.test((params.get('code')||'').toUpperCase())?'enter':'home',msg=''){\n title.textContent=tr('실시간 대전','Live battle');lobby.replaceChildren()\n const art=new Image();art.className='hero';art.alt='';art.src=ui('battle')\n const c=card(),back=()=>mcb(tr('뒤로','Back'),'w sm backBtn',null,()=>battleLobby('home'));c.classList.add('door')\n if(view==='home')c.append(el('h3','',tr('친구와 대전','Play with friends')),\n  mcb(tr('방 만들기','Create a room'),'y big','battle',()=>battleLobby('make')),\n  mcb(tr('코드로 들어가기','Enter a code'),'b big','next',()=>{code.value='';battleLobby('enter')}))\n else if(view==='make')c.append(el('h3','',tr('몇 명이 할까요?','How many players?')),\n  mcb(tr('1 : 1 대전','1 vs 1'),'y big','battle',()=>go(2,'make')),\n  mcb(tr('2 : 2 팀 대전','2 vs 2'),'b big','battle',()=>go(4,'make')),back())\n else{\n  c.append(el('h3','',code.value?tr('이 방으로 들어갈까요?','Join this room?'):tr('친구에게 받은 방 코드','Room code from your friend')),code,\n   mcb(tr('들어가기','Join'),'y big','next',()=>go(0,'enter')),back())\n  code.onkeydown=e=>{if(e.key==='Enter'){code.blur();void go(0,'enter')}}\n  if(!code.value)setTimeout(()=>code.focus(),0)\n }\n lobby.append(art,c);if(view==='home')lobby.append(mcb(tr('컴퓨터와 연습','Practice vs CPU'),'g','play',()=>location.href='./arena.html?mode=demo'))\n note.textContent=msg\n}\nconst teamName=(n:number)=>n?tr('파랑 팀','Blue team'):tr('빨강 팀','Red team')\nlet SIG='',PICK=-1,begun=false\nconst RECON=tr('재접속 중…','Reconnecting…')\n/** 대기 화면: 바뀐 것이 있을 때만 다시 그림(누르던 버튼이 사라지지 않게) */\nfunction waiting(r:any){\n const R=r.room;if(!R){if(!SIG)note.textContent=tr('곧 시작해요','Starting soon');return}\n const go=!!r.started,sig=JSON.stringify(R)+PICK+go;if(sig===SIG)return\n if(!SIG||note.textContent===LEFT()&&R.s.every((x:any)=>x)/* 다시 들어오면 나갔다는 말을 지움 */)note.textContent='';SIG=sig\n title.textContent=tr('대전 준비','Get ready');lobby.replaceChildren()\n const four=R.mode===4,host=!go&&R.host===R.me,full=R.s.every((x:any)=>x),here=R.s.every((x:any)=>x&&!x.away),c=card();c.classList.add('wait')\n const top=el('div','codeLine');top.append(el('small','',tr('방 코드','Room code')),el('b','',code.value.toUpperCase()))\n const mine=el('p','mine t'+R.me%2);mine.append(tr('나는 ','You are on the '),el('b','',teamName(R.me%2)))\n const sides=el('div','sides')\n for(const side of [0,1]){\n  const box=el('div','side t'+side);box.append(el('h4','',teamName(side)))\n  for(let s=side;s<R.mode;s+=2){\n   const x=R.s[s],b=document.createElement(four&&host?'button':'div');b.className='seat'+(s===R.me?' me':'')+(x?'':' none')+(PICK===s?' pick':'')\n   b.innerHTML=avatar(side,36,!x)\n   const w=el('span','who');w.append(el('b','',x?x.n||tr('다이버','Diver'):tr('빈자리','Empty')))\n   const tag=x?[s===R.me?tr('나','Me'):'',four&&s===R.host?tr('방장','Host'):'',x.away?tr('자리 비움','Away'):''].filter(Boolean).join(' · '):''\n   if(tag)w.append(el('small',x.away?'away':'',tag));b.append(w)\n   if(four&&host)b.onclick=()=>seat(s,!!x)\n   box.append(b)\n  }\n  sides.append(box)\n }\n c.append(top,mine,sides)\n const share=()=>mcb(four&&host?tr('초대하기','Invite'):tr('친구 초대하기','Invite friends'),'y','share',()=>invite(code.value.toUpperCase(),note))\n if(go)c.append(el('p','tip',tr('곧 시작해요','Starting soon')))\n else if(four){\n  c.append(el('p','tip',host?PICK>=0?tr('바꿀 자리를 누르세요','Now tap the seat to swap with'):tr('두 자리를 차례로 누르면 서로 바뀌어요','Tap two seats to swap them'):tr('방장이 시작하면 경기가 시작돼요','The host will start the match')))\n  const row=el('div','row');c.append(row);if(!full)row.append(share())\n  if(host){const n=R.s.filter((x:any)=>x).length,b=mcb(!full?tr('시작 ','Start ')+n+' / 4':here?tr('시작','Start'):tr('자리 비운 사람을 기다려요','Waiting for away player'),here?'y big':'off',here?'play':null,()=>{b.disabled=true;void send({op:'start'}).then(()=>{b.disabled=false})});b.disabled=!here;row.append(b)}\n  if(!row.childElementCount)row.remove()\n }else{c.append(el('p','tip',full?tr('상대가 돌아오면 시작해요','Starts when your rival is back'):tr('친구가 들어오면 바로 시작해요','Starts as soon as your friend joins')));if(!full)c.append(share())}\n lobby.append(c)\n}\n/** 방장: 두 자리를 차례로 누르면 서로 바뀜 (빈자리면 옮김) */\nfunction seat(s:number,taken:boolean){\n if(PICK<0){if(!taken)return;PICK=s}\n else if(PICK===s)PICK=-1\n else{const a=PICK;PICK=-1;void send({op:'swap',a,b:s});return}\n if(lastWait)waiting(lastWait)\n}\nlet lastWait:any=null\n/** 기다리던 방이 없어짐 (오래 비웠거나 서버에서 지워짐) */\nfunction closed(){playing=false;token='';SIG='';sessionStorage.removeItem(sessionKey);code.value='';battleLobby('home',tr('방이 닫혔어요. 다시 만들어 주세요','The room was closed. Please create a new one'))}\n"),
  ('src/arena.ts', r'''function cdRun(at:number){
 if(cdEl)return
 const box=el('div','cdown');cdEl=box;document.body.append(box);let last=''
''',
   r'''function cdRun(at:number,team=-1){
 if(cdEl)return
 const box=el('div','cdown');cdEl=box;document.body.append(box);let last=''
 const badge=team<0?null:el('div','cdTeam t'+team,tr('나는 ','You: ')+teamName(team));if(badge)document.body.append(badge)
'''),
  ('src/arena.ts', r'''imeout(()=>{box.remove();cdEl=null},800)}
''',
   r'''imeout(()=>{box.remove();badge?.remove();cdEl=null},800)}
'''),
  ('src/arena.ts', r''' if(!r.started){waiting(r);return}
 if(!trial&&r.elapsed<0){waiting(r);cdRun(performance.now()-r.elapsed);return}
''',
   r''' if(!r.started){lastWait=r;waiting(r);return}
 begun=true
 if(!trial&&r.elapsed<0){waiting(r);cdRun(performance.now()-r.elapsed,r.team);return}
'''),
  ('src/arena.ts', r'''hud??=battleHud(timer,rem)
''',
   r'''hud??=battleHud(timer,rem,r.team)
'''),
  ('src/arena.ts', r'''leRewardLost(key);if(!d){error();return}
''',
   r'''leRewardLost(key);if(!d){if(begun)error();else closed();return}
'''),
  ('src/arena.ts', r'''tact=Date.now();out=r;if(!playing)return out/* 다른 답으로 이미 끝난 판 */
  if(!trial&&(r.v===undefined?!tap&&TAPN!==n0:r.v<VER))return out/* 늦게 온 옛 답 */
  VER=r.v??-1;render(r)}catch(e:any){if(!playing)return out;if(!trial&&e?.message==='session'){void lost();return out}if(!trial&&Date.now()-lastContact<10000){note.textContent=tr('재접속 중…','Reconnecting…')}else error()}finally{busy--}
 return out
}
setInterval(()=>{if(playing&&!busy){if(trial)queue=queue.then(()=>send({op:'poll'}));else void send({op:'poll'})}},trial?180:500)
async function go(n:number){
 if(!trial&&!/^[0-9A-Z]{4,8}$/.test(code.value.toUpperCase())){note.textContent=tr('방 코드는 숫자 4자리와 영어 1자리예요','Room code: 4 digits + 1 letter');return}
 mode=n;lobby.replaceChildren();note.textContent=tr('연결 중…','Connecting…')
 if(trial){note.textContent='';taNew();cdRun(performance.now()+5000);await new Promise(res=>setTimeout(res,5000))}
 try{
  token=(await api({op:'join',mode,id,code:code.value.toUpperCase()})).token
  lastContact=Date.now();playing=true;if(!trial)sessionStorage.setItem(sessionKey,JSON.stringify({token,mode,code:code.value.toUpperCase()}));if(!trial)history.replaceState(null,'','?mode=2&code='+code.value.toUpperCase());await send({op:'poll'})
 }catch(e:any){if(e?.message==='login'){playing=false;main.classList.remove('playing');info(pop,tr('카카오 회원만','Members only'),tr('실시간 대전은 카카오 로그인 뒤에 할 수 있어요.','Log in with Kakao to play live battles.'));pop.onclose=()=>location.reload()}else if(e?.message==='full'){playing=false;main.classList.remove('playing');info(pop,tr('들어갈 수 없어요','Room full'),tr('이 방은 이미 가득 찼거나 경기가 시작됐어요.','This room is full or already playing.'));pop.onclose=()=>location.reload()}else error()}
''',
   r'''tact=Date.now();out=r;if(note.textContent===RECON)note.textContent='';if(!playing)return out/* 다른 답으로 이미 끝난 판 */
  if(!trial&&(r.v===undefined?!tap&&TAPN!==n0:r.v<VER))return out/* 늦게 온 옛 답 */
  VER=r.v??-1;render(r)}catch(e:any){if(!playing)return out;if(!trial&&!begun&&(SIG||e?.message==='expired')){if(e?.message==='session'||e?.message==='expired')closed();else note.textContent=RECON;return out}/* 기다리는 동안은 인터넷이 끊겨도 방으로 돌아옴. 새로 고친 뒤 끝난 경기(SIG 없음)는 아래에서 진주를 확인 */if(!trial&&e?.message==='session'){void lost();return out}if(!trial&&Date.now()-lastContact<10000){note.textContent=RECON}else error()}finally{busy--}
 return out
}
let beat=0
setInterval(()=>{if(!trial&&!begun&&++beat%2)return/* 기다리는 동안은 1초마다 */;if(playing&&!busy){if(trial)queue=queue.then(()=>send({op:'poll'}));else void send({op:'poll'})}},trial?180:500)
async function go(n:number,kind:'make'|'enter'|'again'='again'){
 if(!trial&&kind!=='make'&&!CODE_OK.test(code.value.toUpperCase())){note.textContent=tr('방 코드는 숫자 4자리와 영어 1자리예요','Room code: 4 digits + 1 letter');return}
 mode=n;SIG='';PICK=-1;begun=false;lobby.replaceChildren();note.textContent=tr('연결 중…','Connecting…')
 if(trial){note.textContent='';taNew();cdRun(performance.now()+5000);await new Promise(res=>setTimeout(res,5000))}
 try{
  let j:any
  if(trial)j=await api({op:'join',mode,id,code:code.value.toUpperCase()})
  else for(let k=0;;k++){
   if(kind==='make')code.value=newCode()
   try{j=await api({op:'join',v:2,id,code:code.value.toUpperCase(),...(kind==='enter'?{enter:1}:{mode}),...(kind==='make'?{make:1}:{})});break}catch(e:any){if(e?.message!=='taken'||k>=5)throw e}
  }
  token=j.token;if(!trial)mode=j.mode||mode||2
  lastContact=Date.now();playing=true;if(!trial)sessionStorage.setItem(sessionKey,JSON.stringify({token,mode,code:code.value.toUpperCase()}));if(!trial)history.replaceState(null,'','?mode=2&code='+code.value.toUpperCase());await send({op:'poll'})
 }catch(e:any){
  if(e?.message==='login'){playing=false;main.classList.remove('playing');info(pop,tr('카카오 회원만','Members only'),tr('실시간 대전은 카카오 로그인 뒤에 할 수 있어요.','Log in with Kakao to play live battles.'));pop.onclose=()=>location.reload()}
  else if(!trial&&(e?.message==='full'||e?.message==='none')){playing=false;battleLobby('enter',e.message==='full'?tr('자리가 없거나 이미 시작한 방이에요','This room is full or already playing'):tr('그 코드의 방이 없어요.\n친구가 방을 만들었는지, 코드가 맞는지 확인해 주세요','No room with that code.\nCheck the code and that your friend created the room'))}
  else error()}
'''),
  ('src/arena.ts', r'''em(sessionKey))void go(ag)}
''',
   r'''em(sessionKey))void go(ag,'again')}
'''),
  ('src/arena.ts', r'''emoveItem(sessionKey)}
}
''',
   r'''emoveItem(sessionKey)}
}
if(!trial)document.addEventListener('visibilitychange',()=>{if(!document.hidden&&playing&&!busy)void send({op:'poll'})})/* 카톡으로 초대하고 돌아오면 바로 확인 */
'''),
  ('src/battleUi.ts', r'''n120초 동안 점수가 높은 팀이 이겨요.\n빨강은 나(우리 팀), 파랑은 상대예요.','Link two matching creatures with up to two turns for 2 points.\nKeep scoring within 3 seconds for combos.\nHighest score after 120 seconds wins.\nRed is you (your team), blue is the rival.')
''',
   r'''n120초 동안 점수가 높은 팀이 이겨요.\n고른 칸은 고른 팀의 색으로 보여요.','Link two matching creatures with up to two turns for 2 points.\nKeep scoring within 3 seconds for combos.\nHighest score after 120 seconds wins.\nPicked tiles glow in the color of the team that picked them.')
'''),
  ('src/battleHud.ts', r'''LElement,rem?:HTMLElement){
''',
   r'''LElement,rem?:HTMLElement,mine=-1){
'''),
  ('src/battleHud.ts', r'''ll<HTMLElement>('.side'))
''',
   r'''ll<HTMLElement>('.side'));teams[mine]?.classList.add('mySide')
'''),
]

PATCH += [
  # 38. (2026-12-25 사용자 '지금 검사') 상점·아쿠아리움 열기는 먼저 서버(mc_buy, docs/supabase_mcsave.sql)에 적은 뒤에 진주를 뺌.
  #     리조트 WR_PEARL.buy(이름) → true 사도 됨 · 'had' 이미 산 수조(진주 안 뺌) · false 안 됨. 비회원·서버 문장 실행 전이면 true
  ('src/wallet.ts', "tut?():boolean}", "tut?():boolean,buy?(k:string):Promise<true|'had'|false>}"),
  ('src/wallet.ts', "/** 리조트 레벨 (단독 실행이면 저장값, 없으면 1) */",
   "/** 살 때 서버에 먼저 적기 */\nexport async function serverBuy(k:string){const R=resort();if(!R?.buy)return true;try{return await R.buy(k)}catch{return false}}\n"
   "/** 리조트 레벨 (단독 실행이면 저장값, 없으면 1) */"),
  ('src/home.ts', "import {tr,en,read,change,level,face} from './wallet'", "import {tr,en,read,change,level,face,serverBuy} from './wallet'\nimport {fullAd,preAd} from './tmAd'\nlet buying=false\nasync function buyOk(k:string){if(buying)return false;buying=true;const r=await serverBuy(k);buying=false;if(!r)await ask(tr('지금은 살 수 없어요. 잠시 뒤 다시 해 주세요','Cannot buy right now. Please try again soon'),tr('확인','OK'),'');return r}"),
  ('src/home.ts', "tr('구매','Buy'),tr('취소','Cancel')))return;if(change(", "tr('구매','Buy'),tr('취소','Cancel')))return;if(!await buyOk(img+':'+(hearts||Math.max(...items))))return;if(change("),
  ('src/home.ts', "   const ok=change(w=>{if(w.pearls<next.price)return false;w.pearls-=next.price;return true})\n",
   "   const paid=await buyOk('tier:'+(tier+1));if(!paid)return\n   const ok=change(w=>{if(paid==='had')return true;if(w.pearls<next.price)return false;w.pearls-=next.price;return true})\n"),
  ('src/play.ts', "    button(tr('홈','Home'),()=>location.href='./index.html',true);return\n   }\n   sheet.close()", "    heartWait(sheet,()=>{sheet.querySelector('h2')!.textContent=tr('하트가 찼어요','Heart ready');sheet.querySelector('.primary')?.before(button(tr('시작하기','Play'),begin))})\n    button(tr('홈','Home'),()=>location.href='./index.html',true);return\n   }\n   sheet.close()"),  # 하트가 떨어진 창: 다음 하트까지 남은 시간
  ('src/play.ts', "import {change,read,resort,en as english} from './wallet'", "import {change,read,resort,en as english} from './wallet'\nimport {heartWait} from './tmHeart'"),
]

PATCH += [
  # 48. (2026-12-27 튜토리얼 Lv5) 첫 생물: 리조트 WR_PEARL.first()가 참이면(임무 중 세 번째로 이긴 판이고 생물이 없음) 이번 판에서 꼭 한 마리.
  #     깬 단계에 '생물을 받은 기록'이 없을 때만 그 단계 기록(clear:v2:단계:생물:0)으로 줌 → 서버 저장 검사(supabase_mcsave.sql)를 그대로 통과하고, 같은 기록으로 두 번 못 받음
  ('src/wallet.ts', "tut?():boolean,buy?", "tut?():boolean,first?():boolean,buy?"),
  ('src/rewards.ts', "function rewardOnce(w:Wallet,key:string)",
   "/** 튜토리얼 첫 생물: 가진 생물이 없을 때만. 이번 단계에서 이미 받은 적이 있으면 생물을 안 준 깬 단계의 기록을 씀 */\n"
   "export function firstCreature(w:Wallet,level:number,ids:string[],roll=Math.random,unmet:string[]=[]):Loot[]{\n"
   " if(!ids.length||Object.values(w.owned||{}).some(n=>n>0))return []\n"
   " const used=new Set<number>();for(const k of Object.keys(w.claimed)){const m=/^clear:v2:(\\d+):([^:]+):\\d+$/.exec(k);if(m&&m[2]!=='pearl'&&!tools.includes(m[2]))used.add(+m[1])}\n"
   " let at=0;for(const n of [level,...Array.from({length:998},(_,i)=>i+1)])if(!used.has(n)&&w.claimed['clear:v2:'+n]){at=n;break}\n"
   " if(!at)return []\n"
   " const fresh=unmet.filter(id=>ids.includes(id)),from=fresh.length?fresh:ids,id=from[Math.floor(roll()*from.length)]\n"
   " return reward(w,`clear:v2:${at}:${id}:0`,id)?[{id,count:1}]:[]\n"
   "}\n"
   "function rewardOnce(w:Wallet,key:string)"),
  ('src/play.ts', "import {clearLoot,", "import {clearLoot,firstCreature,"),
  ('src/play.ts', "   lootEarned=change(w=>clearLoot(w,level,current.stars,poolFor(level),Math.random,ALL_IDS.filter(id=>!(had[id]>0)&&!met.includes(id))))\n",
   "   const unmet=ALL_IDS.filter(id=>!(had[id]>0)&&!met.includes(id));let first=false;try{first=!!resort()?.first?.()}catch{}\n"
   "   lootEarned=change(w=>{const l=clearLoot(w,level,current.stars,poolFor(level),Math.random,unmet);return first?[...l,...firstCreature(w,level,poolFor(level),Math.random,unmet)]:l})\n"),
  ('tests/followup.test.js', "import {placeRewards,clearLoot,", "import {firstCreature,placeRewards,clearLoot,"),
  ('tests/followup.test.js', "test('clear rewards by stars, milestones,",
   "test('WHALES tutorial first creature: once, valid record, never doubled',()=>{\n"
   " const cr=w=>Object.keys(w.claimed).filter(k=>/^clear:v2:\\d+:\\d{3}:0$/.test(k)),sum=w=>Object.values(w.owned||{}).reduce((a,b)=>a+b,0)\n"
   " const w=inventory(0);for(const n of [1,2,3])clearLoot(w,n,3,ids,()=>.9);assert.equal(sum(w),0)\n"
   " assert.equal(firstCreature(w,3,ids).length,1);assert.equal(sum(w),1);assert.match(cr(w)[0],/^clear:v2:3:/)\n"
   " assert.deepEqual(firstCreature(w,3,ids),[]);assert.equal(sum(w),1)\n"
   " w.owned={};assert.equal(firstCreature(w,3,ids).length,1);assert.match(cr(w).join(' '),/clear:v2:1:/)/* 3단계 기록은 이미 씀 → 1단계 */\n"
   " w.owned={};firstCreature(w,3,ids);w.owned={};assert.deepEqual(firstCreature(w,3,ids),[]);assert.equal(cr(w).length,3)\n"
   " const n=inventory(0);clearLoot(n,1,3,ids,()=>0);assert.equal(sum(n),1);assert.deepEqual(firstCreature(n,1,ids),[])/* 저절로 나왔으면 더 안 줌 */\n"
   " assert.deepEqual(firstCreature(inventory(0),1,ids),[])/* 깬 단계가 없으면 안 줌 */\n"
   "})\ntest('clear rewards by stars, milestones,"),
]

# 바깥 테두리가 유독 두꺼운 생물 23종 (2027-01-02 대표): 타일 그림에서만 이만큼(256px 기준 px) 깎아 다른 생물과 두께를 맞춤. 도감·아쿠아리움의 원래 그림은 그대로
THIN = {'088':2.75,'085':2.75,'083':2.75,'036':2.5,'082':2.5,'064':2.5,'080':2.25,'070':2.25,'031':2.25,'073':2,'077':2,'090':2,'078':1.75,'086':1.75,'100':1.75,
        '072':1.5,'087':1.25,'081':1.25,'055':1.25,'069':1,'075':1,'043':.75,'071':.75}
def thin(im, k):
    """바깥 테두리를 k px 깎고 처음 크기로 다시 맞춤. 4배로 키워 네모·십자를 번갈아 깎아 둥글게"""
    from PIL import Image, ImageChops, ImageFilter
    S = 4; w, h = im.size; box = lambda a: a.point(lambda v: 255 if v > 24 else 0).getbbox()
    b = im.resize((w*S, h*S), Image.LANCZOS); a = b.split()[3].point(lambda v: 255 if v > 127 else 0)
    for i in range(round(k*S)):
        if i % 2: a = a.filter(ImageFilter.MinFilter(3))
        else:
            n = a
            for d in ((0, 1), (0, -1), (1, 0), (-1, 0)): a = ImageChops.darker(a, ImageChops.offset(n, *d))
    a = a.filter(ImageFilter.GaussianBlur(1.5)); b.putalpha(a); c = b.crop(box(a)); o = box(im.split()[3])
    f = min((o[2]-o[0])/c.size[0], (o[3]-o[1])/c.size[1]); c = c.resize((round(c.size[0]*f), round(c.size[1]*f)), Image.LANCZOS)
    r = Image.new('RGBA', im.size); r.alpha_composite(c, ((w-c.size[0])//2, (h-c.size[1])//2)); return r

def tile_art(src, out):
    """타일 전용 그림 (2026-12-21 사용자: 타일 속 생물이 작아 안 보임): 빈 가장자리를 잘라 타일 앞면(136×139 중 118×113)에 꽉 차게.
    납작한 생물은 머리 쪽을 조금 들어 올림. RIGHT = 오른쪽을 보는 납작한 생물"""
    from PIL import Image
    RIGHT = {'010','017','020','021','026','029','032','033','045','048','100'}
    CAN = 256; BW, BH = round(CAN*118/124), round(CAN*113/124)
    box = lambda im: im.split()[3].point(lambda v: 255 if v > 24 else 0).getbbox()
    os.makedirs(out)
    fs = sorted(f for f in os.listdir(src) if f[:3].isdigit() and f.endswith('.webp'))
    assert len(fs) >= 100, len(fs)
    for f in fs:
        im = Image.open(os.path.join(src, f)).convert('RGBA'); im = im.crop(box(im)); r = im.size[1]/im.size[0]
        if r < .6:
            a = 22 if r < .42 else 16 if r < .5 else 10
            im = im.rotate(a if f[:3] in RIGHT else -a, Image.BICUBIC, expand=True); im = im.crop(box(im))
        k = min(BW/im.size[0], BH/im.size[1]); im = im.resize((round(im.size[0]*k), round(im.size[1]*k)), Image.LANCZOS)
        c = Image.new('RGBA', (CAN, CAN)); c.alpha_composite(im, ((CAN-im.size[0])//2, (CAN-im.size[1])//2))
        if f[:3] in THIN: c = thin(c, THIN[f[:3]])
        c.save(os.path.join(out, f), quality=90, method=6)

PATCH += [
  # 49. (2026-12-27 대표) 짧은 광고: 화면은 두 게임이 함께 쓰는 tools/triple/src/tmAd.ts (그림 tools/triple/ui/ad_*.webp). 하트 +1(상점)·+30초(실패 창)와 판이 끝나고 넘어갈 때 3판마다, 모두 화면 가득 한 모양(2027-01-02). 39(광고 예시 그림)를 대신함
  ('src/wallet.ts', "first?():boolean,buy?", "first?():boolean,ad?():boolean,adGo?(k:string):void,adOn?():boolean,buy?"),
  ('src/home.ts', "  show(tr('테스트 광고','Demo ad'),'WHALES · MARINE CONNECT','green');let elapsed=0\n  const progress=button(d,tr('취소','Cancel')+' · 5',()=>{clearInterval(timer);store()});progress.className='mcb b'\n  const timer=setInterval(()=>{if(!d.open||!progress.isConnected){clearInterval(timer);return}if(document.hidden)return;elapsed++;if(elapsed>=5){clearInterval(timer);if(change(v=>adHeart(v,Date.now())))wallet();store()}else progress.textContent=tr('취소','Cancel')+' · '+(5-elapsed)},1000)",
   "  fullAd(()=>{const got=change(v=>adHeart(v,Date.now()));wallet();store();if(got)collect('heart',en,d.querySelector('.shopgrid'))})"),
  ('src/home.ts', "ad.disabled=remaining===0;close()", "ad.disabled=remaining===0;if(remaining)preAd();close()"),
  ('src/play.ts', "import {change,read,resort,en as english} from './wallet'", "import {change,read,resort,en as english} from './wallet'\nimport {between,fullAd,preAd} from './tmAd'"),
  ('src/play.ts', "    if(!ad)button(tr('광고 보고 +30초','Watch ad +30s'),()=>{\n     dialog(tr('테스트 광고','Demo ad'),'WHALES · MARINE CONNECT')\n     const pic=document.createElement('img');pic.src='./ui/ocean_runtime.webp';pic.style.cssText='width:100%;height:auto';sheet.append(pic)\n     const cancel=button(tr('취소','Cancel'),()=>{clearInterval(timer);result()})\n     let seconds=5\n     const timer=setInterval(()=>{\n      if(!cancel.isConnected){clearInterval(timer);return}\n      if(document.hidden)return\n      if(!--seconds){clearInterval(timer);ad=true;resumeGame()}\n      else cancel.querySelector('span')!.textContent=tr('취소 ','Cancel ')+seconds\n     },1000)\n    },false,{c:'g',icon:'ad_video'})",
   "    if(!ad){preAd();button(tr('광고 보고 +30초','Watch ad +30s'),()=>fullAd(()=>{ad=true;resumeGame()}),false,{c:'g',icon:'ad_video'})}"),
  ('src/play.ts', "()=>{level++;begin()},true,{icon:'next'})", "()=>between(()=>{level++;begin()}),true,{icon:'next'})"),
  ('src/play.ts', "()=>abandon(()=>{location.href='./index.html'},'home'),won?'':'♥1'],['retry',tr('다시 도전','Try again'),()=>abandon(begin),won?", "()=>between(()=>abandon(()=>{location.href='./index.html'},'home'),true),won?'':'♥1'],['retry',tr('다시 도전','Try again'),()=>between(()=>abandon(begin)),won?"),
]

# ── 트리플매치 (오락실 두 번째 게임, 2026-12-26): 새 파일은 tools/triple/ 에 있고 빌드 때 더해 넣음. 생물 그림·배경·소리·아쿠아리움·도감을 마린커넥트와 함께 씀
TRIPLE = os.path.join(REPO, 'tools', 'triple')
TRIPLE_PATCH = [
  # 트리플매치 화면 5개도 함께 빌드
  ('vite.config.ts', "'stages.html'", "'stages.html','triple.html','triple_play.html','triple_stages.html','triple_arena.html','triple_battle.html','aqua.html'"),
  # 우리바다 생물: 두 게임 중 어느 쪽이든 STAGE 151에 닿으면 열림
  ('src/species.ts', "export const uriOpen=(reached:number)=>reached>=KOREA_FROM",
   "const tmReached=()=>{try{const b=JSON.parse(localStorage.getItem('whales:triple:solo:v1')||'{}');let n=1;while(b[n]?.stars)n++;return n}catch{return 1}}\nexport const uriOpen=(reached:number)=>Math.max(reached,tmReached())>=KOREA_FROM"),
  # 도감: 트리플매치에서 열면 보라색 + 뒤로가기가 트리플매치 홈으로
  ('src/dexPage.ts', "{const a=document.querySelector('a.mc-round') as", "{const tmHome=sessionStorage.getItem('whales:home');if(tmHome)document.body.classList.add('tm');const a=document.querySelector('a.mc-round') as"),
  ('src/dexPage.ts', "'./index.html?aqua=1':'./index.html'", "(tmHome||'./index.html')+'?aqua=1':(tmHome||'./index.html')"),
  ('src/dexPage.ts', "import './dex.css'", "import './dex.css'\nimport './tmTheme.css'"),
  # 마린커넥트 홈에 들어오면 위 표시를 지움
  ('src/home.ts', "document.documentElement.lang=en?'en':'ko'", "document.documentElement.lang=en?'en':'ko'\nif(!document.body.classList.contains('tm'))sessionStorage.removeItem('whales:home')"),
  # 배경음악 (2026-12-26 대표님이 고름: 배경 5·대전 5): 트리플매치 화면만 자기 곡. 마린커넥트는 그대로. 원본 원본보관/소리/트리플매치_*음악_2026-12-26.wav, 만드는 법 tools/triple/scripts/music_loop.py
  ('src/music.ts', "const FILES=['home','game','battle','battle'] as const", "const FILES=['home','game','battle','battle'] as const\n// 트리플매치 화면(body.tm)은 자기 곡: 홈·단계·타임어택 / 대전. 파일 앞뒤에 곡의 끝·처음을 .25초씩 더 붙여 두고(HEAD) 가운데 한 바퀴만 돌려 어느 휴대폰에서도 이음새가 없음\nconst HEAD=.125,TM_LEN=3024000/44100"),
  ('src/music.ts', 'const name=FILES[mode];track=name', "const tm=document.body.classList.contains('tm'),name=tm?(mode>1?'tm_battle':'tm_game'):FILES[mode];track=name"),
  ('src/music.ts', "'./audio/'+name+'.mp3'", "'./audio/'+name+(tm?'.m4a':'.mp3')"),
  ('src/music.ts', '  dur=buf.duration\n', '  const head=tm?HEAD:0;dur=tm?TM_LEN:buf.duration\n'),
  ('src/music.ts', 'src.loopStart=0;src.loopEnd=buf.duration', 'src.loopStart=head;src.loopEnd=head+dur'),
  ('src/music.ts', 'src.start(0,offset)', 'src.start(0,head+offset)'),
]
PATCH += [
  # 49. (2026-12-27 1:1 대전 시작) 둘이 모이면 닉네임·'준비' 버튼, 둘 다 누르고 판 그림을 다 받으면 3·2·1을 처음부터 함께 봄. 시작 전에 나가면 지지 않음.
  #     옛 서버(room.rd 없음)와 만나면 전처럼 바로 시작. 서버 tools/mc-match/index.ts
  ('src/arena.ts', '3. 1 : 1은 둘이 모이면 바로 시작해요.',
   '3. 1 : 1은 둘 다 준비를 누르면 시작해요.'),
  ('src/arena.ts', '3. 1 vs 1 starts as soon as both are in.',
   '3. 1 vs 1 starts when both tap Ready.'),
  ('src/arena.ts', '/** 대기 화면: 바뀐 것이 있을 때만',
   "/** 판 그림(001~010)을 미리 받고 서버에 알림(ld): 두 휴대폰이 다 받아야 1:1이 시작됨. 그림마다 세 번까지, 그래도 안 되면 빼고 시작 (2026-12-27) */\nlet LD=0,PICS:HTMLImageElement[]|null=null,OKAT=0,PRE:string[]|null=null,CDR:any=null,OFF=0,RTT=Infinity\nasync function pics(){\n if(PICS)return;PICS=[]\n const one=async(src:string)=>{for(let n=0;n<3;n++){if(await new Promise<boolean>(k=>{const i=new Image(),t=setTimeout(()=>k(false),6000);PICS!.push(i);i.onload=()=>{clearTimeout(t);k(true)};i.onerror=()=>{clearTimeout(t);setTimeout(()=>k(false),400)};i.src=src}))return}}\n await Promise.all(Array.from({length:10},(_,i)=>one('./tiles/t/'+String(i+1).padStart(3,'0')+'.webp')))\n LD=1;if(playing&&!begun)void send({op:'poll'})\n}\n/** 대기 화면: 바뀐 것이 있을 때만"),
  ('src/arena.ts', 'const go=!!r.started,sig=JSON.stringify(R)+PICK+go;if(sig===SIG)return',
   'const go=!!r.started,meOk=!!R.rd&&R.s[R.me]?.ok&&R.s.every((x:any)=>x);OKAT=meOk?OKAT||Date.now():0\n const long=meOk&&Date.now()-OKAT>30000,sig=JSON.stringify(R)+PICK+go+long;if(sig===SIG)return'),
  ('src/arena.ts', "x.away?tr('자리 비움','Away'):''].filter(Boolean).join(' · '):''\n   if(tag)w.append(el('small',x.away?'away':'',tag))",
   "x.away?tr('자리 비움','Away'):''].filter(Boolean).join(' · '):''\n   if(tag)w.append(el('small',x.away?'away':'',tag));if(x&&R.rd&&full&&!x.away)w.append(el('em',x.ok?'ok':'',x.ok?tr('준비 완료','Ready'):tr('준비 전','Not ready')))"),
  ('src/arena.ts', " }else{c.append(el('p','tip',full?",
   " }else if(R.rd){\n  const foe=R.s[1-R.me],me=R.s[R.me]\n  c.append(el('p','tip',!full?tr('친구가 들어오면 둘 다 준비를 눌러요','Once your friend joins, both tap Ready'):R.late?tr('연결이 늦어 준비가 풀렸어요\\n다시 준비를 눌러 주세요','The connection was slow\\nPlease tap Ready again'):foe.away?tr('상대가 잠깐 자리를 비웠어요','Your rival is away for a moment'):me.ok&&foe.ok?tr('판을 준비하는 중…','Getting the board ready…'):me.ok?long?tr('상대가 아직 준비하지 않았어요\\n지금 나가도 지지 않아요','Your rival is not ready yet\\nLeaving now is not a loss'):tr('상대가 준비하기를 기다려요','Waiting for your rival to be ready'):foe.ok?tr('상대는 준비됐어요','Your rival is ready'):tr('둘 다 준비를 누르면 시작해요','Starts when both are ready')))\n  if(!full)c.append(share())\n  else{const b=me.ok?mcb(tr('준비 취소','Cancel ready'),'w',null,()=>rdy(b,0)):mcb(tr('준비','Ready'),'y big','confirm',()=>rdy(b,1));c.append(b)}\n }else{c.append(el('p','tip',full?"),
  ('src/arena.ts', '/** 방장: 두 자리를 차례로',
   "const rdy=(b:HTMLButtonElement,on:number)=>{b.disabled=true;void send({op:'ready',on}).then(()=>{b.disabled=false})}\n/** 방장: 두 자리를 차례로"),
  ('src/arena.ts', 'let cdEl:HTMLElement|null=null\nfunction cdRun(at:number,team=-1){',
   "let cdEl:HTMLElement|null=null,cdStop=()=>{}\nfunction cdRun(at0:number|(()=>number),team=-1){\n const at=typeof at0==='function'?at0:()=>at0"),
  ('src/arena.ts', '  const left=at-performance.now()\n',
   '  const left=at()-performance.now();if(left>5000)return/* 두 휴대폰에 소식이 닿을 여유 */\n'),
  ('src/arena.ts', "if(left<=0){clearInterval(iv);if(!trial&&playing&&!busy)void send({op:'poll'});",
   "if(left<=0){clearInterval(iv);if(PRE&&CDR&&playing&&!main.classList.contains('playing'))render({...CDR,elapsed:0,tiles:PRE,room:undefined});if(!trial&&playing&&!busy)void send({op:'poll'});"),
  ('src/arena.ts', " },50)\n}\nlet INV=''",
   " },50)\n cdStop=()=>{clearInterval(iv);box.remove();badge?.remove();cdEl=null;cdStop=()=>{}}\n}\nlet INV=''"),
  ('src/arena.ts', ' if(!r.started){lastWait=r;waiting(r);return}\n',
   " if(!r.started){const back=begun;if(back){begun=false;cdStop();PRE=CDR=null;SIG='';/* START 직전에 물리면 이미 연 판을 치워야 준비 버튼이 다시 보임 */main.classList.remove('playing');document.body.classList.remove('ar-urgent');grid.replaceChildren();timer.replaceChildren();timer.className='';rem.textContent='';rev=-1;hud=undefined;WANT=[]}lastWait=r;waiting(r);if(back&&!r.room?.late)note.textContent=LEFT();return}\n"),
  ('src/arena.ts', ' if(!trial&&r.elapsed<0){waiting(r);cdRun(performance.now()-r.elapsed,r.team);return}',
   " if(!trial&&r.elapsed<0){if(main.classList.contains('playing'))return/* 시작한 뒤 늦게 온 답 */;if(r.pre)PRE=r.pre;CDR=r;waiting(r);const t=performance.now()-r.elapsed;cdRun(r.at?()=>r.at-OFF:t,r.team);return}"),
  ('src/arena.ts', 'try{r=await api(data)}finally',
   'try{const t0=performance.now();r=await api(LD&&!begun?{...data,ld:1}:data);const w=performance.now()-t0;if(!trial&&r?.t&&w<RTT){RTT=w;OFF=r.t-(t0+w/2)}}finally'),
  ('src/arena.ts', "api({op:'join',v:2,id,",
   "api({op:'join',v:2,rd:1,id,"),
  ('src/arena.ts', 'token=j.token;if(!trial)mode=',
   'token=j.token;if(!trial)void pics();if(!trial)mode='),
  ('src/arena.ts', 'token=saved.token;mode=saved.mode;',
   'void pics();token=saved.token;mode=saved.mode;'),
  ('src/arena2.css', '.ar .seat .who small.away{color:#c9343a}',
   '.ar .seat .who small.away{color:#c9343a}.ar .seat .who em{display:inline-block;margin-top:5px;padding:4px 10px;border-radius:12px;font-style:normal;font-weight:900;font-size:12px;line-height:1.2;background:#e3e7ea;color:#51626e}.ar .seat .who em.ok{background:#1f9d57;color:#fff}.ar .wait .tip{white-space:pre-line}'),
]

PATCH += [
  # 50. (2026-12-28) 아쿠아리움으로 바로 열 때(?aqua=1: 방명록 톱니·도감에서 돌아올 때)는 게임 접속 화면과 첫 화면 없이 수조만.
  #     mc:booted를 건드리지 않아야 그 뒤 오락실에서 게임을 처음 열 때 접속 화면이 전처럼 나옴. AQV = 스크립트가 오기 전부터 첫 화면 단추를 숨김(triple.html에도 같은 줄)
  ('index.html', '</title>', '</title><script>/[?&]aqua=1/.test(location.search)&&document.documentElement.classList.add("aqv")</script>'),
  ('src/mc.css', 'body.viewing #topbar,', '.aqv #topbar,.aqv #actions,body.viewing #topbar,'),
  ('src/home.ts', "if(new URLSearchParams(location.search).get('aqua')==='1'){history.replaceState(null,'','./index.html');setTimeout(()=>id('aqua').click(),300)}",
   "const AQ=new URLSearchParams(location.search).get('aqua')==='1';if(AQ)history.replaceState(null,'','./index.html')"),
  ('src/home.ts', "document.body.classList.remove('viewing');renderTank(false)\n}",
   "document.body.classList.remove('viewing');AQ&&!document.body.classList.contains('enter-quick')?enter(false):renderTank(false)\n}"),
  ('src/home.ts', "if(!booted&&!reduced){", "if(AQ){id('aqua').click();document.documentElement.classList.remove('aqv')}else if(!booted&&!reduced){"),
]

PATCH += [
  # 51. (2026-12-28 2차 감사) 대전: 늦게 닿은 말을 서버가 가려내게 붙임. g = 마지막으로 본 준비 번호, w = 이 화면을 연 번호(연 시각, 앞 번호보다는 늘 크게). 2026-12-28: 저장(sessionStorage)이 지워지거나 막혀도 1로 돌아가 서버가 계속 거절하지 않게. 트리플매치는 tmNet.ts
  ('src/arena.ts', "async function api(data:object){\n",
   "let GN:number|undefined,GT=0\nconst WN=(()=>{let n=Date.now();try{n=Math.max(n,(+sessionStorage.getItem('mc:w')!||0)+1);sessionStorage.setItem('mc:w',String(n))}catch{}return n})()\nasync function api(data:object){\n"),
  ('src/arena.ts', "return MC.api({token,...data})}/* 실시간 대전 = 리조트 서버 */",
   "const r=await MC.api({token,g:GN,w:WN,...data});if(r?.g!==undefined&&r.t>=GT){GN=r.g;GT=r.t}return r}/* 실시간 대전 = 리조트 서버 */"),
]

PATCH += [
  # 52. (2026-12-28) 혼자 하기 위쪽 칸: 360 너비에서 하트 충전 시간이 보이고 진주가 다섯 자리면 얼굴이 일시정지 단추를 3.5px 덮던 것. 그림 크기는 그대로, 좁은 화면만 간격과 글씨를 줄임(트리플매치도 같은 칸)
  ('src/play2.css',
   "html body.ocean.mcp main header>div.wallet .wp b.lv{font-size:13px!important;color:#2a86d6!important;margin-right:4px!important}",
   "html body.ocean.mcp main header>div.wallet .wp b.lv{font-size:13px!important;color:#2a86d6!important;margin-right:4px!important}\n"
   "@media(max-width:374px){html body.ocean.mcp main header>div.wallet{padding:0 5px 0 3px!important}html body.ocean.mcp main header>div.wallet .wp{gap:2px!important;font-size:15px!important}html body.ocean.mcp main header>div.wallet .wp .wg{margin:0 1px!important;gap:3px!important}html body.ocean.mcp main header>div.wallet .wp b.lv{font-size:12px!important}}"),
]

PATCH += [
  # 53. (2026-12-29 대표) 패드 세로 배경: 3:4로 새로 그린 그림(theme/pad/, 52장)이 화면 전체를 채움. 전에는 가운데 칸만 그림이고 양옆은 흐린 띠였음.
  #     --pad-bg는 늘 적어 두지만 그림은 패드(가로·세로 모두 600 이상)일 때만 받음 → 휴대폰은 전과 같고, 패드는 휴대폰 그림을 받지 않음.
  #     첫 화면과 아쿠아리움은 54번
  ('src/scenes.ts', "export const DEFAULT_BG='./theme/sea_play.webp'",
   "export const DEFAULT_BG='./theme/sea_play.webp'\n"
   "/** 패드용 배경 (tablet.css). padMode와 tablet.css의 조건은 같아야 함 */\n"
   "export const padUrl=(u:string)=>u.replace('/theme/','/theme/pad/')\n"
   "export const padMode=()=>matchMedia('(min-width:600px) and (min-height:600px)').matches\n"
   "export const setPad=(u:string)=>document.documentElement.style.setProperty('--pad-bg','url('+new URL(padUrl(u),location.href).href+')')"),
  ('src/play.ts', "import {stageBg} from './scenes'", "import {stageBg,setPad} from './scenes'"),
  ('src/play.ts', "   document.documentElement.style.setProperty('--stage-bg','url('+new URL(stageBg(level),location.href).href+')')",
   "   document.documentElement.style.setProperty('--stage-bg','url('+new URL(stageBg(level),location.href).href+')');setPad(stageBg(level))"),
  ('src/stagesPage.ts', "import {sceneOf,stageName,stageBg,PER_SCENE} from './scenes'", "import {sceneOf,stageName,stageBg,PER_SCENE,setPad} from './scenes'"),
  ('src/stagesPage.ts', " main.style.setProperty('--sg-bg','url('+new URL(stageBg(from),location.href).href+')')",
   " main.style.setProperty('--sg-bg','url('+new URL(stageBg(from),location.href).href+')');setPad(stageBg(from))"),
  ('src/tablet.css', "/* 양옆 빈 곳: 단색 대신 흐린 바다 배경 */",
   "/* 패드: 배경 한 장이 화면 전체 (2026-12-29). 첫 화면·아쿠아리움은 아래의 흐린 바다 그대로 */\n"
   "@media(min-width:600px) and (min-height:600px){\n"
   "html body:is(.mcp,.stages,.arena,.dexp):not(#a#b),html body:is(.mcp,.stages,.arena,.dexp):not(#a#b)>main{background:none!important;box-shadow:none!important}\n"
   "html body:is(.mcp,.stages,.arena,.dexp):not(#a#b)::before{content:'';position:fixed;inset:0;z-index:0;pointer-events:none;background:#1b78b8 var(--pad-bg,none) center bottom/cover no-repeat;filter:none;transform:none}\n"
   "html body.arena:not(#a#b)::before{background-image:url(/theme/pad/sea_main.webp)}html body.arena:has(>main.playing):not(#a#b)::before{background-image:url(/theme/pad/sea_play.webp)}html body.dexp:not(#a#b)::before{background-image:url(/theme/pad/s01.webp)}\n"
   "html body.arena:not(#a#b)>main::before{position:fixed}/* 대전 화면을 살짝 어둡게 하는 겹도 화면 전체로 */\n"
   "}\n"
   "/* 양옆 빈 곳: 단색 대신 흐린 바다 배경 */"),
]

PATCH += [
  # 54. (2026-12-29 대표 '모든 배경') 패드에서 첫 화면과 아쿠아리움도 배경 한 장이 화면 전체. 물고기가 화면 끝까지 헤엄치게 수조 칸도 함께 넓힘.
  #     저장값은 '몇 번 수조에 어떤 생물 몇 마리'뿐이고 자리는 없으므로 바꿀 것이 없음. 단추는 가운데 칸 자리 그대로
  ('src/scenes.ts', "return night?t.night:t.bg}",
   "return night?t.night:t.bg}\n/** 이 화면에서 쓸 수조 그림: 패드면 패드용 한 장만 받음 */\nexport const aquaUrl=(tier:number,night=false)=>{const u=aquaBg(tier,night);return padMode()?padUrl(u):u}"),
  ('src/home.ts', "import {aquaBg,", "import {aquaBg,aquaUrl,setPad,"),
  ('src/home.ts', "new URL(aquaBg(mainTank(s),!!s.night&&nightOpen()),location.href).href+')')}",
   "new URL(aquaUrl(mainTank(s),!!s.night&&nightOpen()),location.href).href+')');setPad(aquaBg(mainTank(s),!!s.night&&nightOpen()))}"),
  ('src/home.ts', "new URL(aquaBg(cur+(peek?1:0)", "new URL(aquaUrl(cur+(peek?1:0)"),
  ('src/home.ts', "new URL(aquaBg(n,!!s.night", "new URL(aquaUrl(n,!!s.night"),
  # 버튼 묶음의 자리는 화면이 커진 배율(zoom)로 나눠야 함: 패드에서 물고기가 단추 뒤로 내려가던 것
  ('src/aquarium.ts', "this.cover.getBoundingClientRect().top-this.host.getBoundingClientRect().top-s*.7",
   "(this.cover.getBoundingClientRect().top-this.host.getBoundingClientRect().top)/(this.host.getBoundingClientRect().height/this.host.offsetHeight||1)-s*.7"),
  # 옛 사파리는 확대(zoom)된 칸의 자리를 확대 전 값으로 알려 줘 누른 타일이 어긋날 수 있음: 확대된 값을 알려 주는 브라우저에서만 확대하고 아니면 1배(배경은 그대로 화면 전체). 맥 새 사파리(WebKit)와 크롬은 확대됨 (2026-12-29)
  ('src/tablet.ts', "const fit=()=>{\n",
   "const zoomOk=()=>{const a=document.createElement('div');a.style.cssText='position:absolute;width:10px;height:1px;zoom:2';document.documentElement.append(a);const w=a.getBoundingClientRect().width;a.remove();return w>15}\nconst fit=()=>{\n"),
  ('src/tablet.ts', "const z=w>=600?", "const z=w>=600&&zoomOk()?"),
  # 성공 꽃가루·실패 물방울도 같은 배율(z)로 나눔: 패드에서 캐릭터보다 오른쪽 아래로 밀리던 것. 결과 창이 작게 시작해 커지는 순간에 재면 휴대폰도 z가 1보다 작아, 캐릭터보다 왼쪽에서 터지던 것이 가운데로 옴 (2026-12-29)
  ('src/burstFx.ts', "const ox=fr.left-hr.left+fr.width/2,oy=fr.top-hr.top+fr.height*.45",
   "const z=hr.width/host.offsetWidth||1,ox=(fr.left-hr.left+fr.width/2)/z,oy=(fr.top-hr.top+fr.height*.45)/z"),
  ('src/failFx.ts', "const cx=fr.left-hr.left+fr.width/2,top=fr.top-hr.top",
   "const z=hr.width/host.offsetWidth||1,cx=(fr.left-hr.left+fr.width/2)/z,top=(fr.top-hr.top)/z,fh=fr.height/z"),
  ('src/failFx.ts', "(fr.height*.75)", "(fh*.75)"),
  ('src/failFx.ts', "(fr.height*.85)", "(fh*.85)"),
  ('src/tablet.css', "첫 화면·아쿠아리움은 아래의 흐린 바다 그대로 */", "첫 화면·아쿠아리움은 바로 아래 */"),
  ('src/tablet.css', "/* 대전 화면을 살짝 어둡게 하는 겹도 화면 전체로 */\n",
   "/* 대전 화면을 살짝 어둡게 하는 겹도 화면 전체로 */\n"
   "/* 첫 화면·아쿠아리움: 수조(#tank)와 크게 보기(#viewer)를 화면 전체로, 단추는 가운데 칸 자리에 */\n"
   "html body.mc:has(>main>#tank):not(#a#b),html body.mc:has(>main>#tank):not(#a#b)>main{background:none!important;box-shadow:none!important}\n"
   "html body.mc:has(>main>#tank):not(#a#b)::before{content:'';position:fixed;inset:0;z-index:0;pointer-events:none;background:#3fb2ea var(--pad-bg,none) center bottom/cover no-repeat;filter:none;transform:none}\n"
   "html body.mc>main>#tank{position:fixed;left:0;right:0}\n"
   "html body.mc>main>#viewer{position:fixed;background-size:cover}\n"
   "html body.mc #viewer #vclose{left:calc(50% - var(--tw)/2 + 12px)}html body.mc #viewer #decor{right:calc(50% - var(--tw)/2 + 12px)}html body.mc #viewer #vdex{right:calc(50% - var(--tw)/2 + 64px)}\n"
   "html body.mc #loader{overflow:visible;background:none}html body.mc #loader::before{content:'';position:fixed;inset:0;z-index:-1;background:#3fb2ea var(--aqua-bg,none) center bottom/cover}html body.mc #loader .ld-fish{position:fixed;inset:0}\n"
   "/* 스테이지 고르기: 칸 높이를 확대 전 화면 높이(100dvh)로 재서 시작 단추 아래가 잘리던 것 */\n"
   "html body.stages main.sg #cells .cell{height:min(calc((var(--tw) - 64px) / 5 * 70 / 62),calc((var(--th) - 496px) / 5))}\n"),
]

PATCH += [
  # 55. (2026-12-29 대표 '파란띠와 아래의 버튼도 짤립니다') 컴퓨터: 바깥 칸은 540인데 게임이 480까지라 양옆에 바탕색이 보이던 것 → 600까지 폭을 채움(패드는 tablet.css가 따로 정함).
  #     스테이지: 정해진 칸 높이가 화면보다 커서 시작 단추가 잘리던 것 → 칸 줄이 남는 높이만큼만 차지함. 대전 첫 화면: 낮은 화면에서는 위 그림이 줄어 '컴퓨터와 연습'이 가려지지 않음
  ('src/play2.css', "width:min(100%,480px)!important;max-width:480px;", "width:min(100%,600px)!important;max-width:600px;"),
  ('src/mc.css', "max-width:480px;height:100dvh", "max-width:600px;height:100dvh"),
  ('src/stages.css', "#cells .cell{aspect-ratio:auto;height:min(calc((min(100vw,480px) - 64px) / 5 * 70 / 62),calc((100dvh - 322px) / 5))}",
   ".sg-card{display:flex;flex-direction:column;min-height:0}.sg-head,#go,#tip{flex:none}\n"
   "#cells{min-height:0;grid-auto-rows:minmax(0,min(calc((min(100vw,600px) - 64px) / 5 * 70 / 62),calc((100dvh - 322px) / 5)))}#cells .cell{aspect-ratio:auto;height:auto;min-height:0}"),
  ('src/tablet.css', "html body.stages main.sg #cells .cell{height:min(calc((var(--tw) - 64px) / 5 * 70 / 62),calc((var(--th) - 496px) / 5))}",
   "html body.stages main.sg #cells{grid-auto-rows:minmax(0,min(calc((var(--tw) - 64px) / 5 * 70 / 62),max(50px,calc((var(--th) - 496px) / 5))))}"),
  ('src/arena2.css', "#lobby>.hero{width:118px;", "#lobby>.hero{min-height:44px;object-fit:contain;width:118px;"),
]

PATCH += [
  # 56. (2026-12-30) 대전 중 10초 넘게 끊기면 화면이 먼저 '접속 실패'로 끝내 돌아올 수 없던 것 → 계속 다시 붙음(15초 뒤에는 2초마다).
  #     끊긴 사람이 지는 시간은 서버 규칙 그대로(tools/mc-match, 10초+SEEN): 그 안에 돌아오면 이어 하고, 넘었으면 서버가 준 결과를 보여 줌. 2:2에서 빠진 뒤에도 경기가 이어지는 중이면(expired) 빠졌다고 알림.
  #     경기 화면에서는 #note가 안 보여 끊긴 줄 모르던 것 → 아래쪽에 '재접속 중…' 알약(recon)
  ('src/arena.ts', "if(!trial&&Date.now()-lastContact<10000){note.textContent=RECON}else error()}finally{busy--}",
   "if(!trial&&e?.message!=='expired'){note.textContent=RECON;recon(begun)}else if(!trial)out2();else error()}finally{busy--}"),
  ('src/arena.ts', "let beat=0\nsetInterval(()=>{if(!trial&&!begun&&++beat%2)return/* 기다리는 동안은 1초마다 */;",
   "let beat=0\nsetInterval(()=>{if(!trial&&!begun&&++beat%2)return/* 기다리는 동안은 1초마다 */;if(!trial&&begun&&Date.now()-lastContact>15000&&++beat%4)return/* 오래 끊겼으면 2초마다 */;"),
  ('src/arena.ts', "out=r;if(note.textContent===RECON)note.textContent='';", "out=r;recon(false);if(note.textContent===RECON)note.textContent='';"),
  ('src/arena.ts', "async function lost(){\n playing=false;",
   "let RC:HTMLElement|null=null\nfunction recon(on:boolean){\n if(!on){RC?.remove();RC=null;return}if(RC)return\n"
   " RC=document.createElement('div');RC.setAttribute('role','status');RC.textContent=RECON\n"
   " RC.style.cssText='position:fixed;left:50%;bottom:3.5%;transform:translateX(-50%);z-index:60;box-sizing:border-box;width:max-content;max-width:86vw;background:#FFFDF8;border:2px solid #008183;border-radius:14px;padding:8px 16px;font:900 14px/1.45 Noto Sans KR,sans-serif;color:#123F50;text-align:center;pointer-events:none'\n document.body.append(RC)\n}\n"
   "function out2(){\n recon(false);note.textContent='';playing=false;token='';sessionStorage.removeItem(sessionKey);main.classList.remove('playing');document.body.classList.remove('ar-urgent')\n"
   " info(pop,tr('연결 끊김','Disconnected'),tr('연결이 오래 끊겨 경기에서 빠졌어요','You were disconnected too long and left the match'))\n"
   " pop.onclose=()=>location.replace('./arena.html?mode=2')\n}\nasync function lost(){\n recon(false);playing=false;"),
  # 결과를 볼 수 있는 것은 끊겼던 사람뿐(스스로 나가면 화면을 떠남): '경기를 나갔어요' → 트리플매치와 같은 글
  ('src/arena.ts', "r.forfeited?tr('경기를 나갔어요','You left the match')", "r.forfeited?tr('연결이 오래 끊겨서 졌어요','You were disconnected too long')"),
]

# ── 아쿠아리움 생물 움직임 (2026-12-30 대표): 새 파일은 tools/aqua/ 에 있고 빌드 때 src/ 에 더해 넣음. 그림은 지금 tiles/*.webp 그대로
#    aquaMoves.ts 종마다 어떻게 휘는지 · aquaAlive.ts 그리는 엔진(WebGL2) · aquaLive.ts 수조와 잇는 곳. WebGL이 없거나 '동작 줄이기'면 예전 그림
AQUA = os.path.join(REPO, 'tools', 'aqua')
PATCH += [
  ('src/aquarium.ts', "import {read} from './wallet'\n", "import {read} from './wallet'\nimport {wake,rest,type LiveFish} from './aquaLive'\n"),
  ('src/aquarium.ts', "type Fish={el:HTMLElement,img:HTMLImageElement,x:number,y:number,alive:boolean,s?:number,dir?:1|-1}", "type Fish=LiveFish&{x:number,y:number,dir?:1|-1}"),
  # 비스듬한 생물: 날치·클리오네·물뱀도 바로 세움
  ('src/aquarium.ts', "'042':19,'043':45}", "'042':19,'043':45,'047':-8,'053':-25,'078':-43}"),
  ('src/aquarium.ts', " cover?:HTMLElement\n", " cover?:HTMLElement\n /** 다른 화면에 가려졌는지 (가려진 동안 그리지 않음) */\n over?:()=>boolean\n"),
  ('src/aquarium.ts', "f.el.remove()}this.fish=[]}", "f.el.remove()}this.fish=[];rest(this)}"),
  ('src/aquarium.ts', "  this.fish.push(f)\n", "  this.fish.push(f);wake(this,f,img)\n"),
  ('src/aquarium.ts', "   el.animate([{transform:`translate(${sx}px,${ty}px)`},{transform:`translate(${tx}px,${ty}px)`}],{duration:1600,delay:opts.delay||0,easing:'cubic-bezier(.3,.8,.4,1)',fill:'forwards'}).onfinish=",
   "   ;(f.mv=el.animate([{transform:`translate(${sx}px,${ty}px)`},{transform:`translate(${tx}px,${ty}px)`}],{duration:1600,delay:opts.delay||0,easing:'cubic-bezier(.3,.8,.4,1)',fill:'forwards'})).onfinish="),
  ('src/aquarium.ts', "  f.x=nx;f.y=ny\n", "  f.x=nx;f.y=ny;f.mv=a\n"),
  ('src/home.ts', "import {Tank,aquaSettings,", "import {look} from './aquaLive'\nimport {Tank,aquaSettings,"),
  ('src/home.ts', "f.img.src.endsWith('/'+one+'.webp')", "f.el.dataset.id===one"),
  ('src/home.ts', "function fillViewer(){\n", "tank.over=big.over=()=>!panel.hidden // 꾸미기 창이 덮은 동안\nnew MutationObserver(look).observe(panel,{attributes:true,attributeFilter:['hidden']})\nfunction fillViewer(){\n"),
]

PATCH += [
  # 53. (2026-12-31 대전 확인 → 2027-01-01 사용자 '네, 맡겨 주세요') 상대가 나가 0점으로 이기면 진주가 없는 까닭을 한 줄로(트리플매치 tmBattle.ts prize와 같은 말투).
  #     서버 mc_battle_pay가 why:'zero'를 준 때만. 오늘 상한을 다 받은 안내와 진주·승수 계산은 그대로
  ('src/battleRewards.ts', "export type BattleReward={pearls:number,capped:boolean,", "export type BattleReward={pearls:number,capped:boolean,why?:string,"),
  ('src/battleRewards.ts', " return {pearls:+d.p||0,capped:!!d.capped,goals}\n", " return {pearls:+d.p||0,capped:!!d.capped,why:d.why||'',goals}\n"),
  ('src/arena.ts', "p.capped?tr('\\n오늘 대전 보상 완료',", "p.why==='zero'?tr('\\n한 쌍도 못 맞춰서 진주는 없어요','\\nNo pearls: you made no matches'):p.capped?tr('\\n오늘 대전 보상 완료',"),
]

def link_ver(M):
    """게임 안에서 서로 넘어가는 주소에도 리조트 index.html과 같은 번호(v)를 붙임 (2026-12-30): 화면(html)이 바뀌었는데 옛 html이 남은 휴대폰이 지워진 옛 js를 찾지 않게.
    빌드 전에 고쳐야 js 파일 이름도 함께 바뀜. 번호는 index.html의 marine-connect 주소 6곳만 올리고 다시 빌드"""
    import re
    s = open(os.path.join(REPO, 'index.html'), encoding='utf-8').read()
    v = re.findall(r"mcOpen\('(?:index|triple)\.html\?v=(\d+)'|'triple_arena\.html\?v=(\d+)'|'&v=(\d+)'\)|marine-connect/index\.html\?aqua=1&v=(\d+)|marine-connect/aqua\.html\?v=(\d+)", s)
    v = [''.join(x) for x in v]; assert len(v) == 6 and len(set(v)) == 1, v
    n = 0
    for d in [os.path.join(M, 'src'), M]:
        for f in sorted(os.listdir(d)):
            if not f.endswith(('.ts', '.html')): continue
            p = os.path.join(d, f); s = open(p, encoding='utf-8').read()
            t, k = re.subn(r"\./(index|stages|arena|gallery|solo|practice|triple(?:_[a-z]+)?)\.html(\?)?", lambda m: './' + m[1] + '.html?v=' + v[0] + ('&' if m[2] else ''), s)
            t, j = re.subn(r'href=(["\'])\./\1', 'href="./index.html?v=' + v[0] + '"', t); k += j  # 홈으로
            if k: open(p, 'w', encoding='utf-8').write(t); n += k
    p = os.path.join(M, 'src', 'dexPage.ts'); s = open(p, encoding='utf-8').read(); a = ")+'?aqua=1'"; assert s.count(a) == 1  # 도감에서 돌아가는 주소: 이미 ?v= 가 붙었으므로 &
    open(p, 'w', encoding='utf-8').write(s.replace(a, ")+'&aqua=1'"))
    assert n > 30, n; print('link_ver', v[0], n)

def add_triple(M):
    for f, a, b in TRIPLE_PATCH:
        p = os.path.join(M, f); s = open(p, encoding='utf-8').read()
        assert s.count(a) == 1, (f, a[:60], s.count(a))
        open(p, 'w', encoding='utf-8').write(s.replace(a, b))
    for f in ('triple.html', 'triple_play.html', 'triple_stages.html', 'triple_arena.html', 'triple_battle.html', 'aqua.html'):  # aqua.html = 방명록 맨 위 대표 아쿠아리움(수조만)
        shutil.copy(os.path.join(TRIPLE, f), M)
    for d, to in (('src', 'src'), ('ui', 'public/ui'), ('audio', 'public/audio'), ('tests', 'tests')):
        for f in os.listdir(os.path.join(TRIPLE, d)):
            if not f.startswith('.'): shutil.copy(os.path.join(TRIPLE, d, f), os.path.join(M, to))

UNUSED = ['ui/shell-button.png','ui/popup.png','ui/mint-button.png','ui/shell-panel.png','ui/ocean.png','ui/star.png','ui/wave.png','ui/bubbles.png']

def light_art(out):
    """가벼운 그림 (2026-12-26 사용자): 큰 그림 5장과 스테이지 배경 50장을 다시 압축한 것으로 바꿈(23.1MB → 16.5MB). 원본은 zip에 그대로.
    그림은 원본보관/사천성_새로제작/가벼운그림/ (목록.json = 원본 이름: [새 이름, 원본 sha1]). 새 zip에서 원본 그림이 바뀌었으면 멈춤 → 그 그림만 다시 압축"""
    import hashlib, json
    d = os.path.join(REPO, '원본보관', '사천성_새로제작', '가벼운그림')
    for a, (b, h) in json.load(open(os.path.join(d, '목록.json'), encoding='utf-8')).items():
        p = os.path.join(out, a)
        assert hashlib.sha1(open(p, 'rb').read()).hexdigest() == h, ('원본 그림이 바뀜, 다시 압축할 것', a)
        os.remove(p); shutil.copy(os.path.join(d, b), os.path.join(out, b))
        if a == b: continue
        n = 0  # 형식이 바뀐 그림(special.png → webp)은 부르는 주소도
        for r, _, fs in os.walk(os.path.join(out, 'assets')):
            for f in fs:
                if not f.endswith(('.js', '.css')): continue
                q = os.path.join(r, f); s = open(q, encoding='utf-8').read()
                if a in s: open(q, 'w', encoding='utf-8').write(s.replace(a, b)); n += 1
        assert n, ('부르는 곳이 없음', a)

def pad_art(P):
    """패드용 배경 52장 (2026-12-29): 원본보관/사천성_새로제작/패드배경/*.webp → theme/pad/. 이름은 휴대폰 배경과 같음"""
    d = os.path.join(REPO, '원본보관', '사천성_새로제작', '패드배경'); o = os.path.join(P, 'theme', 'pad')
    need = sorted(['sea_main.webp', 'sea_play.webp'] + ['s%02d%s.webp' % (i, n) for i in range(1, 26) for n in ('', 'n')])
    assert sorted(f for f in os.listdir(d) if f.endswith('.webp')) == need, '패드 배경이 모자라거나 남음'
    os.makedirs(o)
    for f in need: shutil.copy(os.path.join(d, f), o)

def late_css(D):
    """나중에 부르는 모듈(await import)의 모양 파일을 처음부터 받게 함 (2026-12-28): 트리플매치 홈은 마린커넥트 홈을 나중에 불러, 그 모양 파일이 오기 전에 단추 그림이 원래 크기(256)로 크게 보였음.
    vite가 적어 둔 목록(__vite__mapDeps)에서 html에 없는 것을 맨 뒤에 같은 차례로 더함 → 겹치는 모양의 이기는 순서가 전과 같음"""
    import re
    for f in sorted(os.listdir(D)):
        if not f.endswith('.html'): continue
        p = os.path.join(D, f); h = open(p, encoding='utf-8').read(); add = []
        for js in re.findall(r'<script type="module" crossorigin src="\./(assets/[^"]+\.js)"', h):
            m = re.search(r'm\.f=(\[[^\]]*\])', open(os.path.join(D, js), encoding='utf-8').read())
            for x in __import__('json').loads(m.group(1)) if m else []:
                u = './assets/' + x[2:]
                if u in h: continue
                assert os.path.isfile(os.path.join(D, 'assets', x[2:])), x
                add.append('<link rel="stylesheet" crossorigin href="%s">' % u if x.endswith('.css') else '<link rel="modulepreload" crossorigin href="%s">' % u)
        if f == 'triple.html': assert sum('stylesheet' in a for a in add) == 5, add
        if add:
            i = h.rindex('<link rel="stylesheet"'); i = h.index('>', i) + 1
            open(p, 'w', encoding='utf-8').write(h[:i] + ''.join('\n  ' + a for a in add) + h[i:]); print('late_css', f, len(add))

def one_font(M):
    """공용 글씨체 Noto Sans KR (2026-12-28, 리조트와 같은 fonts/noto): 휴대폰마다 다른 기본 글씨를 바꿈. 꾸밈 글씨(Fredoka MC, 로고 그림)는 그대로"""
    import re
    n = 0
    for d in [os.path.join(M, 'src'), M]:
        for f in sorted(os.listdir(d)):
            if not f.endswith(('.css', '.ts', '.html')): continue
            p = os.path.join(d, f); s = open(p, encoding='utf-8').read()
            t = re.sub(r'''(?:ui-rounded|-apple-system),(?:(['"])Apple SD Gothic Neo\1,)?(?:"Noto Sans KR",)?(?=system-ui|sans-serif)''', 'Noto Sans KR,', s)
            t = re.sub(r'(\d(?:px)? )(?=system-ui|sans-serif)', r'\1Noto Sans KR,', t)
            assert 'ui-rounded' not in t and '-apple-system' not in t, f
            n += s != t
            if s != t: open(p, 'w', encoding='utf-8').write(t)
    assert n > 10, n

def font_link(D):
    for f in sorted(os.listdir(D)):
        if not f.endswith('.html') or f == 'aqua.html': continue  # 글씨가 없는 화면
        p = os.path.join(D, f); h = open(p, encoding='utf-8').read(); assert h.count('</title>') == 1, f
        open(p, 'w', encoding='utf-8').write(h.replace('</title>', '</title><link rel="stylesheet" href="../fonts/noto/noto.css?v=1">'))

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
    add_triple(M)
    for f in sorted(os.listdir(AQUA)):
        if f.endswith('.ts'): shutil.copy(os.path.join(AQUA, f), os.path.join(M, 'src'))
    link_ver(M)
    one_font(M)
    T = os.path.join(M, 'public', 'tiles'); tile_art(T, os.path.join(T, 't'))
    pad_art(os.path.join(M, 'public'))  # 빌드 전에 있어야 모양 파일의 주소가 바르게 바뀜
    env = dict(os.environ, PATH=NODEBIN + os.pathsep + os.environ.get('PATH', ''))
    run = lambda *c: subprocess.run(c, cwd=M, env=env, check=True)
    run('npm', 'ci', '--ignore-scripts', '--no-audit', '--no-fund')
    run('npm', 'run', 'build')
    run('npm', 'test')
    D = os.path.join(M, 'dist')
    for u in UNUSED:
        os.remove(os.path.join(D, u))
    light_art(D)
    late_css(D)
    font_link(D)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(D, OUT)
    n = sum(len(f) for _, _, f in os.walk(OUT)); sz = sum(os.path.getsize(os.path.join(r, x)) for r, _, f in os.walk(OUT) for x in f)
    print('ok', OUT, n, 'files', round(sz / 1048576, 1), 'MB')

main()
