// 시험: node tools/mc-match/test.mjs — 가짜 저장소로 1:1 대전 (서버에 아무것도 보내지 않음)
// 시계(T)를 직접 움직여 카운트다운·동시 누르기·마지막 두 칸·다시 대전까지 확인 (2026-12-22)
import {handle,route,CD} from './index.ts'
const db=new Map(),store={async get(c){const r=db.get(c);return r?{ver:r.ver,state:structuredClone(r.state)}:null},
 async put(c,v,s){const r=db.get(c);if(v===null){if(r)return false;db.set(c,{ver:1,state:structuredClone(s)});return true}if(!r||r.ver!==v)return false;db.set(c,{ver:v+1,state:structuredClone(s)});return true}}
const user=async a=>a==='Bearer A'?'uidA':a==='Bearer B'?'uidB':null
const ok=(c,m)=>{if(!c){console.log('FAIL',m);process.exit(1)}console.log('ok',m)}
let T=1766400000000
const H=(q,auth='')=>handle(q,store,user,auth,T)
const st=code=>db.get(code).state
const pairs=tl=>{const out=[];for(let i=0;i<tl.length;i++)for(let j=i+1;j<tl.length;j++)if(route(tl,tl[i],tl[j]))out.push([tl[i],tl[j]]);return out}
const at=t=>t.y*6+t.x

try{await H({op:'join',mode:2,id:'abc123',code:'1234X'});ok(0,'login')}catch(e){ok(e.message==='login','비회원은 못 들어감')}
let a=(await H({op:'join',mode:2,id:'aaaaaa',code:'1234X'},'Bearer A')).token
let r=await H({op:'poll',token:a});ok(!r.started&&r.count===1,'한 명 기다림')
let b=(await H({op:'join',mode:2,id:'bbbbbb',code:'1234X'},'Bearer B')).token

// 1. 카운트다운: 다 들어오면 바로 판을 주지 않고 5초 뒤 시작, 그동안 누르기 무시, 남은 시간은 2분 그대로
r=await H({op:'poll',token:a})
ok(r.started&&r.elapsed===-CD&&r.tiles.length===0&&r.left===120000,'두 명 → 카운트다운 '+CD/1000+'초 (판 숨김, 남은 시간 2:00)')
let p0=pairs(st('1234X').tiles)[0]
r=await H({op:'tap',token:a,i:at(p0[0]),rev:0,id:p0[0].id});ok(r.locks[0][0]===-1,'카운트다운 중 누르기 무시')
T+=CD;r=await H({op:'poll',token:a});ok(r.elapsed===0&&r.tiles.filter(Boolean).length===42,'START → 42칸, 시간 0부터')

// 2. 같은 칸을 동시에: 먼저 도착한 사람이 고름, 늦은 사람은 못 고름
p0=pairs(st('1234X').tiles)[0]
await H({op:'tap',token:a,i:at(p0[0]),rev:0,id:p0[0].id})
r=await H({op:'tap',token:b,i:at(p0[0]),rev:0,id:p0[0].id})
ok(r.locks[0][0]===at(p0[0])&&r.locks[1][0]===-1,'같은 칸 동시 → 먼저 누른 사람(A)만 고름')

// 3. 동시 누르기: A가 짝을 맞춰 판 번호가 올라도, B가 옛 번호로 누른 다른 칸은 같은 생물이면 받음
r=await H({op:'tap',token:a,i:at(p0[1]),rev:0,id:p0[1].id});ok(r.rev===1,'A가 짝 맞춤 → 판 번호 1')
const q=pairs(st('1234X').tiles).find(([x,y])=>x.id!==p0[0].id)
r=await H({op:'tap',token:b,i:at(q[0]),rev:0,id:q[0].id});ok(r.locks[1][0]===at(q[0]),'B가 옛 판 번호(0)로 누른 칸도 같은 생물이면 받음')
T+=2100;r=await H({op:'tap',token:b,i:at(q[1]),rev:0,id:'999'});ok(r.locks[1][0]===-1,'생물 이름이 다르면 버림')
r=await H({op:'tap',token:b,i:at(q[1]),rev:0});ok(r.locks[1][0]===-1,'옛 번호 + 생물 이름 없음(옛 게임) → 예전처럼 버림')
{const s=st('1234X');s.dealt=1;db.get('1234X').state=s}
r=await H({op:'tap',token:b,i:at(q[1]),rev:0,id:q[1].id});ok(r.locks[1][0]===-1,'판을 새로 섞은 뒤의 옛 누르기는 버림')

