// 트리플매치 1:1 대전 규칙 (2026-12-26). 게임(tmBattle.ts)과 대전 서버(tools/tm-match/index.ts, tools/tm-match/make.py가 이 파일을 넣어 만듦)가 똑같이 씀 — 한쪽만 바꾸지 말 것
// 방식: 두 사람이 똑같은 판을 각자 풀고, 휴대폰은 누른 순서를 2.5초마다 모아 보냄. 서버가 같은 규칙으로 다시 해 보고 점수를 정함
// 대표님이 정할 것(지금은 임시값): AWAY 끊긴 뒤 지는 시간, LIMIT 시간, LOCK 쟁반이 찼을 때 벌칙, STAGES 판 크기, 승패 규칙(finish)
import E from './tmEngine.mjs'
export const CD=5000,LIMIT=120000,LOCK=2000,GRACE=1500,SYNC=2500,TRAY=7,PACE=250,LATE=4000,HOLD=5000,AWAY=15000,WAIT=180000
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
export function expire(r,now){
 if(r.done)return
 // 경기 시간이 끝난 뒤에는 끊김을 보지 않고 묶음 수로만 정함(2차 감사): 둘 다 자리를 비웠을 때 먼저 돌아온 사람이 이기지 않게.
 // 시간 안에 15초를 넘겼어도 확인이 종료 뒤면 묶음 수 = 남은 사람이 시간 안에 있었다면 2.5초마다 물으므로 그때 이미 나감 승리로 끝났음
 if(r.begin&&now>=r.end){if(now>=r.end+GRACE)finish(r,undefined,now);return}
 const absent=r.players.filter(p=>!p.departed&&now-p.seen>(r.begin?AWAY:WAIT))   // 기다릴 때는 카톡으로 초대하러 나가도 자리를 남겨 둠
 if(absent.length){if(r.begin){for(const p of absent)p.departed=true;departures(r,now)}else{r.players=r.players.filter(p=>!absent.includes(p));r.players.forEach((p,i)=>p.team=i)}}
}
/** 두 사람이 모두 화면을 보고 있을 때만 시작 */
const ready=(r,now)=>{if(!r.begin&&r.players.length===2&&r.players.every(p=>now-p.seen<=6000)){r.begin=now+CD;r.end=r.begin+LIMIT}}
// 끝난 방은 남은 사람이 결과를 받을 때까지(길어도 HOLD) 새 판으로 바꾸지 않음: 먼저 바꾸면 상대의 결과·늦은 누르기(LATE)가 사라짐
const held=(r,now)=>r.done&&now-r.doneAt<HOLD&&r.players.some(p=>!p.departed&&!p.saw)
/** 들어가지 못하고 기다려야 하면(held) 방을 그대로 돌려줌 = tok이 방에 없음 → handle이 'wait' */
export function join(r,code,now,uid,tok,seed){
 if(r){expire(r,now);if(held(r,now))return r}
 if(!r||r.done||r.players.every(p=>now-p.seen>600000))r=newRoom(code,seed)
 if(r.begin||r.players.filter(p=>p.uid!==uid).length>=2)throw Error('full')
 r.players=r.players.filter(p=>p.uid!==uid)   // 같은 사람이 다시 들어오면 옛 자리 지움
 r.players.push({uid,tok,seen:now,s:side()});r.players.forEach((p,i)=>p.team=i)
 ready(r,now)
 return r
}
/** 방 안에서 한 번: sync(누른 순서 보내기·상대 보기) · leave. from = 보낸 것의 첫 번호(이미 받은 것은 건너뜀) */
export function act(r,tok,q,now){
 const p=r.players.find(a=>a.tok===tok);if(!p)throw Error('session')
 p.seen=now;expire(r,now)   // 지금 말을 건 사람은 끊긴 것이 아님
 // 시간이 끝난 뒤의 나가기: 묶음 수로 정함. 둘 다 나가면 물어볼 사람이 없으므로 그 자리에서 끝냄(결과가 저장됨)
 if(q.op==='leave'){if(!r.done){if(r.begin&&now>=r.end){p.saw=true;if(r.players.every(a=>a.saw||a.departed))finish(r,undefined,now)}else if(r.begin){p.departed=true;departures(r,now)}else{r.players=r.players.filter(a=>a!==p);r.players.forEach((a,i)=>a.team=i)}}return {}}
 ready(r,now);let bad=false
 // 상대가 나간 순간 아직 못 보낸 누르기(SYNC 간격만큼)는 LATE 동안 더 받음: 맞추고도 0묶음이 되지 않게. 승패는 바뀌지 않음
 const late=r.quit&&r.out===p.team&&now<=r.quitAt+LATE&&now<=r.end+GRACE
 if(q.op==='sync'&&r.begin&&now>=r.begin&&(!r.done||late)&&!p.departed&&Array.isArray(q.picks)&&q.picks.length<=120&&Number.isInteger(q.from)&&q.from<=p.s.n){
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
 return {seat:p.team,count:r.players.length,started:!!r.begin,seed:r.begin?r.seed:-1,elapsed:r.begin?now-r.begin:0,left:r.begin?Math.max(0,r.end-Math.max(now,r.begin)):0,n:p.s.n,bad,
  me:{...v(p),...(bad||q.full?{state:{...p.s,until:Math.max(0,p.s.until-now)}}:{})},foe:v(foe)||null,out:r.done?r.out:undefined,forfeited:!!p.departed}
}
/** store: get(code)→{ver,state}|null · put(code,ver|null,state)→true|false(누가 먼저 바꿈). user(auth)→로그인 번호|null */
export async function handle(q,store,user,auth,now=Date.now()){
 if(q.op==='join'){
  const code=String(q.code||'').toUpperCase()   // 모양부터 확인: 이상한 코드로는 로그인 확인·표 읽기를 하지 않음
  if(!/^\w{6}$/.test(q.id))throw Error('join')
  if(!/^[A-Z0-9]{4,8}$/.test(code))throw Error('code')
  const uid=await user(auth);if(!uid)throw Error('login')
  const tok=code+'.'+crypto.randomUUID(),seed=crypto.getRandomValues(new Uint32Array(1))[0]%1000000
  for(let n=0;n<8;n++){const row=await store.get(code)
   if(row&&!row.state.done){expire(row.state,now);if(row.state.done){await store.put(code,row.ver,row.state);continue}}   // 들어오는 순간 끝난 것으로 정해진 경기는 결과부터 저장하고 다시(바로 새 방으로 바꾸면 결과가 안 남음)
   const r=join(row?row.state:null,code,now,uid,tok,seed)
   if(!r.players.some(p=>p.tok===tok))throw Error('wait')
   if(await store.put(code,row?row.ver:null,r))return {token:tok}}
  throw Error('busy')
 }
 if(q.op!=='sync'&&q.op!=='leave')throw Error('op')
 const tok=String(q.token||''),code=tok.split('.')[0]
 if(!/^[A-Z0-9]{4,8}$/.test(code))throw Error('session')
 for(let n=0;n<8;n++){const row=await store.get(code);if(!row)throw Error('session');const res=act(row.state,tok,q,now);if(await store.put(code,row.ver,row.state))return res}
 throw Error('busy')
}
