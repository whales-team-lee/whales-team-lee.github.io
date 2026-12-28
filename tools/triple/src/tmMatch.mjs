// 트리플매치 1:1 대전 규칙 (2026-12-26). 게임(tmBattle.ts)과 대전 서버(tools/tm-match/index.ts, tools/tm-match/make.py가 이 파일을 넣어 만듦)가 똑같이 씀 — 한쪽만 바꾸지 말 것
// 방식: 두 사람이 똑같은 판을 각자 풀고, 휴대폰은 누른 순서를 2.5초마다 모아 보냄. 서버가 같은 규칙으로 다시 해 보고 점수를 정함
// 대표님이 정할 것(지금은 임시값): AWAY 끊긴 뒤 지는 시간, LIMIT 시간, LOCK 쟁반이 찼을 때 벌칙, STAGES 판 크기, 승패 규칙(finish)
import E from './tmEngine.mjs'
export const CD=5000,LIMIT=120000,LOCK=2000,GRACE=1500,SYNC=2500,TRAY=7,PACE=250,LATE=4000,HOLD=5000,AWAY=15000,WAIT=180000
/** 2026-12-27 사용자: 둘 다 '준비'를 누르고(ok) 두 휴대폰이 경기 화면과 판 그림을 다 받은 뒤(ld) 시작 시각을 정함. LEAD = 그 소식이 두 휴대폰에 닿을 여유(3부터 함께 보게), LOAD = 이 안에 못 열면 준비를 풂.
 *  옛 화면(rd 없음)은 준비 버튼이 없으므로 들어오면 준비된 것으로 봄 → 방에 갇히지 않음 */
export const LEAD=2000,LOAD=20000
/** 2026-12-28 2차 감사: START 순간에 이 시간 넘게 소식이 없었으면 START 전에 끊긴 사람. 화면은 카운트다운 중 1.5초마다, START 0.9초 전까지 물으므로 보통은 2.4초 안 */
const GONE=4000
/** 쓰는 판: 얼음·물음표 없음, 54~60장, 자동 풀이 성공률 88% 이상 (tools/triple/sim 참고) */
export const STAGES=[76,86,97,106,107,163,188,232,247,298,311,316,383,398,427,451,455,511,518,524,547,586,608,614,632,635,691,694,724,743,779,823,839,859,863,887,892,896,902,931,944,947,958,974]
export const boardOf=seed=>E.build(STAGES[seed%STAGES.length]).tiles
export const side=()=>({n:0,tray:[],gone:[],triples:0,fulls:0,until:0,done:false})
/** 한 사람이 타일 하나를 누름. 'ok' 담음 · 'match' 3개 모음 · 'full' 쟁반이 차서 모두 판으로 돌아감 · 'wait' 벌칙 중 · 'bad' 못 누름 */
export function tapTile(b,s,id,now,slack=0){
 if(s.done)return 'bad'
 if(now<s.until-slack)return 'wait'
 const off=new Set([...s.tray,...s.gone]),t=b.find(u=>u.id===id)
 if(!t||off.has(id)||b.some(u=>!off.has(u.id)&&E.covers(u,t)))return 'bad'
 s.tray.push(id);s.n++
 const same=s.tray.filter(i=>b.find(u=>u.id===i).k===t.k)
 if(same.length===3){s.tray=s.tray.filter(i=>!same.includes(i));s.gone.push(...same);s.triples++;if(s.gone.length===b.length)s.done=true;return 'match'}
 if(s.tray.length>=TRAY){s.tray=[];s.fulls++;s.until=now+LOCK;return 'full'}
 return 'ok'
}
export function newRoom(code,seed){return {code,seed,players:[],begin:0,end:0,first:'expired'}}
function finish(r,out,now){if(r.done)return;r.done=true;r.doneAt=now;const [a,b]=r.players.map(p=>p.s.triples);r.out=out!==undefined?out:a===b?r.first:a>b?0:1}
// quit = 상대가 나가거나 끊겨서 끝난 경기. 이때 이긴 사람은 한 묶음 이상 맞췄어야 진주를 받음(docs/supabase_tm.sql tm_battle_pay)
function departures(r,now){const on=r.players.map(p=>!p.departed);if(!on[0]||!on[1]){if(!r.done){r.quit=true;r.quitAt=now}finish(r,on[0]?0:on[1]?1:'expired',now)}}
/** START 뒤 처음 온 말에서 딱 한 번(on): START 전에 끊긴 사람이 있는데 물리는 시간대에 아무도 묻지 않아 그냥 지나간 것이면 그때 물림.
 *  한 번 지나가면 다시 물리지 않으므로, START 뒤에 끊거나 나가서 지는 경기를 무르는 길은 없음 */
