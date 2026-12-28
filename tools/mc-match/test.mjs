// 시험: node tools/mc-match/test.mjs — 가짜 저장소로 1:1 대전 (서버에 아무것도 보내지 않음)
// 시계(T)를 직접 움직여 카운트다운·동시 누르기·마지막 두 칸·다시 대전까지 확인 (2026-12-22)
import {handle,route,CD,LEAD,LOAD} from './index.ts'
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
  const again=await J(C,2,0);if(how==='나감')await P({op:'leave',token:again});else T+=how==='끊김'?181000:601000
  await J(C,2,2);r=await P({op:'poll',token:k[1]}).catch(e=>({e:e.message}));ok(r.out===0&&r.score.join()==='2,0'&&pay(k[1],UU(1))===1&&pay(k[1],UU(1))==='seen','다시 들어온 사람이 '+how+' → 다른 사람이 들어와도 직전 결과와 진주 한 번')
  ok(st(C).players.length===1&&st(C).players[0].uid===UU(2)&&!st(C).prev.prev,how+': 새 방에는 새로 온 사람만, 직전 경기는 하나만')}
 try{await P({op:'poll',token:'7500W.nope'});ok(0,'x')}catch(e){ok(e.message==='session','모르는 번호표는 session')}
 store.put=put0}