// 4. 마지막 두 칸: 둘 중 아무거나 먼저 누른 사람이 차지, 상대는 두 칸 모두 못 고름
{const s=st('1234X'),last=pairs(s.tiles)[0];s.tiles=[last[0],last[1]];s.dealt=s.rev;for(const p of s.players){p.lock=-1;p.until=0;p.previous=-1}db.get('1234X').state=s}
const L=st('1234X').tiles
await H({op:'tap',token:a,i:at(L[0]),rev:st('1234X').rev,id:L[0].id})
r=await H({op:'tap',token:b,i:at(L[1]),rev:st('1234X').rev,id:L[1].id})
ok(r.locks[0][0]===at(L[0])&&r.locks[1][0]===-1,'마지막 두 칸: A가 먼저 하나 → B는 다른 칸도 못 고름')
r=await H({op:'tap',token:a,i:at(L[1]),rev:st('1234X').rev,id:L[1].id})
ok(st('1234X').done,'A가 마지막 짝까지 → 판 끝, 결과 '+st('1234X').out)

// 5. 다시 대전: 끝난 방에 같은 코드로 다시 들어오면 새 방, 둘 다 오면 다시 카운트다운
const v=db.get('1234X').ver;ok(await store.put('1234X',v,st('1234X'))&&!(await store.put('1234X',v,st('1234X'))),'같은 버전 두 번 저장 → 하나만')
T+=1000;a=(await H({op:'join',mode:2,id:'aaaaaa',code:'1234X'},'Bearer A')).token
r=await H({op:'poll',token:a});ok(!r.started&&r.count===1,'다시 대전: A 먼저 → 새 방에서 상대 기다림')
b=(await H({op:'join',mode:2,id:'bbbbbb',code:'1234X'},'Bearer B')).token
r=await H({op:'poll',token:b});ok(r.started&&r.elapsed===-CD&&r.score.join()==='0,0','B도 다시 대전 → 같은 방, 새 카운트다운')

// 6. 한 판 끝까지 (둘이 번갈아 맞는 짝을 찾아 누름)
T+=CD;let turn=0,taps=0
while(taps<400){const tok=turn%2?b:a;r=await H({op:'poll',token:tok});if(r.out!==undefined)break
 const pr=pairs(st('1234X').tiles)[0];if(!pr)break
 const r1=await H({op:'tap',token:tok,i:at(pr[0]),rev:r.rev,id:pr[0].id});r=await H({op:'tap',token:tok,i:at(pr[1]),rev:r1.rev,id:pr[1].id})
 taps+=2;turn++;T+=50}
const s=st('1234X');ok(s.done&&s.score[0]+s.score[1]===42,'한 판 끝까지, 결과 '+s.out+' 점수 '+s.score.join(':')+' rev '+s.rev)
r=await H({op:'leave',token:b}).catch(e=>({e:e.message}));ok(true,'나가기 '+JSON.stringify(r).slice(0,40))

