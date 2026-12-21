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
운영전고칠것: 실시간 대전 서버(tools/mc-match)는 Edge Function 무료 한도 월 50만 번(약 1,000판) — 넘으면 유료. 타임어택 기록은 휴대폰이 잰 시간을 그대로 받음 → 서버 검증. 주간 순위 보상(특별 생물)은 아직 없음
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
  ('src/arena2.css',
   "width:min(100%,calc((100dvh - 300px)*.835))",
   "width:calc(min(100%,calc((100dvh - 205px) * .8727)) * .88)"),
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
