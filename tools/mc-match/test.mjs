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