// 7. 선택 유지 (2026-12-22 사용자: 동시에 누를 때 선택이 잘 안 됨) — 작은 판을 직접 놓고 확인
{const C='5555Y';const ta=(await H({op:'join',mode:2,id:'aaaaaa',code:C},'Bearer A')).token,tb=(await H({op:'join',mode:2,id:'bbbbbb',code:C},'Bearer B')).token
 T+=CD+10;const t=(x,y,id)=>({x,y,z:0,id})
 {const s=st(C);s.tiles=[t(0,0,'S'),t(2,0,'S'),t(0,6,'S'),t(2,6,'S'),t(4,3,'P'),t(5,3,'P'),t(0,3,'Q'),t(5,6,'Q')];db.get(C).state=s}
 const rv=()=>st(C).rev,tap=(tok,x,y,id)=>H({op:'tap',token:tok,i:y*6+x,rev:rv(),id})
 await tap(ta,0,0,'S')
 r=await tap(tb,2,0,'S');ok(r.locks[0][0]===0&&r.locks[1][0]===2&&!r.miss,'같은 생물(4칸)을 서로 골라도 둘 다 그대로')
 T+=100;await tap(tb,2,0,'S')/* B 선택 풀기 */;T+=100
 await tap(tb,4,3,'P');r=await tap(tb,5,3,'P');ok(r.rev===1&&r.locks[0][0]===0,'B가 다른 짝을 맞춰도 A가 골라 둔 칸은 그대로')
 r=await tap(ta,2,0,'S');ok(r.rev===2,'A는 이어서 두 번째 칸만 눌러 짝 맞춤')
 await tap(ta,0,3,'Q');r=await tap(tb,5,6,'Q');ok(r.miss&&r.locks[0][0]>=0&&r.locks[1][0]===-1,'두 칸뿐인 생물: 먼저 고른 A 몫, 늦은 B만 실패(miss)')
 r=await tap(tb,0,3,'Q');ok(r.miss,'상대가 잡은 칸을 누르면 실패(miss)')}

// 8. 상태만 묻는 요청은 바뀐 것이 없으면 저장하지 않음 (2026-12-26 사용자: 2:2 대전 렉)
{const C='4444Z';const ks=[];const u4=async a=>a,H4=(q,a='')=>handle(q,store,u4,a,T)
 for(let i=0;i<4;i++)ks.push((await H4({op:'join',mode:4,id:'pppp0'+i,code:C},'u'+i)).token)
 T+=CD+10;for(const k of ks)await H4({op:'poll',token:k})
 let v=db.get(C).ver;T+=500;for(const k of ks)r=await H4({op:'poll',token:k});ok(db.get(C).ver===v&&r.v===v,'2:2 상태 묻기 4번 → 저장 0번')
 const p=pairs(st(C).tiles)[0];r=await H4({op:'tap',token:ks[0],i:at(p[0]),rev:0,id:p[0].id});ok(r.v===v+1&&db.get(C).ver===v+1,'누르기는 저장하고 번호가 오름')
 r=await H4({op:'poll',token:ks[1]});ok(r.locks[0][0]===at(p[0]),'다른 사람 상태에 바로 보임')
 T+=2100;v=db.get(C).ver;for(const k of ks)await H4({op:'poll',token:k});ok(db.get(C).ver===v+4,'2초가 지나면 아직 있음 표시를 저장')
 for(let n=0;n<13;n++){T+=1000;for(const k of ks.slice(0,3))r=await H4({op:'poll',token:k})}
 ok(r.departed[3]&&!r.departed[0]&&!r.departed[1]&&!r.departed[2]&&r.out===undefined,'끊긴 사람만 나간 것으로, 나머지는 계속')
 while(T<=st(C).end&&!st(C).extra){T+=1000;for(const k of ks.slice(0,3))r=await H4({op:'poll',token:k})}
 r=await H4({op:'poll',token:ks[0]});ok(r.extra&&st(C).extra,'0:0으로 시간 끝 → 연장전이 저장됨')
 T+=1000;for(const k of ks.slice(0,3))await H4({op:'poll',token:k});for(let n=0;n<15;n++){T+=1000;for(const k of ks.slice(0,3))r=await H4({op:'poll',token:k})}
 ok(r.out!==undefined&&st(C).done,'연장전도 끝 → 결과가 저장됨 '+r.out)}