function opened(r,now){
 if(!r.begin||now<r.begin||r.on||r.done)return
 r.on=1
 if(r.players.every(p=>p.rd&&!p.departed)&&r.players.some(p=>r.begin-Math.max(p.seen,r.begin-CD-LEAD)>GONE)){undo(r,now);r.late=now}
}
export function expire(r,now){
 if(r.done)return
 opened(r,now)
 // 2026-12-28 2차 감사: START 전에는 끊겨도 지지 않음(끊김은 START부터 셈). 새 화면끼리는 시작 시각을 정한 뒤 CD(5초) 동안 소식이 없는 사람이 있으면 시작을 물리고(자리는 그대로) 다시 준비 — 화면이 START 0.9초 전부터는 묻지 않으므로 그 전에 알게
 if(r.begin&&now<r.begin){if(early(r,now)&&r.players.some(p=>now-Math.max(p.seen,r.begin-CD-LEAD)>CD)){undo(r,now);r.late=now}return}
 // 경기 시간이 끝난 뒤에는 끊김을 보지 않고 묶음 수로만 정함(2차 감사): 둘 다 자리를 비웠을 때 먼저 돌아온 사람이 이기지 않게.
 // 시간 안에 15초를 넘겼어도 확인이 종료 뒤면 묶음 수 = 남은 사람이 시간 안에 있었다면 2.5초마다 물으므로 그때 이미 나감 승리로 끝났음
 if(r.begin&&now>=r.end){if(now>=r.end+GRACE)finish(r,undefined,now);return}
 const absent=r.players.filter(p=>!p.departed&&now-Math.max(p.seen,r.begin)>(r.begin?AWAY:WAIT))   // 기다릴 때는 카톡으로 초대하러 나가도 자리를 남겨 둠
 if(absent.length){if(r.begin){for(const p of absent)p.departed=true;departures(r,now)}else drop(r,absent)}
}
const isOk=p=>!p.rd||p.ok,isLd=p=>!p.rd||p.ld,here=(p,now)=>now-p.seen<=6000
// g = 준비 번호: 준비가 풀릴 때마다(드나듦·늦음·시작 물림) 올림. 새 화면은 자기가 본 번호를 붙여 보내므로 앞 판에서 늦게 온 준비·나가기를 가려냄 (2026-12-28 2차 감사)
const unready=r=>{r.go=0;r.g=(r.g||0)+1;for(const p of r.players)p.ok=p.ld=false}
const drop=(r,out)=>{r.players=r.players.filter(p=>!out.includes(p));r.players.forEach((p,i)=>p.team=i);unready(r)}
/** 새 화면끼리면 START 전에 나가도 진 것이 아님: 시작을 물리고 새 판으로 다시 기다림 */
const early=(r,now)=>r.begin&&now<r.begin&&r.players.every(p=>p.rd)
// 나간다는 소식과 엇갈려 START 직후의 누르기가 먼저 저장됐을 수 있으므로 점수·쟁반·누른 수까지 처음부터 (2026-12-28 2차 감사)
const undo=(r,now,out=[])=>{r.begin=r.end=r.on=0;r.first='expired';r.seed=(r.seed*7919+now)%1000000;for(const p of r.players)p.s=side();drop(r,out)}
/** 둘 다 준비 → go(두 휴대폰이 경기 화면을 엶) → 둘 다 다 받음 → 시작 시각. 두 사람이 모두 화면을 보고 있을 때만 */
const ready=(r,now)=>{
 if(r.begin||r.players.length!==2)return
 if(r.go&&now-r.go>LOAD){unready(r);r.late=now}
 if(!r.players.every(p=>isOk(p)&&(r.go||here(p,now))))return
 r.go=r.go||now
 if(r.players.every(p=>isLd(p)&&here(p,now))){r.begin=now+CD+(r.players.some(p=>p.rd)?LEAD:0);r.end=r.begin+LIMIT}
}
// 끝난 방은 남은 사람이 결과를 받을 때까지(길어도 HOLD) 새 판으로 바꾸지 않음: 먼저 바꾸면 상대의 결과·늦은 누르기(LATE)가 사라짐
const held=(r,now)=>r.done&&now-r.doneAt<HOLD&&r.players.some(p=>!p.departed&&!p.saw)
/** 들어가지 못하고 기다려야 하면(held) 방을 그대로 돌려줌 = tok이 방에 없음 → handle이 'wait' */
export function join(r,code,now,uid,tok,seed,rd=false,name=''){
 if(r){expire(r,now);if(held(r,now))return r}
 if(!r||r.done||r.players.every(p=>now-p.seen>600000))r=newRoom(code,seed)
 if(r.begin||r.players.filter(p=>p.uid!==uid).length>=2)throw Error('full')
 r.players=r.players.filter(p=>p.uid!==uid)   // 같은 사람이 다시 들어오면 옛 자리 지움
 unready(r);r.players.push({uid,tok,seen:now,rd,n:name,s:side()});r.players.forEach((p,i)=>p.team=i)
 ready(r,now)
 return r
}
/** 방 안에서 한 번: sync(누른 순서 보내기·상대 보기) · leave. from = 보낸 것의 첫 번호(이미 받은 것은 건너뜀)
 *  came = 이 말이 서버에 닿은 시각 (now는 이미 저장된 말보다 과거가 되지 않게 맞춘 시각, tick) */