// 10. 방 만들기·코드로 들어가기, 2:2 방장이 팀 바꾸고 시작 (2026-12-27 사용자)
{const u=async a=>a,N={w0:'고래',w1:'돌핀',w2:'만타',w3:'바다',w4:'거북'},s10={...store,nick:async id=>N[id]??''},P=(q,a='')=>handle(q,s10,u,a,T)
 const mk=(C,m,i,x={})=>P({op:'join',mode:m,make:1,v:2,id:'wwww0'+i,code:C,...x},'w'+i),en=(C,i)=>P({op:'join',enter:1,v:2,id:'wwww0'+i,code:C},'w'+i),er=p=>p.then(()=>'됨',e=>e.message),po=(k,x={})=>P({op:'poll',token:k,...x})
 ok(await er(en('8000A',1))==='none','없는 코드로 들어가기 → none')
 let k0=await mk('8000A',4,0);ok(k0.mode===4&&await er(mk('8000A',2,1))==='taken','방 만들기, 남이 쓰는 코드는 taken')
 let k1=await en('8000A',1);ok(k1.mode===4,'코드만 넣어도 2:2 방인 것을 앎')
 let k2=await en('8000A',2);r=await po(k1.token)
 ok(r.room.host===0&&r.room.me===1&&r.room.s.map(x=>x&&x.n).join()==='고래,돌핀,만타,'&&r.team===1,'자리마다 닉네임, 방장, 내 자리')
 r=await po(k1.token,{op:'swap',a:0,b:1});ok(r.room.s[0].n==='고래','방장이 아니면 못 바꿈')
 r=await po(k0.token,{op:'start'});ok(!r.started,'세 명이면 시작 안 됨')
 let k3=await en('8000A',3);r=await po(k0.token);ok(!r.started&&r.count===4,'네 명이 차도 저절로 시작하지 않음')
 ok(await er(en('8000A',4))==='full','다섯 번째는 full')
 r=await po(k1.token,{op:'start'});ok(!r.started,'방장이 아니면 시작 못 함')
 r=await po(k0.token,{op:'swap',a:0,b:1});ok(r.room.s.map(x=>x.n).join()==='돌핀,고래,만타,바다'&&r.room.host===1&&r.room.me===1&&r.team===1,'두 사람 자리 바꾸기, 방장 표시도 따라감')
 for(const x of [{a:0,b:0},{a:-1,b:1},{a:0,b:4},{a:'0',b:1},{}])await po(k0.token,{op:'swap',...x});ok(st('8000A').players.map(p=>p.slot).sort().join()==='0,1,2,3','잘못된 자리 번호는 무시')
 r=await po(k0.token,{op:'start'});ok(r.started&&r.elapsed===-CD&&r.room.me===1&&r.room.host===1&&r.room.s.map(x=>x.n).join()==='돌핀,고래,만타,바다'&&r.team===1&&r.seat===1,'방장이 시작 → 카운트다운에도 닉네임이 보이고, 바꾼 팀 그대로')
 for(const [k,tm] of [[k1,0],[k2,0],[k3,1]]){r=await po(k.token);ok(r.team===tm&&r.seat%2===tm,'팀 '+tm)}
 r=await po(k0.token,{op:'swap',a:0,b:1});ok(r.team===1&&st('8000A').players[1].uid==='w0','시작한 뒤에는 못 바꿈');ok(await er(en('8000A',4))==='full','시작한 방에는 못 들어감')
 // 다시 대전: 팀과 방장 그대로, 들어온 순서와 상관없음
 T+=CD+10;r=await po(k0.token);ok(r.room===undefined,'경기 중에는 닉네임을 보내지 않음');{const p=pairs(st('8000A').tiles)[0];for(const x of p)await P({op:'tap',token:k0.token,i:at(x),rev:0,id:x.id})}
 while(!st('8000A').done){T+=1000;for(const k of [k0,k1,k2,k3])r=await po(k.token)}
 ok(r.out===1,'파랑이 이김');ok(await er(en('8000A',4))==='none','끝난 방에는 코드로 못 들어감')
 const ag=i=>P({op:'join',mode:4,v:2,id:'wwww0'+i,code:'8000A'},'w'+i)
 k3=await ag(3);r=await po(k3.token);ok(r.room.host===3&&r.room.me===3,'먼저 온 사람이 잠깐 방장');k1=await ag(1);k2=await ag(2);k0=await ag(0);r=await po(k0.token)
 ok(r.room.s.map(x=>x.n).join()==='돌핀,고래,만타,바다'&&r.room.host===1&&!r.started,'다시 대전 → 팀 그대로, 원래 방장이 오면 방장도 그대로')
 ok(st('8000A').prev.players.every(p=>p.n===''),'끝난 경기에는 닉네임을 남기지 않음')
 // 방장이 나감 → 먼저 들어온 사람이 방장, 자리는 그대로
 await po(k0.token,{op:'leave'});r=await po(k3.token);ok(r.room.host===3&&r.room.s[1]===null&&r.room.s[0].n==='돌핀','방장이 나가면 먼저 온 사람이 방장, 자리는 그대로')
 let k4=await en('8000A',4);r=await po(k4.token);ok(r.room.me===1&&r.room.host===3,'새로 온 사람은 빈자리로')
 // 자리 비움: 시작 못 함, 돌아오면 됨. 초대하러 다녀와도 자리 남음
 T+=20000;for(const k of [k1,k2,k3])await po(k.token);r=await po(k3.token);ok(r.room.s[1].away&&!r.room.s[0].away,'20초 소식 없음 → 자리 비움 표시')
 r=await po(k3.token,{op:'start'});ok(!r.started,'자리를 비운 사람이 있으면 시작 안 됨')
 k0=await en('8000A',0);ok(st('8000A').players.length===4&&!st('8000A').players.some(p=>p.uid==='w4'),'자리를 비운 사람 대신 새로 들어올 수 있음')
 r=await po(k0.token);ok(r.room.host===1,'원래 방장이 돌아오면 다시 방장');r=await po(k0.token,{op:'start'});ok(r.started,'모두 있으면 시작')
 // 1:1: 방장이 카톡에 40초 다녀옴 → 자리 남음, 돌아오면 시작
 {const a=await mk('8100B',2,0);T+=40000;const b=await en('8100B',1);r=await po(b.token);ok(!r.started&&r.room.s[0].away,'1:1 방장이 자리 비움 → 아직 시작 안 함');r=await po(a.token);ok(r.started&&r.elapsed===-CD,'방장이 돌아오면 바로 시작')
  const c=await mk('8101B',2,0);T+=181000;ok(await er(en('8101B',1))==='none','3분 넘게 비우면 방이 닫힘');ok(await er(po(c.token))==='expired','돌아온 방장에게는 expired')}
 // 같은 사람이 다시 들어옴: 자리와 방장 그대로
 {const a=await mk('8200C',4,0);await en('8200C',1);await po(a.token,{op:'swap',a:0,b:3});const a2=await en('8200C',0);r=await po(a2.token);ok(r.room.me===3&&r.room.host===3&&r.count===2,'새로 고쳐 다시 들어와도 자리와 방장 그대로');ok(await er(po(a.token))==='session','옛 번호표는 못 씀')}
 // 옛 화면(V192): 방장이 옛 화면이면 네 명이 차면 저절로 시작, 섞여도 됨
 {const old=(C,i)=>P({op:'join',mode:4,id:'wwww0'+i,code:C},'w'+i);for(let i=0;i<4;i++)k0=await old('8300D',i);r=await po(k0.token);ok(r.started&&r.seat===3&&r.team===1,'옛 화면 네 명 → 전처럼 저절로 시작')
  await mk('8301D',4,0);for(let i=1;i<4;i++)k0=await old('8301D',i);r=await po(k0.token);ok(!r.started&&r.count===4,'새 화면 방장 + 옛 화면 → 방장이 시작할 때까지 기다림')
  await old('8302D',0);for(let i=1;i<4;i++)k0=await en('8302D',i);r=await po(k0.token);ok(r.started,'옛 화면 방장 + 새 화면 → 저절로 시작')
  const x=await old('8303D',0);ok(await er(P({op:'join',mode:2,id:'wwww01',code:'8303D'},'w1'))==='full','옛 화면이 1:1·2:2를 다르게 고르면 전처럼 full')}
 // 네 명 동시 들어오기, 시작 두 번, 닉네임을 못 읽을 때
 {const g=store.get,slow=async c=>{const x=await g(c);await new Promise(z=>setTimeout(z,Math.random()*4));return x};const a=await mk('8400E',4,0);s10.get=slow;await Promise.all([1,2,3].map(i=>en('8400E',i)));ok(st('8400E').players.length===4&&new Set(st('8400E').players.map(p=>p.slot)).size===4,'세 명이 동시에 들어와도 자리가 겹치지 않음')
  await Promise.all([po(a.token,{op:'start'}),po(a.token,{op:'swap',a:0,b:1}),po(a.token,{op:'start'})]);s10.get=g;const q=st('8400E');ok(q.begin===T+CD&&q.players.every((p,i)=>p.slot===i&&p.team===i%2),'시작과 바꾸기가 겹쳐도 자리와 팀이 맞음')
  s10.nick=async()=>{throw Error('db')};const b=await mk('8401E',2,0);r=await po(b.token);ok(r.room.s[0].n==='','닉네임을 못 읽어도 들어감')}}