// 9. 빨리 다시 대전해도 상대가 결과를 받음 (2026-12-27 감사): 새 방에 직전 경기(prev)를 남겨 옛 번호표에도 결과를 줌
{const UU=n=>'u'+n,u9=async a=>a,P=(q,a='')=>handle(q,store,u9,a,T),J=async(C,m,n)=>(await P({op:'join',mode:m,id:'pppp0'+n,code:C},UU(n))).token
 // 서버의 결과 기록(mc_room_done)과 진주(mc_battle_pay)를 흉내: done이 처음 될 때만 기록, 번호표마다 한 번
 const res=new Map(),paid=new Set(),put0=store.put;store.put=async(c,v,s)=>{const was=db.get(c)?.state.done,k=await put0(c,v,s);if(k&&s.done&&!was)for(const p of s.players)if(!res.has(p.tok))res.set(p.tok,{uid:p.uid,team:p.team,out:s.out,departed:!!p.departed});return k}
 const pay=(tok,uid)=>{const x=res.get(tok);if(!x||x.uid!==uid)return 'none';if(x.departed)return 'left';if(!/^[0-9]$/.test(String(x.out)))return 'void';if(paid.has(tok))return 'seen';paid.add(tok);return x.out===x.team?3:1}
 const play=async(C,m)=>{const k=[];for(let i=0;i<m;i++)k.push(await J(C,m,i));T+=CD+10;const p=pairs(st(C).tiles)[0];for(const t of p)await P({op:'tap',token:k[0],i:at(t),rev:0,id:t.id});return k}
 const run=async(k,ms,who=k)=>{for(let t=0;t<ms;t+=1000){T+=1000;for(const x of who)r=await P({op:'poll',token:x}).catch(e=>({e:e.message}))}}
 for(const m of [2,4]){const C='70'+m+'0R',k=await play(C,m);await run(k,114000)
  while(!st(C).done){T+=500;r=await P({op:'poll',token:k[0]})}
  const n0=await J(C,m,0);const v=db.get(C).ver
  for(let i=1;i<m;i++){r=await P({op:'poll',token:k[i]});ok(r.out===0&&r.team===i%2&&r.score.join()==='2,0'&&r.tiles.length===42&&!r.forfeited,m+'명: 0번이 바로 다시 대전 → '+i+'번도 결과를 받음');ok(pay(k[i],UU(i))===(i%2?1:3)&&pay(k[i],UU(i))==='seen',m+'명: '+i+'번 진주 한 번만')}
  ok(pay(k[0],UU(0))===3&&db.get(C).ver===v&&st(C).players.length===1,m+'명: 결과를 물어도 새 방은 바뀌지 않음(저장 0번)')
  r=await P({op:'tap',token:k[1],i:0,rev:0});ok(r.out===0&&st(C).players.length===1&&db.get(C).ver===v,'옛 번호표로 눌러도 새 방에 영향 없음')
  r=await P({op:'leave',token:k[1]});ok(st(C).players.length===1&&db.get(C).ver===v,'옛 번호표로 나가도 새 방에 영향 없음')
  // 새 경기가 시작된 뒤에도 받음
  for(let i=1;i<m;i++)await J(C,m,i);T+=CD+10;r=await P({op:'poll',token:k[m-1]});ok(r.out===0,'새 경기가 시작된 뒤에 물어도 옛 결과')
  r=await P({op:'poll',token:n0});ok(r.out===undefined&&r.score.join()==='0,0'&&r.tiles.filter(Boolean).length===42,'새 경기는 0:0, 42칸으로 정상')
  await P({op:'leave',token:n0});if(m===4){const s=st(C);ok(!s.done,'2:2는 한 명 나가도 계속')}
 }
 // 네 명이 거의 동시에 다시 대전: 같은 순간에 읽고 저장이 겹침
 {const C='7100S',k=await play(C,4);await run(k,114000);while(!st(C).done){T+=500;await P({op:'poll',token:k[0]})}
  const g=store.get;store.get=async c=>{const x=await g(c);await new Promise(z=>setTimeout(z,Math.random()*4));return x}
  const js=await Promise.all([0,1,2,3].map(async i=>{const tk=await J(C,4,i);const o=await P({op:'poll',token:k[i]});return [tk,o]}));store.get=g
  ok(st(C).players.length===4&&st(C).begin&&new Set(st(C).players.map(p=>p.uid)).size===4&&js.every(([,o])=>o.out===0),'네 명 동시 다시 대전 → 한 방에 네 명, 모두 옛 결과도 받음')
  ok(k.every((x,i)=>pay(x,UU(i))===(i%2?1:3)&&pay(x,UU(i))==='seen'),'네 명 모두 진주 한 번씩')}
 // 스스로 나감: 나간 사람이 바로 다시 들어와도 남은 사람은 이긴 결과
 {const C='7200T',k=await play(C,2);await P({op:'leave',token:k[1]});await J(C,2,1);r=await P({op:'poll',token:k[0]});ok(r.out===0&&r.departed[1]&&pay(k[0],UU(0))===3&&pay(k[1],UU(1))==='left','나간 사람이 바로 다시 들어와도 남은 사람은 승리와 진주, 나간 사람은 없음')}
 // 연결 끊김: 끊긴 사람이 돌아와 묻는 경우
 {const C='7300U',k=await play(C,2);await run(k,14000,[k[0]]);ok(r.out===0,'12초 넘게 끊김 → 남은 사람 승리');await J(C,2,0);r=await P({op:'poll',token:k[1]});ok(r.forfeited&&r.out===0&&pay(k[1],UU(1))==='left','끊긴 사람은 나간 것으로 결과를 받고 진주 없음')}
 // 둘 다 화면을 떠난 사이 시간이 끝나고 한 사람이 다시 들어옴: 결과 기록이 먼저 남음
 {const C='7400V',k=await play(C,2);await run(k,112000);{const s=st(C);T=s.end-3000}await P({op:'poll',token:k[0]});await P({op:'poll',token:k[1]});T+=5000
  ok(!st(C).done,'시간이 지났지만 아직 아무도 안 물음');await J(C,2,0);r=await P({op:'poll',token:k[1]});ok(r.out===0&&pay(k[1],UU(1))===1&&pay(k[0],UU(0))===3,'들어오는 순간 끝난 경기도 결과와 진주가 남음')}
 // 한 경기보다 더 옛날 번호표는 session (화면이 진주를 한 번 요청)
 {const C='7500W',k=await play(C,2);await P({op:'leave',token:k[1]});const a2=await J(C,2,0),b2=await J(C,2,1);T+=CD+10;await P({op:'leave',token:b2});await J(C,2,0);r=await P({op:'poll',token:k[0]}).catch(e=>({e:e.message}));ok(r.e==='session'&&pay(k[0],UU(0))===3,'두 경기 전 번호표 → session, 진주 기록은 그대로 남아 있음');ok(!st(C).prev.prev,'직전 경기 하나만 남김');ok(JSON.stringify(st(C).prev).length<2000,'남기는 크기 '+JSON.stringify(st(C).prev).length+'자')}
 // 다시 들어온 사람이 나가거나 끊기거나 10분 넘게 비운 뒤 누가 또 들어와도 직전 경기 결과가 남음 (2026-12-27 감사)
 for(const [C,how] of [['7600A','나감'],['7600B','끊김'],['7600C','10분 비움']]){const k=await play(C,2);await run(k,114000);while(!st(C).done){T+=500;await P({op:'poll',token:k[0]})}
  const again=await J(C,2,0);if(how==='나감')await P({op:'leave',token:again});else T+=how==='끊김'?13000:601000
  await J(C,2,2);r=await P({op:'poll',token:k[1]}).catch(e=>({e:e.message}));ok(r.out===0&&r.score.join()==='2,0'&&pay(k[1],UU(1))===1&&pay(k[1],UU(1))==='seen','다시 들어온 사람이 '+how+' → 다른 사람이 들어와도 직전 결과와 진주 한 번')
  ok(st(C).players.length===1&&st(C).players[0].uid===UU(2)&&!st(C).prev.prev,how+': 새 방에는 새로 온 사람만, 직전 경기는 하나만')}
 try{await P({op:'poll',token:'7500W.nope'});ok(0,'x')}catch(e){ok(e.message==='session','모르는 번호표는 session')}
 store.put=put0}