export function act(r,tok,q,now,came=now){
 const p=r.players.find(a=>a.tok===tok);if(!p)throw Error('session')
 opened(r,now);p.seen=now;expire(r,now)   // 지금 말을 건 사람은 끊긴 것이 아님 (START 전에 끊겼는지는 그 전에 봄)
 const g=r.g||0,past=q.g!==undefined&&q.g!==g   // past = 앞 판(준비가 풀리기 전)에서 보낸 말이 늦게 옴
 const page=Number.isInteger(q.w)?q.w:0,shut=page<(p.w||0);if(!shut)p.w=page   // w = 화면을 연 번호. shut = 새로 고치기 전 화면에서 늦게 온 말
 // 시간이 끝난 뒤의 나가기: 묶음 수로 정함. 둘 다 나가면 물어볼 사람이 없으므로 그 자리에서 끝냄(결과가 저장됨)
 // shut = 새로 고치기 전 화면에서 늦게 온 나가기: 새 화면이 이어 하고 있음. 정말 떠났으면 끊김으로 짐
 if(q.op==='leave'){if(!r.done&&!shut){if(r.begin&&now>=r.end){p.saw=true;if(r.players.every(a=>a.saw||a.departed))finish(r,undefined,now)}else if(r.begin){if(past)return {}/* 앞 판에서 보낸 나가기: 그 뒤 새 판에서 다시 준비를 눌러 시작했으므로 여기 있는 사람 */;if(early(r,came))undo(r,now,[p]);else{p.departed=true;departures(r,now)}}else drop(r,[p])}return {}}
 if(r.go&&!r.begin&&!shut&&!past)p.ld=q.ld===1   // 그림을 받는 중에 새로 고치면 다시 받는 중으로. 앞 판에서 늦게 온 말은 안 봄
 if(q.op==='ready'&&q.g===g&&!shut&&!r.begin&&!r.go&&r.players.length===2){p.ok=q.on===1;r.late=0}
 ready(r,now);let bad=false
 // 상대가 나간 순간 아직 못 보낸 누르기(SYNC 간격만큼)는 LATE 동안 더 받음: 맞추고도 0묶음이 되지 않게. 승패는 바뀌지 않음
 const late=r.quit&&r.out===p.team&&now<=r.quitAt+LATE&&now<=r.end+GRACE
 if(q.op==='sync'&&!past&&(q.seed===r.seed||q.seed===undefined&&!p.rd)/* 어느 판에서 누른 것인지: 옛 화면만 없어도 됨 */&&r.begin&&now>=r.begin&&(!r.done||late)&&!p.departed&&Array.isArray(q.picks)&&q.picks.length<=120&&Number.isInteger(q.from)&&q.from<=p.s.n){
  const b=boardOf(r.seed),foe=r.players.find(a=>a!==p)
  for(const id of q.picks.slice(p.s.n-q.from)){
   if(p.s.n>=8+(now-r.begin)/PACE)break               // 사람보다 빠름: 나머지는 다음에 받음
   const x=tapTile(b,p.s,id,now,700)
   if(x==='wait')break
   if(x==='bad'){bad=true;break}
   if(x==='match'&&p.s.triples>foe.s.triples)r.first=p.team
   if(p.s.done){finish(r,p.team,now);break}
  }
 }
 if(r.done)p.saw=true   // 결과를 받아 감
 const foe=r.players.find(a=>a!==p),v=a=>a&&{triples:a.s.triples,tray:a.s.tray.length,fulls:a.s.fulls,gone:!!a.departed}
 return {g:r.g||0,seat:p.team,count:r.players.length,started:!!r.begin,seed:r.begin||r.go?r.seed:-1,t:now,at:r.begin||undefined,
  wait:r.begin||r.done?undefined:{go:!!r.go,late:!!r.late,s:r.players.map(a=>({n:a.n||'',ok:!!isOk(a),away:!here(a,now)}))},soft:early(r,now)?1:undefined,elapsed:r.begin?now-r.begin:0,left:r.begin?Math.max(0,r.end-Math.max(now,r.begin)):0,n:p.s.n,bad,
  me:{...v(p),...(bad||q.full?{state:{...p.s,until:Math.max(0,p.s.until-now)}}:{})},foe:v(foe)||null,out:r.done?r.out:undefined,forfeited:!!p.departed}
}
/** 2026-12-28: 저장이 겹쳐 다시 하거나 늦게 읽은 말은, 그사이 저장된 말보다 과거의 시각으로 적지 않음(접속 시각이 뒤로 가 멀쩡한 판이 물리던 것). 겹치지 않으면 닿은 시각 그대로 */
const tick=(r,now)=>Math.max(now,...(r?.players||[]).map(p=>p.seen))
/** store: get(code)→{ver,state}|null · put(code,ver|null,state)→true|false(누가 먼저 바꿈). user(auth)→로그인 번호|null */
export async function handle(q,store,user,auth,came=Date.now()){
 if(q.op==='join'){
  const code=String(q.code||'').toUpperCase()   // 모양부터 확인: 이상한 코드로는 로그인 확인·표 읽기를 하지 않음
  if(!/^\w{6}$/.test(q.id))throw Error('join')
  if(!/^[A-Z0-9]{4,8}$/.test(code))throw Error('code')
  const uid=await user(auth);if(!uid)throw Error('login')
  const name=String(store.nick?await store.nick(uid).catch(()=>'')||'':'').slice(0,12),tok=code+'.'+crypto.randomUUID(),seed=crypto.getRandomValues(new Uint32Array(1))[0]%1000000
  for(let n=0;n<8;n++){const row=await store.get(code),now=tick(row?.state,came)
   if(row&&!row.state.done){expire(row.state,now);if(row.state.done){await store.put(code,row.ver,row.state);continue}}   // 들어오는 순간 끝난 것으로 정해진 경기는 결과부터 저장하고 다시(바로 새 방으로 바꾸면 결과가 안 남음)
   const r=join(row?row.state:null,code,now,uid,tok,seed,q.rd===1,name)
   if(!r.players.some(p=>p.tok===tok))throw Error('wait')
   if(await store.put(code,row?row.ver:null,r))return {token:tok}}
  throw Error('busy')
 }
 if(!['sync','ready','leave'].includes(q.op))throw Error('op')
 const tok=String(q.token||''),code=tok.split('.')[0]
 if(!/^[A-Z0-9]{4,8}$/.test(code))throw Error('session')
 for(let n=0;n<8;n++){const row=await store.get(code);if(!row)throw Error('session');const res=act(row.state,tok,q,tick(row.state,came),came);if(await store.put(code,row.ver,row.state))return res}
 throw Error('busy')
}