// 11. 서버를 V192에서 바꾸는 순간 남아 있던 방 (2026-12-27 비서): 자리·방장이 없는 옛 방도 팀이 맞음
{const u=async a=>a,P=(q,a='')=>handle(q,store,u,a,T),J=(C,m,i,x={})=>P({op:'join',mode:m,id:'oooo0'+i,code:C,...x},'o'+i),po=(k,x={})=>P({op:'poll',token:k,...x})
 const teams=C=>st(C).players.map(p=>p.team).join(''),slots=C=>st(C).players.map(p=>p.slot).join('')
 const old=C=>{const s=st(C);delete s.host;for(const p of s.players){delete p.slot;delete p.v;delete p.n}s.players.forEach((p,i)=>p.team=i%2);if(s.prev){delete s.prev.host;for(const p of s.prev.players){delete p.slot;delete p.v}}} // V192가 저장한 모양
 for(const via of ['join','poll'])for(const x of [{},{enter:1,v:2}]){const C='9'+(via==='join'?'0':'1')+(x.v?'01':'00')+'A',a=await J(C,2,0);old(C);if(via==='poll'){r=await po(a.token);ok(r.room.host===0&&r.room.me===0,'옛 1:1 방: 먼저 말을 걸어도 자리와 방장이 채워짐')}
  const b=await J(C,2,1,x);r=await po(b.token);ok(teams(C)==='01'&&slots(C)==='01'&&r.started&&r.team===1&&st(C).host===a.token,'옛 1:1 방 '+via+(x.v?' 새 화면':'')+' → 팀 0·1, 방장 있음')}
 for(let n=1;n<4;n++){const C='920'+n+'A',k=[];for(let i=0;i<n;i++)k.push(await J(C,4,i));old(C);for(let i=n;i<4;i++)k.push(await J(C,4,i,{enter:1,v:2}));r=await po(k[0].token);ok(teams(C)==='0101'&&r.started&&st(C).host===k[0].token,'옛 2:2 방에 '+n+'명 있을 때 바뀜 → 두 명씩, 전처럼 저절로 시작')}
 {const C='9300A',k=[];for(let i=0;i<3;i++)k.push(await J(C,4,i));old(C);await po(k[0].token,{op:'leave'});ok(teams(C)==='10'&&slots(C)==='12'&&st(C).host===k[1].token,'옛 2:2 방에서 먼저 나가기 → 남은 사람 자리 그대로, 다음 사람이 방장');await J(C,4,3);await J(C,4,0);ok(teams(C)==='0101'&&!!st(C).begin,'빈자리가 채워지면 두 명씩 시작')}
 // 경기 중(카운트다운·시작 뒤)인 옛 방: 팀·점수·고른 칸 그대로 이어서
 for(const m of [2,4])for(const w of [0,CD+500]){const C='94'+m+(w?1:0)+'A',k=[];for(let i=0;i<m;i++)k.push(await J(C,m,i));old(C);T+=w;if(w){const [x,y]=pairs(st(C).tiles)[0];await po(k[1].token,{op:'tap',i:at(x),rev:0,id:x.id});old(C);await po(k[1].token,{op:'tap',i:at(y),rev:0,id:y.id})}
  const res=[];for(const x of k)res.push(await po(x.token));ok(res.every((x,i)=>x.seat===i&&x.team===i%2&&x.started)&&(!w||res[0].score.join()==='0,2'),'경기 중인 옛 '+(m/2)+':'+(m/2)+' 방'+(w?'':' (카운트다운)')+' → 팀·점수 그대로')}
 // 끝난 옛 방: 다시 대전해도 팀 그대로
 {const C='9500A',k=[];for(let i=0;i<2;i++)k.push(await J(C,2,i));T+=CD;await po(k[0].token,{op:'leave'});old(C);const b=await J(C,2,1,{v:2});r=await po(b.token);ok(r.team===1&&r.room.me===1,'끝난 옛 방에서 다시 대전 → 팀 그대로');await J(C,2,0,{v:2});ok(teams(C)==='01','둘 다 오면 팀 0·1')}
 // 옛 서버로 되돌렸다가 다시 새 서버: 번호가 섞여 있어도 맞음
 {const C='9600A',k=[];for(let i=0;i<3;i++)k.push(await J(C,4,i,{v:2}));const s=st(C);delete s.players[1].slot;s.players[0].slot=3;s.players.forEach((p,i)=>p.team=i%2);await po(k[0].token);ok(new Set(st(C).players.map(p=>p.slot)).size===3&&st(C).players.every(p=>p.team===p.slot%2),'자리 번호가 섞인 방 → 겹치지 않고 팀과 맞음')}}

// 1:1 준비 (2026-12-27): 새 화면(rd:1)은 둘 다 준비 + 그림 다 받음 뒤에만 시작. 옛 화면과 만나도 갇히지 않음
{const J=async(w,c,x={})=>(await H({op:'join',mode:2,v:2,rd:1,id:w==='A'?'aaaaaa':'bbbbbb',code:c,...x},'Bearer '+w)).token,LD=new Set(),ld=(t,x)=>{if(x.ld)LD.add(t);return LD.has(t)?{ld:1}:{}},GN={},see=t=>r=>{if(r.g!==undefined)GN[t]=r.g;return r},P=(t,x={})=>H({op:'poll',token:t,g:GN[t],...x,...ld(t,x)}).then(see(t)),RD=async(t,on=1,x={})=>{if(!('g' in x))await P(t);return H({op:'ready',token:t,on,g:GN[t],...x,...ld(t,x)}).then(see(t))}   // 화면은 그림을 다 받은 뒤 START까지 말할 때마다 ld를 붙임
 const RUN=async(c,ms,...k)=>{const B=st(c).begin;while(T<B-600){T+=1000;for(const t of k)await P(t)}T=B+ms;for(const t of k)await P(t)}   // 화면처럼 START까지 계속 물음
 let C='7001A',x=await J('A',C);r=await RD(x);ok(!r.room.s[0].ok,'혼자 있을 때는 준비가 눌리지 않음')
 let y=await J('B',C);T+=30000;await P(x);r=await P(y);ok(!r.started&&r.room.rd===1&&!r.room.s[0].ok&&!r.room.s[1].ok,'둘이 모여도 준비 전에는 시작하지 않음 (30초)')
 await RD(x);r=await P(y,{ld:1});ok(!r.started&&r.room.s[0].ok&&!r.room.s[1].ok,'누가 준비했는지 상대에게 보임')
 await RD(x,0);r=await RD(y);ok(!r.started&&!r.room.s[0].ok&&r.room.s[1].ok,'준비 취소하면 시작하지 않음')
 r=await RD(x);ok(!r.started&&!st(C).begin,'둘 다 준비해도 한쪽 그림이 덜 왔으면 시작하지 않음')
 T+=700;r=await P(x,{ld:1});ok(r.started&&r.elapsed===-(CD+LEAD)&&r.at===T+CD+LEAD&&r.t===T,'그림까지 다 받으면 시작 시각이 정해짐 ('+(CD+LEAD)/1000+'초 뒤)')
 T+=1000;r=await P(y);ok(r.elapsed<=-CD,'1초 늦게 안 사람도 3부터 봄');ok(!r.pre&&!r.tiles.length,'판은 아직 안 보냄')
 T=st(C).begin-2000;r=await P(y);ok(r.pre.filter(Boolean).length===42&&!r.tiles.length,'시작 2초 전: 판을 미리 줌')
 {const q=pairs(st(C).tiles)[0];r=await H({op:'tap',token:y,i:at(q[0]),rev:0,id:q[0].id});ok(r.locks[1][0]===-1,'미리 받은 판을 눌러도 START 전에는 무시')}
 // START 전에 나가면 진 것이 아님
 const seed=st(C).seed;await H({op:'leave',token:y});r=await P(x);ok(!r.started&&r.out===undefined&&r.count===1&&!st(C).done&&st(C).seed!==seed&&!r.room.s[0].ok,'카운트다운 중 나감 → 패배 없음, 남은 사람은 새 판으로 다시 기다림')
 y=await J('B',C);await P(y,{ld:1});await RD(x);r=await RD(y);ok(r.started&&r.score.join()==='0,0','다시 들어와 준비하면 시작')
 await RUN(C,10,x,y);await H({op:'leave',token:y});r=await P(x);ok(r.out===0,'START 뒤에 나가면 전처럼 짐')
 // 다시 대전도 준비부터
 x=await J('A',C);y=await J('B',C);await P(x,{ld:1});r=await P(y,{ld:1});ok(!r.started&&r.count===2,'다시 대전도 준비를 눌러야 시작');await RD(x);r=await RD(y);ok(r.started,'다시 대전 시작')
 // 그림을 못 받음
 C='7002A';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await RD(x);await RD(y);for(let i=0;i<4;i++){T+=5100;await P(x);r=await P(y)}
 ok(!r.started&&r.room.late===1&&!r.room.s.some(p=>p.ok),LOAD/1000+'초 안에 그림을 못 받으면 준비가 풀리고 알려 줌');await P(y,{ld:1});await RD(x);r=await RD(y);ok(r.started&&!r.room.late,'그 뒤 다시 준비하면 시작')
 // 둘 다 준비한 뒤 한 사람이 새로 고침 → 예전 준비가 남지 않고 20초 시계도 새로 (2026-12-28 1차 감사)
 C='7008A';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await RD(x);await RD(y);T+=5000;await P(x);y=await J('B',C);r=await P(x);ok(!st(C).go&&!r.room.s.some(p=>p.ok),'다시 들어오면 둘 다 준비 전');for(let i=0;i<3;i++){T+=5100;await P(x);await P(y)}await RD(x);T+=300;r=await RD(y);ok(!r.room.late&&r.room.s.every(p=>p.ok),'20초가 지나 눌러도 준비가 풀리지 않음');r=await P(y,{ld:1});ok(r.started,'그림을 다 받으면 시작')
 // 자리를 비움
 C='7003A';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await P(y,{ld:1});await RD(x);T+=9000;r=await RD(y);ok(!r.started&&r.room.s[0].away,'준비한 사람이 화면을 떠나 있으면 시작하지 않음');r=await P(x);ok(r.started,'돌아오면 시작')
 // 옛 화면과 새 화면
 for(const [o,n] of [['A','B'],['B','A']]){C='71'+o+'0A';T+=1000;const old=(await H({op:'join',mode:2,v:2,id:'aaaaaa',code:C},'Bearer '+o)).token,nw=await J(n,C);r=await P(old);ok(!r.started&&r.count===2,'옛 화면('+o+')과 새 화면: 새 화면이 준비하기 전에는 기다림');await P(nw,{ld:1});r=await RD(nw);ok(r.started,'새 화면만 준비하면 시작');await H({op:'leave',token:old});r=await P(nw);ok(r.out===nw_team(C,nw),'옛 화면이 카운트다운 중 나가면 전처럼 끝남')}
 function nw_team(c,t){return st(c).players.find(p=>p.tok===t).team}
 C='7005A';const o1=(await H({op:'join',mode:2,v:2,id:'aaaaaa',code:C},'Bearer A')).token;await H({op:'join',mode:2,id:'bbbbbb',code:C},'Bearer B');r=await P(o1);ok(r.started&&r.elapsed===-CD,'옛 화면끼리는 전과 똑같이 바로 5초')

 // 2차 감사 (2026-12-28): 시작 시각을 정할 때 소식이 5.1~6초 지난 사람
 for(const gap of [5100,5900]){C='7'+gap+'B';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await P(y,{ld:1});await RD(x);T+=gap;r=await RD(y);ok(r.started,gap+'ms 지난 사람이 있어도 시작 시각은 정해짐');const sd=st(C).seed;let left=null
  for(let i=0;i<20&&!left;i++){T+=500;r=await P(y);if(!r.started||r.out!==undefined)left={t:st(C).begin||T,r}}
  ok(left&&!left.r.started&&left.r.out===undefined&&!st(C).done&&st(C).players.length===2&&st(C).seed!==sd&&r.room.late===1&&!r.room.s.some(p=>p.ok),'START 전에 소식이 없으면 지는 대신 시작을 물림 (자리 그대로, 새 판, 준비부터)')
  await P(x);await RD(x);r=await RD(y);ok(r.started&&!r.room.late,'돌아와서 다시 준비하면 시작')}
 // 소식이 6초 가까이 없다가 카운트다운 중에 돌아오면 그대로 시작
 C='7201B';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await P(y,{ld:1});await RD(x);T+=5900;await RD(y);for(let i=0;i<9;i++){T+=500;await P(y)}r=await P(x);ok(r.started&&r.out===undefined,'카운트다운 중에 돌아오면 그대로');while(T<st(C).begin+100){T+=500;await P(x);r=await P(y)}ok(r.started&&r.out===undefined&&r.elapsed>=0,'START까지 이어짐')
 T+=11000;r=await P(y);ok(r.out===undefined,'START 뒤 11초 끊김은 아직');T+=1600;r=await P(y);ok(r.out!==undefined,'START 뒤 12초 넘게 끊기면 전처럼 짐')
 // 나간다는 소식(START 전에 닿음)보다 START 직후의 누르기가 먼저 저장된 경우: 새 판은 0부터
 C='7202B';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await P(y,{ld:1});await RD(x);await RD(y);{const B0=st(C).begin;await RUN(C,20,x,y);const q=pairs(st(C).tiles)[0];const u=await H({op:'tap',token:x,i:at(q[0]),rev:st(C).rev,id:q[0].id});await H({op:'tap',token:x,i:at(q[1]),rev:u.rev,id:q[1].id});ok(st(C).score.join()!=='0,0','A가 START 직후 한 쌍을 맞춤');const rv=st(C).rev
  T=B0-5;await H({op:'leave',token:y});T=B0+40;const s=st(C);ok(!s.begin&&s.score.join()==='0,0'&&!s.hits.length&&s.first==='expired'&&s.players.length===1&&s.players[0].lock===-1&&!s.players[0].until&&s.rev>rv,'시작을 물리면 점수·맞춘 기록·고른 칸이 모두 처음부터')
  y=await J('B',C);await P(y,{ld:1});await RD(x);await RD(y);await RUN(C,10,x,y);r=await P(x);ok(r.started&&r.score.join()==='0,0'&&r.tiles.filter(Boolean).length===42,'새 판은 0점, 42칸');const n=pairs(st(C).tiles)[0];r=await H({op:'tap',token:x,i:at(n[0]),rev:rv,id:n[0].id});ok(r.locks[0][0]===-1,'앞 판에서 늦게 온 누르기는 안 받음')}
 // 그림을 받는 중에 같은 번호표로 새로 고침: 다시 다 받을 때까지 기다림
 C='7203B';x=await J('A',C);y=await J('B',C);await P(x,{ld:1});await P(y,{ld:1});await RD(x);await H({op:'poll',token:x});r=await RD(y);ok(!r.started,'새로 고친 휴대폰이 그림을 다시 받기 전에는 시작하지 않음');r=await P(x);ok(r.started,'다 받으면 시작')
 // 옛 화면이 섞인 1:1과 2:2: 물리지 못하는 대신 START 전에는 끊김으로 지지 않음
 {C='7204B';const o=(await H({op:'join',mode:2,v:2,id:'aaaaaa',code:C},'Bearer A')).token;y=await J('B',C);await P(y,{ld:1});await P(o);T+=5900;r=await RD(y);ok(r.started,'옛 화면이 5.9초 지났어도 시작');while(T<st(C).begin-400){T+=500;r=await P(y);if(r.out!==undefined)break}ok(r.out===undefined,'옛 화면이 섞여도 START 전에는 끊김으로 끝나지 않음')}
 // 2차 감사 다시 (2026-12-28): 물리는 시간대에 아무도 묻지 않고 START가 지나감 → START 뒤 첫 말에서 한 번만 물림
 const PAIR=async c=>{x=await J('A',c);y=await J('B',c);await P(x,{ld:1});await P(y,{ld:1});await RD(x);await RD(y);return st(c).begin}
 for(const [who,ms] of [['남은 사람',200],['끊겼던 사람',5000]]){C='73'+(ms/200)+'C';const B0=await PAIR(C);T=B0-5000;if(ms===200)await P(y);T=B0+ms;r=await P(ms===200?y:x);ok(!r.started&&r.out===undefined&&r.room.late===1&&r.count===2&&!st(C).done,'START 전에 끊긴 채 지나감 → '+who+'이 먼저 말하면 바로 물림');await P(x);await P(y);await RD(x);r=await RD(y);ok(r.started,'다시 준비하면 시작')}
 C='7302C';{const B0=await PAIR(C);await RUN(C,20,y,x);T=B0+100;for(let i=0;i<14;i++){T+=1000;r=await P(y)}ok(r.out===1,'START 뒤에 끊으면 무르지 못하고 짐');ok((await P(x)).out===1,'돌아와도 그대로')}
 C='7303C';{const B0=await PAIR(C);while(T<B0-600){T+=1000;await P(x);await P(y)}T=B0+20;for(let i=0;i<14;i++){T+=1000;r=await P(y)}ok(r.out===1,'START 순간에 일부러 끊어도 짐')}
 C='7307C';{const B0=await PAIR(C);T=B0-4100;await P(x);await P(y);T=B0-3000;await P(x);T=B0+50;r=await P(y);ok(!r.started,'START 4.1초 전이 마지막 말이면 물림');await P(x);await RD(x);await RD(y);const B1=st(C).begin;T=B1-4100;await P(x);await P(y);T=B1-3500;await P(x);await P(y);T=B1+50;r=await P(y);ok(r.started&&r.out===undefined,'START 3.5초 전에 말이 닿았으면 안 물림')}
 // 앞 판에서 늦게 닿은 준비·나가기
 C='7304C';{await PAIR(C);const g=GN[x];while(st(C).begin){T+=500;await P(y)}await H({op:'ready',token:x,on:1,g});await H({op:'ready',token:y,on:1,g});ok(!st(C).players.some(p=>p.ok),'앞 판의 늦은 준비는 새 판의 준비가 아님');await H({op:'ready',token:x,on:1});ok(!st(C).players.some(p=>p.ok),'준비 번호가 없는 준비도 안 받음')
  await P(x);await RD(x);await RD(y);await RUN(C,500,x,y);await H({op:'leave',token:x,g});r=await P(y);ok(r.started&&r.out===undefined,'앞 판의 늦은 나가기로 새 경기에서 지지 않음');await H({op:'leave',token:x,g:GN[x]});r=await P(y);ok(r.out===1,'지금 판의 나가기는 전처럼 짐')}
 C='7305C';{await PAIR(C);const g=GN[x];while(st(C).begin){T+=500;await P(y)}await H({op:'leave',token:x,g});r=await P(y);ok(r.count===1&&!r.started,'기다리는 중에 닿은 나가기는 자리를 비움')}
 // 새로 고친 뒤 앞 화면(w가 작은 것)의 늦은 '그림 다 받음'
 C='7306C';x=await J('A',C);y=await J('B',C);await H({op:'poll',token:x,w:1,ld:1});await RD(x,1,{w:1,g:st(C).g});await H({op:'poll',token:x,w:2});await H({op:'poll',token:x,w:1,ld:1});ok(!st(C).players[0].ld,'앞 화면의 늦은 ld는 안 받음');await RD(y);await H({op:'poll',token:y,ld:1});ok(!st(C).begin,'새 화면이 그림을 받기 전에는 시작하지 않음');await H({op:'poll',token:x,w:2,ld:1});ok(!!st(C).begin,'다 받으면 시작')
 // 2026-12-28 대전 다섯 가지 (트리플매치는 tools/triple/tests/triple_match.test.js)
 // 저장이 겹쳐 다시 하는 사이 뒤의 말이 먼저 저장됨: 접속 시각이 과거로 돌아가지 않고 멀쩡한 판을 물리지 않음
 const seenOf=(c,t)=>st(c).players.find(p=>p.tok===t).seen,LEAVE=(t,w)=>H({op:'leave',token:t,g:GN[t],w})
 C='7401D';{const B0=await PAIR(C),g0=store.get,old=B0-6700;T=old;let hook=async()=>{while(T<old+5000){T+=500;await P(x);await P(y)}}
  store.get=async c=>{const row=await g0(c);if(hook){const h=hook;hook=null;await h()}return row};const q=pairs(st(C).tiles)[0];await handle({op:'tap',token:x,i:at(q[0]),rev:0,id:q[0].id},store,user,'',old);store.get=g0
  ok(seenOf(C,x)>=old+5000-2000,'다시 저장해도 접속 시각이 뒤로 가지 않음');while(T<B0-400){T+=500;await P(y)}T=B0+100;r=await P(y);ok(r.started&&r.out===undefined&&st(C).begin===B0,'멀쩡한 판을 물리지 않음')
  await P(x);const keep=seenOf(C,x);await handle({op:'tap',token:x,i:0,rev:0,id:'000'},store,user,'',B0-3000);ok(seenOf(C,x)>=keep,'늦게 처리된 옛 말도 접속 시각을 되돌리지 않음')}
 // 시간 안에 닿은 누르기는 상대의 저장과 겹쳐 다시 해도 닿은 시각으로 셈
 C='7402D';{await PAIR(C);await RUN(C,500,x,y);while(T<st(C).end-1000){T+=1000;await P(x);await P(y)}T=st(C).end-20;const q=pairs(st(C).tiles)[0],u=await H({op:'tap',token:x,i:at(q[0]),rev:st(C).rev,id:q[0].id}),g0=store.get;let n=0;store.get=async c=>{const row=await g0(c);if(!n++)await handle({op:'tap',token:y,i:99,rev:0},store,user,'',T);return row}
  await H({op:'tap',token:x,i:at(q[1]),rev:u.rev,id:q[1].id});store.get=g0;ok(n===3&&st(C).score.join()==='2,0','끝나기 직전에 닿은 누르기는 다시 저장해도 셈')}
 // 앞 화면(w가 작은 것)의 늦은 나가기
 C='7403D';{const B0=await PAIR(C);await H({op:'poll',token:x,w:1});T+=500;await H({op:'poll',token:x,w:2});await LEAVE(x,1);ok(st(C).begin===B0&&st(C).players.length===2,'카운트다운 중 앞 화면의 늦은 나가기로 시작을 물리지 않음');while(T<B0+500){T+=500;await H({op:'poll',token:x,w:2});await P(y)}
  await LEAVE(x,1);r=await P(y);ok(r.started&&r.out===undefined,'START 뒤 앞 화면의 늦은 나가기로 지지 않음');await LEAVE(x,2);r=await P(y);ok(r.out===1,'지금 화면의 나가기는 전처럼 짐')}
 C='7404D';{const B0=await PAIR(C);await H({op:'poll',token:x,w:2});while(T<B0+500){T+=500;await H({op:'poll',token:x,w:2});await P(y)}await LEAVE(x,1);for(let i=0;i<14;i++){T+=1000;r=await P(y)}ok(r.out===1,'앞 화면의 나가기 뒤 정말 떠났으면 끊김으로 짐')}
 C='7405D';x=await J('A',C);await H({op:'poll',token:x,w:2});await LEAVE(x,1);ok(st(C).players.length===1,'기다리는 중에도 새 화면의 자리는 그대로')
 // 앞 판(g가 옛것)의 늦은 '그림 다 받음'
 C='7406D';x=await J('A',C);y=await J('B',C);{const g=st(C).g;await P(x,{ld:0});await H({op:'leave',token:y});y=await J('B',C);await P(x);await P(y,{ld:1});await RD(x);await RD(y);await P(y,{ld:1});await H({op:'poll',token:x,g,ld:1});ok(!st(C).begin,'앞 판의 늦은 ld로 시작하지 않음');r=await P(x,{ld:1});ok(r.started,'지금 판의 ld로 시작')}
 // 화면 번호: 저장이 지워지거나 막혀도 앞 화면보다 큼 (tools/build_marine.py 51과 같은 식)
 {const src=(await import('node:fs')).readFileSync(new URL('../build_marine.py',import.meta.url),'utf8').match(/const WN=(\(\(\)=>\{let n=Date\.now\(\).*?\}\)\(\))\\n/)[1],W=ss=>Function('sessionStorage','return '+src.replace('!||','||'))(ss),m=new Map(),S={getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v)},w1=W(S),w2=W(S);m.clear();await new Promise(k=>setTimeout(k,3));const w3=W(S);await new Promise(k=>setTimeout(k,3));const w4=W({getItem(){throw 1},setItem(){throw 1}});ok(w2>w1&&w3>w2&&w4>w3&&[w1,w4].every(Number.isInteger),'화면 번호는 저장이 지워지거나 막혀도 커짐')
  m.set('mc:w',String(Date.now()+9e6));ok(W(S)>Date.now()+9e6-1000,'휴대폰 시계가 뒤로 가도 앞 번호보다 큼')}
}
console.log('끝')

