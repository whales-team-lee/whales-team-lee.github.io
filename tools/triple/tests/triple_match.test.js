import test from 'node:test'
import assert from 'node:assert/strict'
import {handle,boardOf,side,tapTile,STAGES,CD,LIMIT,LOCK,GRACE,PACE,HOLD,LEAD,LOAD} from '../src/tmMatch.mjs'
import E from '../src/tmEngine.mjs'
const T0=1766700000000
function world(){
 const db=new Map(),res=new Map(),w={t:T0,calls:0,gets:0,db,res}   // res = tm_results: docs/supabase_tm.sql tm_room_done과 같게 (처음 끝날 때만 줄을 만들고 그 뒤에는 묶음 수만)
 const done=(o,s)=>{if(!s.done)return;for(const p of s.players){if(!o.done)res.set(p.tok,{uid:p.uid,team:p.team,out:s.out,departed:!!p.departed,quit:!!s.quit,triples:p.s.triples,paid:false});else if(s.quit){const x=res.get(p.tok);if(x&&!x.paid&&x.triples<p.s.triples)x.triples=p.s.triples}}}
 w.stat={today:{},wins:{},losses:{}}
 // docs/supabase_tm.sql tm_battle_pay와 같게: 처음 정한 결과(result)를 남기고 다시 물으면 그대로
 w.ask=tok=>{const x=res.get(tok);if(!x)return {e:'none'};if(x.paid)return x.result;if(x.departed)return {e:'left'};if(x.out==='expired')return {e:'void'};const u=x.uid,q=w.stat,win=x.out===x.team,zero=win&&x.quit&&x.triples<1,pay=zero?0:win?3:1,p=Math.max(0,Math.min(pay,20-(q.today[u]||0)));q.today[u]=(q.today[u]||0)+p;const k=win?'wins':'losses';q[k][u]=(q[k][u]||0)+1;x.paid=true;return x.result={ok:true,win,p,capped:p<pay,why:zero?'zero':null}}
 w.pay=tok=>{const again=res.get(tok)?.paid,r=w.ask(tok);return r.e||(again?'seen':r.p)}   // 처음이면 개수, 다시 물은 것이면 'seen'
 const store={async get(c){w.gets++;const r=db.get(c);return r?structuredClone(r):null},async put(c,v,s){const r=db.get(c);if(v===null?!!r:!r||r.ver!==v)return false;if(r)done(r.state,s);db.set(c,{ver:(v||0)+1,state:structuredClone(s)});return true}}
 const user=async a=>({A:'uidA',B:'uidB',C:'uidC'})[a]||null
 w.H=(q,a='')=>{w.calls++;return handle(q,store,user,a,w.t)}
 w.join=(a,code='1234X')=>w.H({op:'join',id:'aaaaaa',code},a).then(r=>r.token)
 w.g={};const see=t=>r=>{if(r.g!==undefined)w.g[t]=r.g;return r};w.see=see;w.sync=(token,from=0,picks=[],x={})=>w.H({op:'sync',token,from,picks,g:w.g[token],...x}).then(see(token));w.st=()=>db.get('1234X').state
 return w
}
const sol=seed=>E.build(STAGES[seed%STAGES.length]).solution
const pair=async w=>{const a=await w.join('A'),b=await w.join('B');const seed=w.st().seed;w.t+=CD;return {a,b,seed,s:sol(seed)}}
test('대전: 비회원·셋째 사람·이상한 코드는 못 들어감',async()=>{const w=world();await assert.rejects(w.join('x'),/login/);await assert.rejects(w.join('A','!!'),/code/);await w.join('A');await w.join('B');await assert.rejects(w.join('C'),/full/)})
test('대전: 기다림 → 둘 다 오면 5초 카운트다운, 그동안 누르기 무시',async()=>{const w=world(),a=await w.join('A');let r=await w.sync(a);assert.equal(r.started,false);assert.equal(r.seed,-1);const b=await w.join('B');r=await w.sync(a,0,[sol(w.st().seed)[0]]);assert.equal(r.elapsed,-CD);assert.equal(r.n,0);assert.equal((await w.sync(b)).seat,1)})
test('대전: 먼저 다 비우면 바로 승리, 상대도 졌다고 받음',async()=>{const w=world(),{a,b,s}=await pair(w);let n=0,r;for(let i=0;i<40&&n<s.length;i++){w.t+=2500;await w.sync(b);r=await w.sync(a,n,s.slice(n,n+9));n=r.n}assert.equal(r.out,0);assert.equal(r.me.triples,s.length/3);assert.equal((await w.sync(b)).out,0)})
test('대전: 시간이 끝나면 많이 모은 사람 승, 끝나기 직전에 보낸 것도 셈',async()=>{const w=world(),{a,b,s}=await pair(w);const go=async ms=>{for(let i=0;i<ms/2500;i++){w.t+=2500;await w.sync(a,99);await w.sync(b,99)}};w.t+=5000;await w.sync(a,0,s.slice(0,3));await w.sync(b,0,[]);await go(LIMIT-7500);w.t=w.st().end+800;let r=await w.sync(b,0,s.slice(0,12));assert.equal(r.out,undefined);assert.equal(r.left,0);assert.ok(r.me.triples>1);w.t+=GRACE;r=await w.sync(a);assert.equal(r.out,1)})
test('대전: 동점이면 먼저 앞선 사람, 0:0이면 무효',async()=>{let w=world(),{a,b,s}=await pair(w);w.t+=4000;const k=E.build(STAGES[w.st().seed%STAGES.length]);const first=()=>{const c={},b0=k.tiles;for(let i=0;i<s.length;i++){const t=b0.find(u=>u.id===s[i]);c[t.k]=(c[t.k]||0)+1;if(c[t.k]===3)return i+1}},m=first();await w.sync(b,0,s.slice(0,m));w.t+=1000;await w.sync(a,0,s.slice(0,m));for(let i=0;i<48;i++){w.t+=2500;await w.sync(a,99);await w.sync(b,99)}w.t+=2000;assert.equal((await w.sync(a)).out,1);w=world();({a,b}=await pair(w));for(let i=0;i<50;i++){w.t+=2500;await w.sync(a);await w.sync(b)}assert.equal((await w.sync(a)).out,'expired')})
test('대전: 나가기·연결 끊김(15초)은 상대 승리, 시작 전에 나가면 자리만 빠짐',async()=>{let w=world(),{a,b}=await pair(w);await w.H({op:'leave',token:a});let r=await w.sync(b);assert.equal(r.out,1);assert.equal(r.foe.gone,true);assert.equal((await w.sync(a)).forfeited,true);w=world();({a,b}=await pair(w));w.t+=8000;await w.sync(b);assert.equal(w.st().done,undefined);w.t+=8000;assert.equal((await w.sync(b)).out,1);w=world();a=await w.join('A');await w.H({op:'leave',token:a});assert.equal(w.st().players.length,0);b=await w.join('B');assert.equal((await w.sync(b)).seat,0)})
test('대전: 못 누르는 타일·너무 빠른 누르기는 받지 않음, 다시 보내도 두 번 세지 않음',async()=>{const w=world(),{a,seed,s}=await pair(w),bd=boardOf(seed),cov=bd.find(t=>E.blocked(t,bd));w.t+=1000;let r=await w.sync(a,0,[cov.id]);assert.equal(r.bad,true);assert.equal(r.n,0);r=await w.sync(a,0,s);assert.ok(r.n<=8+1000/PACE+1);const n=r.n;r=await w.sync(a,0,s.slice(0,n));assert.equal(r.n,n);r=await w.sync(a,n,[],{full:1});assert.equal(r.me.state.n,n)})
test('대전: 쟁반 7칸이 차면 모두 판으로 돌아가고 2초 쉼',()=>{let hit=0;for(let k=0;k<STAGES.length;k++){const b=boardOf(k),s=side(),seen=new Set();let x='';for(let i=0;i<7;i++){const off=new Set([...s.tray,...s.gone]),t=b.find(u=>!off.has(u.id)&&!seen.has(u.k)&&!b.some(v=>!off.has(v.id)&&E.covers(v,u)));if(!t)break;seen.add(t.k);x=tapTile(b,s,t.id,1000+i)}if(x!=='full')continue;hit++;assert.equal(s.tray.length,0);assert.equal(tapTile(b,s,b.find(u=>!E.blocked(u,b)).id,1500),'wait');assert.equal(tapTile(b,s,b.find(u=>!E.blocked(u,b)).id,1006+LOCK),'ok')}assert.ok(hit>5)})
test('대전: 초대하러 나가 있으면(3분까지) 자리는 남고, 돌아왔을 때 시작',async()=>{const w=world(),a=await w.join('A');w.t+=60000;const b=await w.join('B');assert.equal((await w.sync(b)).started,false);for(let i=0;i<5;i++){w.t+=2000;await w.sync(b)}assert.equal((await w.sync(a)).started,true)})
test('대전: 다시 대전은 같은 방 코드로 새 판',async()=>{const w=world(),{a,b}=await pair(w);await w.H({op:'leave',token:a});await w.sync(b);const c=await w.join('A');const r=await w.sync(c);assert.equal(r.started,false);await w.join('B');assert.equal((await w.sync(c)).started,true)})
const set3=s=>{const b=E.build(STAGES[s%STAGES.length]),c={};for(let i=0;i<b.solution.length;i++){const k=b.tiles.find(u=>u.id===b.solution[i]).k;c[k]=(c[k]||0)+1;if(c[k]===3)return i+1}}
test('대전: 상대가 나가서 이기면 quit 표시와 묶음 수가 남음(0묶음·1묶음), 시간 종료·다 비우기에는 quit 없음',async()=>{
 let w=world(),{a,b}=await pair(w);w.t+=3000;await w.H({op:'leave',token:a});assert.equal((await w.sync(b)).out,1);assert.equal(w.st().quit,true);assert.equal(w.st().players[1].s.triples,0)
 w=world();let p=await pair(w);w.t+=6000;await w.sync(p.b,0,p.s.slice(0,set3(p.seed)));await w.H({op:'leave',token:p.a});await w.sync(p.b,99);assert.equal(w.st().quit,true);assert.equal(w.st().players[1].s.triples,1)
 w=world();p=await pair(w);w.t+=5000;await w.sync(p.a,0,p.s.slice(0,set3(p.seed)));for(let i=0;i<50;i++){w.t+=2500;await w.sync(p.a,99);await w.sync(p.b,99)}assert.equal(w.st().done,true);assert.equal(w.st().out,0);assert.equal(w.st().quit,undefined)})
test('대전: 상대가 나간 순간 못 보낸 누르기는 4초 동안만 받고, 승패는 그대로. 나간 사람 것은 안 받음',async()=>{
 let w=world(),{a,b,s,seed}=await pair(w),m=set3(seed);w.t+=6000;await w.H({op:'leave',token:a});w.t+=2400;let r=await w.sync(b,0,s.slice(0,m));assert.equal(r.out,1);assert.equal(r.me.triples,1);assert.equal(w.st().players[1].s.triples,1);await w.sync(a,0,s.slice(0,m));assert.equal(w.st().players[0].s.triples,0)
 w=world();({a,b,s,seed}=await pair(w));m=set3(seed);w.t+=6000;await w.H({op:'leave',token:a});w.t+=4100;r=await w.sync(b,0,s.slice(0,m));assert.equal(r.out,1);assert.equal(r.me.triples,0)
 // 끊김(15초): 끝을 알리는 그 보내기에 실린 것도 셈
 w=world();({a,b,s,seed}=await pair(w));m=set3(seed);for(let i=0;i<7;i++){assert.equal(w.st().done,undefined);w.t+=2500;r=await w.sync(b,0,i<6?[]:s.slice(0,m))}assert.equal(r.out,1);   // START부터 셈
 assert.equal(w.st().quit,true);assert.equal(r.me.triples,1)})
// ---- 빠른 재대전 (1차 감사 2026-12-26): 상대가 결과를 받기 전에는 같은 코드로 새 판을 만들지 않음
const clear=async(w,a,s)=>{let n=0,r;while(n<s.length){w.t+=2500;r=await w.sync(a,n,s.slice(n,n+9));n=r.n;if(r.out!==undefined)return r}return r}
test('재대전: 다 비워 이긴 사람이 바로 다시 들어와도 상대는 결과와 진주를 받고, 받는 순간 방이 풀림',async()=>{
 const w=world(),{a,b,s}=await pair(w);let n=0,r;for(;;){w.t+=2500;if(n+9<s.length)await w.sync(b);r=await w.sync(a,n,s.slice(n,n+9));n=r.n;if(r.out!==undefined)break}
 assert.equal(w.pay(a),3);w.t+=300;await assert.rejects(w.join('A'),/wait/);w.t+=1000;await assert.rejects(w.join('A'),/wait/)
 r=await w.sync(b);assert.equal(r.out,0);assert.equal(w.pay(b),1);const c=await w.join('A'),d=await w.join('B');assert.equal((await w.sync(c)).started,true);assert.equal((await w.sync(d)).started,true);assert.equal(w.pay(a),'seen');assert.equal(w.pay(c),'none')})
test('재대전: 나간 사람이 바로 다시 들어와도 남은 사람의 늦은 누르기(4초)와 진주 3이 남음',async()=>{
 const w=world(),{a,b,s,seed}=await pair(w);w.t+=6000;await w.H({op:'leave',token:a});w.t+=200;await assert.rejects(w.join('A'),/wait/);w.t+=2200
 const r=await w.sync(b,0,s.slice(0,set3(seed)));assert.equal(r.out,1);assert.equal(r.me.triples,1);assert.equal(w.pay(b),3);assert.equal(w.pay(a),'left')
 const c=await w.join('A');assert.equal((await w.sync(c)).started,false);await w.join('B');assert.equal((await w.sync(c)).started,true)})
test('재대전: 연결이 끊겨 이긴 사람은 바로 다시 들어감(끊긴 사람은 기다리지 않음), 돌아온 사람은 진주 없음',async()=>{
 const w=world(),{a,b,s,seed}=await pair(w);w.t+=2500;await w.sync(b,0,s.slice(0,set3(seed)));let r;do{w.t+=2500;r=await w.sync(b,99)}while(r.out===undefined);assert.equal(r.out,1);assert.equal(w.pay(b),3)
 const c=await w.join('B');assert.equal((await w.sync(c)).count,1);await assert.rejects(w.sync(a),/session/);assert.equal(w.pay(a),'left')})
test('재대전: 상대가 화면을 떠나 있으면 5초 뒤에 풀리고, 돌아온 상대는 session을 받지만 서버에 남은 결과로 진주를 받음',async()=>{
 const w=world(),{a,b,s}=await pair(w);await w.sync(b);const out=[];let n=0,r;while(n<s.length){w.t+=2500;if(w.t-w.st().begin<LIMIT&&n+9<s.length)await w.sync(b);r=await w.sync(a,n,s.slice(n,n+9));n=r.n}
 assert.equal(r.out,0);w.t+=HOLD-1;await assert.rejects(w.join('A'),/wait/);w.t+=1;const c=await w.join('A');await assert.rejects(w.sync(b),/session/);assert.equal(w.pay(b),1);assert.equal((await w.sync(c)).count,1)})
test('재대전: 시간이 지난 방을 다시 들어오는 순간 끝난 것으로 정해져도 결과가 남음',async()=>{
 const w=world(),{a,b,s,seed}=await pair(w),m=set3(seed);w.t+=5000;await w.sync(a,0,s.slice(0,m));while(w.st().end-w.t>3000){w.t+=2500;await w.sync(a,99);await w.sync(b,99)}
 w.t=w.st().end+GRACE;assert.equal(w.st().done,undefined);await assert.rejects(w.join('A'),/wait/);assert.equal(w.st().done,true);assert.equal(w.res.size,2);await w.sync(b);await w.sync(a);await w.join('A');assert.equal(w.pay(a),3);assert.equal(w.pay(b),1)})
test('재대전: 두 사람이 한꺼번에 여러 번 들어와도 한 방에서 만나고 진주는 한 번씩',async()=>{
 const w=world(),{a,b,s}=await pair(w);await w.H({op:'leave',token:a});await w.sync(b);const x=await Promise.all([w.join('A'),w.join('B')]);const q=await Promise.all(x.map(k=>w.sync(k)));assert.deepEqual(q.map(r=>r.count),[2,2]);assert.equal(w.pay(b),0);assert.equal(w.pay(b),'seen')})
test('결과 줄: 끝난 방에 신호를 계속 보내도 청소된 결과가 다시 생기지 않음(진주 두 번 받기 막음)',async()=>{
 const w=world(),{a,b,s,seed}=await pair(w);w.t+=6000;await w.sync(b,0,s.slice(0,set3(seed)));await w.H({op:'leave',token:a});await w.sync(b,99);assert.equal(w.pay(b),3);w.res.clear();for(let i=0;i<20;i++){w.t+=600000;await w.sync(b,99)}assert.equal(w.pay(b),'none')
 const fs=await import('node:fs'),f=new URL('../../../docs/supabase_tm.sql',import.meta.url);if(!fs.existsSync(f))return   // 빌드 폴더에는 SQL이 없음: 저장소에서 돌릴 때만 봄
 const sql=fs.readFileSync(f,'utf8');assert.match(sql,/if coalesce\(old\.state->>'done', ''\) = 'true' then\s+update public\.tm_results[\s\S]+?return new;\s+end if;\s+insert into public\.tm_results/);assert.match(sql,/on conflict \(tok\) do nothing;\s+return new;/)})
test('방 코드: 모양이 이상하면 로그인 확인·표 읽기 전에 거절',async()=>{const w=world();for(const c of ['!!','','abc','A'.repeat(9),"1' OR",'1234X&ver=eq.1',null])await assert.rejects(w.join('x',c),/code/);await assert.rejects(w.H({op:'join',id:'a b',code:'1234X'},'A'),/join/);assert.equal(w.gets,0)})
// ---- 2차 감사 (2026-12-27)
const over=async(leadA,seenA,seenB,ask,late=2000)=>{   // 0번 a, 1번 b. leadA = 더 많이 맞춘 쪽이 a인지. seen* = 끝나기 몇 초 전에 마지막 소식, ask = 먼저 묻는 쪽
 const w=world(),{a,b,s,seed}=await pair(w),m=set3(seed);w.t+=6000;await w.sync(leadA?a:b,0,s.slice(0,m));const e=w.st().end,ev=[]
 for(let t=w.t+2500;t<e;t+=2500){if(t<=e-seenA)ev.push([t,a]);if(t<=e-seenB)ev.push([t,b])}ev.push([e-seenA,a],[e-seenB,b]);ev.sort((x,y)=>x[0]-y[0])
 for(const [t,k] of ev){if(w.st().done)break;w.t=t;await w.sync(k,99)}
 const before=!!w.st().done;w.t=e+late;const r=await w.sync(ask==='a'?a:b,99);return {w,a,b,r,before,room:w.st()}}
test('끊김 판정: 시간이 끝난 뒤 물으면 끊김이 아니라 묶음 수로 정함(비서 재현 1: 앞선 쪽 마지막 소식 14초 전)',async()=>{const x=await over(true,14000,1000,'b');assert.equal(x.before,false);assert.equal(x.room.out,0);assert.equal(x.room.quit,undefined);assert.equal(x.w.pay(x.a),3);assert.equal(x.w.pay(x.b),1)})
test('끊김 판정: 둘 다 20초 비웠으면 누가 먼저 돌아와도 묶음 수(비서 재현 2)',async()=>{for(const ask of ['a','b'])for(const lead of [true,false])for(const late of [2000,18000,60000]){const x=await over(lead,18000,18000,ask,late);assert.equal(x.before,false);assert.equal(x.room.out,lead?0:1);assert.equal(x.room.quit,undefined);assert.ok(x.room.players.every(p=>!p.departed))}})
test('끊김 판정: 시간 안에 15초를 넘겨 끊기고 상대가 시간 안에 물으면 전처럼 나감 승리',async()=>{const x=await over(true,20000,1000,'b');assert.equal(x.before,true);assert.equal(x.room.out,1);assert.equal(x.room.quit,true);const w=world(),{b}=await pair(w);w.t=w.st().end-1;const e=w.st().end;w.st().players[0].seen=e-15002;await w.sync(b);assert.equal(w.st().out,1);assert.equal(w.st().quit,true)})
test('끊김 판정: 종료 직후 1.5초 안에는 기다리고, 그때 나가기를 눌러도 묶음 수로',async()=>{const w=world(),{a,b,s,seed}=await pair(w);w.t+=6000;await w.sync(a,0,s.slice(0,set3(seed)));while(w.st().end-w.t>2500){w.t+=2500;await w.sync(a,99);await w.sync(b,99)}w.t=w.st().end+500;await w.H({op:'leave',token:a});assert.equal(w.st().done,undefined);w.t+=GRACE;const r=await w.sync(b,99);assert.equal(r.out,0);assert.equal(w.st().quit,undefined);assert.equal(w.pay(a),3);await w.join('A')})
test('진주: 다시 물으면 처음 결과 그대로, 하루 합계와 승패는 한 번만',async()=>{
 const w=world(),{a,b,s,seed}=await pair(w);w.t+=6000;await w.sync(b,0,s.slice(0,set3(seed)));await w.H({op:'leave',token:a});await w.sync(b,99);w.stat.today.uidB=18
 const x=w.ask(b);assert.deepEqual(x,{ok:true,win:true,p:2,capped:true,why:null});for(let i=0;i<5;i++)assert.deepEqual(w.ask(b),x);assert.equal(w.stat.today.uidB,20);assert.equal(w.stat.wins.uidB,1)
 const w2=world(),q=await pair(w2);w2.t+=3000;await w2.H({op:'leave',token:q.a});await w2.sync(q.b);const z=w2.ask(q.b);assert.equal(z.why,'zero');assert.deepEqual(w2.ask(q.b),z)
 const fs=await import('node:fs'),f=new URL('../../../docs/supabase_tm.sql',import.meta.url);if(!fs.existsSync(f))return
 const sql=fs.readFileSync(f,'utf8');assert.match(sql,/if x\.paid then return coalesce\(x\.result, '\{"e":"seen"\}'\); end if;/);assert.match(sql,/set paid = true, result = res where tok = p_token;\s+return res;/)})
test('진주: 답이 끊기거나 새로 고쳐도 지갑에는 한 번만 더함',async()=>{
 const {settle,owed}=await import('../src/tmNet.ts');const m=new Map();globalThis.localStorage={getItem:k=>m.get(k)??null,setItem:(k,v)=>{m.set(k,v)}}
 let gem=0,seq=[],calls=0;const ok={ok:true,win:true,p:3},add=n=>{gem+=n},G=[1,1];globalThis.parent={WR_TM:{pay:async()=>{calls++;const v=seq.length?seq.shift():ok;if(v==='throw')throw Error('x');return v}}};const net={e:'net'}
 for(const [k,q,n] of [['t0',[],1],['t1',[net],2],['t2',[net,'throw'],3]]){gem=0;calls=0;seq=q;assert.equal((await settle(k,add,G)).p,3);assert.equal(gem,3);assert.equal(calls,n);await settle(k,add,G);await settle(k,add,G);assert.equal(gem,3);assert.deepEqual(owed(),[])}
 gem=0;seq=[net,net,net];assert.equal((await settle('t3',add,G)).e,'net');assert.equal(gem,0);assert.deepEqual(owed(),['t3']);seq=[net,net,net];await settle('t3',add,G);assert.deepEqual(owed(),['t3']);await settle('t3',add,G);assert.equal(gem,3);assert.deepEqual(owed(),[]);await settle('t3',add,G);assert.equal(gem,3)
 gem=0;await Promise.all([settle('t4',add,G),settle('t4',add,G),settle('t4',add,G)]);assert.equal(gem,3)
 gem=0;seq=[{e:'none'}];await settle('t5',add,G);seq=[{ok:true,win:true,p:0}];await settle('t6',add,G);assert.equal(gem,0);assert.deepEqual(owed(),['t5']);seq=[null];await settle('t7',add,G);assert.deepEqual(owed(),['t5','t7']);
 globalThis.localStorage.setItem=()=>{throw Error('full')};assert.equal((await settle('t8',add,G)).e,'net');assert.equal(gem,0);delete globalThis.parent;delete globalThis.localStorage})
test('저장 검사: 게임이 쓰는 키는 모두 통과, 모양이 다른 하트 키는 거절',async()=>{
 const fs=await import('node:fs'),f=new URL('../../../docs/supabase_mcsave.sql',import.meta.url);if(!fs.existsSync(f))return
 const sql=fs.readFileSync(f,'utf8'),shape=[...sql.matchAll(/e !?~ '(\^tm:v1:[^']+)'/g)].map(x=>x[1]);assert.equal(shape.length,2);assert.equal(shape[0],shape[1]);const re=new RegExp(shape[0]),cr=new RegExp(/when id ~ '(\^\(0[^']+)'/.exec(sql)[1])
 // SQL의 단계 규칙과 같게 (p1 = 깬 단계 수)
 const good=(k,p1)=>{if(!re.test(k))return false;const [, ,st,id]=k.split(':'),n=+st;return id==='pearl'?n<=p1:id==='heart'?n%17===0&&n<=p1+1:['tm_undo','shuffle','tm_eraser','bomb'].includes(id)?n%5===3&&n<=p1:cr.test(id)?n%5===0&&n<=p1:false}
 const src=fs.readFileSync(new URL('../src/tmSave.ts',import.meta.url),'utf8');assert.deepEqual([...src.matchAll(/'tm:v1:'\+stage\+'([^']*)'/g)].map(x=>x[1]).sort(),[':',':',':heart',':pearl'])
 for(let n=1;n<=999;n++){assert.ok(good(`tm:v1:${n}:pearl`,n));if(n%17===0)assert.ok(good(`tm:v1:${n}:heart`,n-1));if(n%5===3)for(const i of ['tm_undo','shuffle','tm_eraser','bomb'])assert.ok(good(`tm:v1:${n}:${i}`,n));if(n%5===0)for(let c=1;c<=100;c++)assert.ok(good(`tm:v1:${n}:${String(c).padStart(3,'0')}`,n))}
 for(const k of ['tm:a:17:heart','tm:b:17:heart','tm:v2:17:heart','tm:v1:017:heart','tm:v1:17:heart:x','tm:v1:17:heart ','tm:v1:17:Heart','tm::17:heart','tm:v1:16:heart','tm:v1:1000:pearl','tm:v1:5:000','tm:v1:5:101','x\ntm:v1:17:heart','tm:v1:17:heart\n'])assert.equal(good(k,999),false,k)})

// ---- 3차 감사 (2026-12-27): 묻는 도중 닫기 · 계정 바꾸기 · 종료 뒤 1.5초 안에 둘 다 나가기
const ledger=async()=>{const {settle,owed}=await import('../src/tmNet.ts'),m=new Map(),g={now:Date.now(),me:'A',calls:0,m,settle,owed,gem:{A:0,B:0},own:{},stop:false};globalThis.localStorage={getItem:k=>m.get(k)??null,setItem:(k,v)=>{m.set(k,v)}}
 globalThis.parent={WR_TM:{pay:async t=>{g.calls++;if(g.hang)return new Promise(()=>{});if(g.net)return {e:'net'};if(g.me===null)return {e:'login'};return g.own[t]===g.me?{ok:true,win:true,p:3}:{e:'none'}}}}
 g.ask=t=>settle(t,n=>{g.gem[g.me]+=n},[0,0]);g.lobby=async()=>{for(const t of owed()){const p=await g.ask(t);if(!p||p.e==='net')break}}   // tmArena.ts 끝부분과 같게
 g.end=()=>{delete globalThis.parent;delete globalThis.localStorage};return g}
test('진주 장부: 묻는 도중 앱을 닫아도 남아 있다가 다시 들어오면 한 번만 받음',async()=>{const g=await ledger();g.own.x='A';g.hang=true;void g.ask('x');assert.deepEqual(g.owed(),['x']);g.hang=false;await g.lobby();await g.lobby();await g.ask('x');assert.equal(g.gem.A,3);assert.deepEqual(g.owed(),[])
 // 답이 온 직후 닫음(장부 got까지 적힘) → 다시 물어도 더하지 않음, owe도 비움
 g.own.y='A';await g.ask('y');const b=JSON.parse(g.m.get('tm:pays:v1'));b.owe.push(['y',Date.now()]);g.m.set('tm:pays:v1',JSON.stringify(b));await g.lobby();assert.equal(g.gem.A,6);assert.deepEqual(g.owed(),[]);g.end()})
test('진주 장부: 계정을 바꿔도 남고 다른 계정에는 가지 않음, 앞의 것이 none이어도 뒤를 물음, 처음 적은 시각부터 이틀',async()=>{const g=await ledger(),real=Date.now;try{let t=real();Date.now=()=>t;Object.assign(g.own,{a1:'A',a2:'A',b1:'B'})
 g.net=true;await g.ask('a1');await g.ask('a2');g.net=false;g.me='B';g.net=true;await g.ask('b1');g.net=false;const at=JSON.parse(g.m.get('tm:pays:v1')).owe.map(x=>x[1])
 t+=3600000;await g.lobby();assert.deepEqual(g.gem,{A:0,B:3});assert.deepEqual(g.owed(),['a1','a2']);assert.deepEqual(JSON.parse(g.m.get('tm:pays:v1')).owe.map(x=>x[1]),at.slice(0,2))
 g.me=null;await g.lobby();assert.deepEqual(g.owed(),['a1','a2']);g.me='A';await g.lobby();await g.lobby();assert.deepEqual(g.gem,{A:6,B:3});assert.deepEqual(g.owed(),[])
 g.me='B';g.own.a3='A';await g.ask('a3');t+=172799000;await g.lobby();assert.deepEqual(g.owed(),['a3']);t+=1001;assert.deepEqual(g.owed(),[])}finally{Date.now=real;g.end()}})
const late=async w=>{const {a,b,s,seed}=await pair(w);w.t+=6000;await w.sync(a,0,s.slice(0,set3(seed)));while(w.st().end-w.t>2500){w.t+=2500;await w.sync(a,99);await w.sync(b,99)}return {a,b,E:w.st().end}}
test('종료 뒤 1.5초 안에 둘 다 나가기: 다시 들어오기 전에 묶음 수로 정한 결과가 한 번 저장됨',async()=>{for(const back of ['A','B',null]){const w=world(),{a,b,E:end}=await late(w);w.t=end+300;await w.H({op:'leave',token:a});assert.equal(w.st().done,undefined);w.t=end+500;await w.H({op:'leave',token:b})
 assert.equal(w.st().done,true);assert.equal(w.st().quit,undefined);assert.equal(w.res.size,2);w.t=end+3000;if(back){const c=await w.join(back);assert.equal((await w.sync(c)).count,1)}
 assert.equal(w.res.size,2);assert.equal(w.pay(a),3);assert.equal(w.pay(b),1);assert.equal(w.pay(a),'seen')}})
test('종료 뒤 한 사람은 나가고 한 사람은 앱을 닫음: 누가 다시 들어오면 결과부터 저장됨',async()=>{for(const back of ['A','B']){const w=world(),{a,b,E:end}=await late(w);w.t=end+300;await w.H({op:'leave',token:a});w.t=end+9000;assert.equal(w.res.size,0);await assert.rejects(w.join(back),/wait/);assert.equal(w.res.size,2);w.t+=HOLD;await w.join(back);assert.equal(w.pay(a),3);assert.equal(w.pay(b),1)}})
test('들어오는 순간 저장이 겹쳐도(다른 사람이 먼저 바꿈) 결과는 한 번만',async()=>{const w=world(),{a,b,E:end}=await late(w);w.t=end+300;await w.H({op:'leave',token:a});w.t=end+9000;await Promise.allSettled([w.join('A'),w.join('B'),w.sync(b,99)]);assert.equal(w.res.size,2);assert.equal(w.pay(a),3);assert.equal(w.pay(b),1);})
// ---- 1:1 준비 (2026-12-27): 새 화면(rd:1)은 둘 다 준비 → 경기 화면을 열고(go) → 둘 다 다 받음(ld) → 시작 시각
const nj=(w,a,code='1234X')=>w.H({op:'join',id:'aaaaaa',code,rd:1},a).then(r=>r.token),rdy=async(w,token,on=1)=>{if(w.g[token]!==w.st().g)await w.sync(token);return w.H({op:'ready',token,on,g:w.g[token]}).then(w.see(token))}/* 화면처럼 마지막으로 본 준비 번호를 붙임 */,run=async(w,ms,...k)=>{const B=w.st().begin;while(w.t<B-900){w.t+=1000;for(const t of k)await w.sync(t,99)}w.t=B+ms;for(const t of k)await w.sync(t,99)},s0=(w,t,x={})=>w.sync(t,0,[],x)
test('준비: 둘 다 누르고 두 화면이 다 열려야 시작, 취소할 수 있음',async()=>{const w=world(),a=await nj(w,'A');let r=await rdy(w,a);assert.equal(r.wait.s[0].ok,false);const b=await nj(w,'B');w.t+=30000;await s0(w,a);r=await s0(w,b);assert.equal(r.started,false);assert.equal(r.seed,-1)
 await rdy(w,a);r=await s0(w,b);assert.deepEqual(r.wait.s.map(p=>p.ok),[true,false]);await rdy(w,a,0);r=await rdy(w,b);assert.equal(r.wait.go,false);r=await rdy(w,a);assert.equal(r.wait.go,true);assert.equal(r.started,false);assert.ok(r.seed>=0)
 await s0(w,a,{ld:1});w.t+=1500;r=await s0(w,b,{ld:1});assert.equal(r.started,true);assert.equal(r.elapsed,-(CD+LEAD));assert.equal(r.at,w.t+CD+LEAD);w.t+=1000;assert.ok((await s0(w,a)).elapsed<=-CD)})
test('START 전에 나감: 패배 없음, 새 판으로 다시 기다림. START 뒤는 전처럼 짐',async()=>{const w=world();let a=await nj(w,'A'),b=await nj(w,'B');const st1=async()=>{await rdy(w,a);await rdy(w,b);await s0(w,a,{ld:1});return s0(w,b,{ld:1})}
 await st1();const seed=w.st().seed;w.t+=3000;await w.H({op:'leave',token:b});let r=await s0(w,a);assert.equal(r.started,false);assert.equal(r.out,undefined);assert.equal(r.count,1);assert.equal(w.res.size,0);assert.notEqual(w.st().seed,seed);assert.equal(r.wait.s[0].ok,false)
 b=await nj(w,'B');await rdy(w,a);await rdy(w,b);await w.H({op:'leave',token:b});r=await s0(w,a);assert.equal(r.wait.go,false)   // 화면을 여는 동안 나감
 b=await nj(w,'B');r=await st1();assert.equal(r.started,true);await run(w,10,a,b);await w.H({op:'leave',token:b});r=await s0(w,a);assert.equal(r.out,0);assert.equal(w.res.size,2)})
test('한 화면이 안 열림: 준비가 풀리고 다시 할 수 있음',async()=>{const w=world(),a=await nj(w,'A'),b=await nj(w,'B');await rdy(w,a);await rdy(w,b);let r;for(let i=0;i<4;i++){w.t+=LOAD/4+50;r=await s0(w,a,{ld:1})}assert.equal(r.started,false);assert.equal(r.wait.late,true);assert.equal(r.wait.go,false);await rdy(w,a);r=await rdy(w,b);assert.equal(r.wait.go,true);assert.equal(r.wait.late,false);await s0(w,a,{ld:1});assert.equal((await s0(w,b,{ld:1})).started,true)})
test('옛 화면과 새 화면이 만나도 갇히지 않음',async()=>{for(const [o,n] of [['A','B'],['B','A']]){const w=world();let old,nw;if(o==='A'){old=await w.join(o);nw=await nj(w,n)}else{nw=await nj(w,n);old=await w.join(o)}let r=await s0(w,old);assert.equal(r.started,false);r=await rdy(w,nw);assert.equal(r.wait.go,true);r=await s0(w,nw,{ld:1});assert.equal(r.started,true);assert.equal((await s0(w,old)).started,true);w.t+=2000;await w.H({op:'leave',token:old});assert.equal((await s0(w,nw)).out,(await s0(w,nw)).seat)}
 const w=world(),a=await w.join('A');await w.join('B');assert.equal((await s0(w,a)).elapsed,-CD)})
test('준비한 사람이 화면을 떠나 있으면 시작하지 않고, 돌아오면 시작. 다시 대전도 준비부터',async()=>{const w=world();let a=await nj(w,'A'),b=await nj(w,'B');await rdy(w,a);w.t+=9000;let r=await rdy(w,b);assert.equal(r.wait.go,false);assert.equal(r.wait.s[0].away,true);r=await s0(w,a);assert.equal(r.wait.go,true);await s0(w,a,{ld:1});await s0(w,b,{ld:1});await run(w,10,a,b);await w.H({op:'leave',token:b});await s0(w,a)
 a=await nj(w,'A');b=await nj(w,'B');r=await s0(w,b);assert.equal(r.started,false);assert.equal(r.count,2);await rdy(w,a);assert.equal((await rdy(w,b)).wait.go,true)})

// ---- 2차 감사 (2026-12-28)
const pr=async(w,gap=0)=>{const a=await nj(w,'A'),b=await nj(w,'B');await rdy(w,a);await rdy(w,b);await s0(w,a,{ld:1});w.t+=gap;const r=await s0(w,b,{ld:1});assert.equal(r.started,true);return {a,b}}
test('시작 시각을 정한 뒤 소식이 없으면 지는 대신 시작을 물림, 돌아와 다시 준비하면 시작',async()=>{for(const gap of [0,5100,5900]){const w=world(),{a,b}=await pr(w,gap),sd=w.st().seed,B0=w.st().begin;let r;while(w.t<B0-900){w.t+=500;r=await s0(w,b);if(!r.started)break}
 assert.equal(r.started,false);assert.equal(r.out,undefined);assert.equal(w.st().done,undefined);assert.equal(r.count,2);assert.equal(r.wait.late,true);assert.notEqual(w.st().seed,sd);assert.equal(w.res.size,0)
 await s0(w,a);await rdy(w,a);await rdy(w,b);await s0(w,a,{ld:1});assert.equal((await s0(w,b,{ld:1})).started,true)}})
test('카운트다운 중에 돌아오면 그대로, 끊김 15초는 START부터',async()=>{const w=world(),{a,b}=await pr(w,5900),B0=w.st().begin;let r;for(let i=0;i<8;i++){w.t+=500;await s0(w,b)}await s0(w,a);while(w.t<B0+100){w.t+=500;r=await s0(w,b)}assert.equal(r.started,true);assert.equal(r.out,undefined);w.t=B0+14900;assert.equal((await s0(w,b)).out,undefined);w.t=B0+15100;assert.equal((await s0(w,b)).out,1)})
test('START 직후의 누르기가 먼저 저장된 뒤 START 전의 나가기가 닿음: 새 판은 처음부터, 앞 판의 누르기는 안 받음',async()=>{const w=world(),{a,b}=await pr(w),sd=w.st().seed,B0=w.st().begin,m=set3(sd);await run(w,1500,a,b);let r=await w.sync(a,0,sol(sd).slice(0,m),{seed:sd});assert.equal(r.me.triples,1)
 w.t=B0-5;await w.H({op:'leave',token:b});assert.deepEqual(w.st().players[0].s,side());assert.equal(w.st().first,'expired');assert.equal(w.st().begin,0)
 w.t=B0+2000;const c=await nj(w,'B');await rdy(w,a);await rdy(w,c);await s0(w,a,{ld:1});await s0(w,c,{ld:1});await run(w,1500,a,c);assert.notEqual(w.st().seed,sd);r=await w.sync(a,0,sol(sd).slice(0,3),{seed:sd});assert.equal(r.n,0);assert.equal(r.bad,false);assert.equal(r.me.triples+r.me.tray,0)
 r=await w.sync(a,0,sol(w.st().seed).slice(0,2),{seed:w.st().seed});assert.equal(r.n,2)})
test('그림을 받는 중에 새로 고치면 다시 받을 때까지 기다림',async()=>{const w=world(),a=await nj(w,'A'),b=await nj(w,'B');await rdy(w,a);await rdy(w,b);await s0(w,a,{ld:1});await s0(w,a);assert.equal((await s0(w,b,{ld:1})).started,false);assert.equal((await s0(w,a,{ld:1})).started,true)})
test('옛 화면이 섞이면 물리지는 못해도 START 전에는 끊김으로 끝나지 않음',async()=>{const w=world(),o=await w.join('A'),b=await nj(w,'B');await rdy(w,b);await s0(w,o);w.t+=5900;let r=await s0(w,b,{ld:1});assert.equal(r.started,true);const B0=w.st().begin;while(w.t<B0-300){w.t+=500;r=await s0(w,b);assert.equal(r.out,undefined)}})
test('물리는 시간대에 아무도 묻지 않고 START가 지나감: START 뒤 첫 말에서 한 번만 물림',async()=>{for(const who of ['b','a']){const w=world(),k=await pr(w),B0=w.st().begin;w.t=B0-5000;if(who==='b')await s0(w,k.b);w.t=B0+(who==='b'?200:5000);let r=await s0(w,k[who]);assert.equal(r.started,false);assert.equal(r.out,undefined);assert.equal(r.count,2);assert.equal(r.wait.late,true);assert.equal(w.st().done,undefined);assert.equal(w.res.size,0)
 await rdy(w,k.a);await rdy(w,k.b);await s0(w,k.a,{ld:1});assert.equal((await s0(w,k.b,{ld:1})).started,true)}})
test('START 뒤에 끊거나 START 순간에 일부러 끊으면 무르지 못하고 짐',async()=>{for(const ms of [20,0]){const w=world(),{a,b}=await pr(w),B0=w.st().begin;let r;if(ms)await run(w,ms,b,a);else{while(w.t<B0-900){w.t+=1000;await s0(w,a);await s0(w,b)}w.t=B0+20;await s0(w,b)}for(let i=0;i<17;i++){w.t+=1000;r=await s0(w,b)}assert.equal(r.out,1);assert.equal((await s0(w,a)).out,1)}})
test('앞 판에서 늦게 닿은 준비·나가기는 새 판에 영향 없음',async()=>{const w=world(),{a,b}=await pr(w),g=w.g[a];while(w.st().begin){w.t+=500;await s0(w,b)}await w.H({op:'ready',token:a,on:1,g});await w.H({op:'ready',token:b,on:1,g});await w.H({op:'ready',token:a,on:1});assert.ok(!w.st().players.some(p=>p.ok))
 await rdy(w,a);await rdy(w,b);await s0(w,a,{ld:1});await s0(w,b,{ld:1});await run(w,500,a,b);await w.H({op:'leave',token:a,g});let r=await s0(w,b);assert.equal(r.started,true);assert.equal(r.out,undefined);await w.H({op:'leave',token:a,g:w.g[a]});r=await s0(w,b);assert.equal(r.out,1)})
test('물린 뒤 기다리는 중에 닿은 나가기는 자리를 비움',async()=>{const w=world(),{a,b}=await pr(w),g=w.g[a];while(w.st().begin){w.t+=500;await s0(w,b)}await w.H({op:'leave',token:a,g});const r=await s0(w,b);assert.equal(r.count,1);assert.equal(r.started,false)})
test('새 화면은 판 번호가 맞아야 누르기를 받고, 옛 화면은 없어도 받음',async()=>{const w=world(),{a,b}=await pr(w);await run(w,3000,a,b);const sd=w.st().seed;assert.equal((await w.sync(a,0,sol(sd).slice(0,2))).n,0);assert.equal((await w.sync(a,0,sol(sd).slice(0,2),{seed:sd})).n,2)
 const v=world(),o=await v.join('A'),y=await nj(v,'B');await s0(v,y);await rdy(v,y);await s0(v,y,{ld:1});await s0(v,o);v.t=v.st().begin+3000;await s0(v,y);assert.equal((await v.sync(o,0,sol(v.st().seed).slice(0,2))).n,2)})
test('새로 고친 뒤 앞 화면의 늦은 그림 받음(ld)으로 시작되지 않음',async()=>{const w=world(),a=await nj(w,'A'),b=await nj(w,'B');await s0(w,a,{w:1});await s0(w,b);await w.H({op:'ready',token:a,on:1,g:w.st().g,w:1});await rdy(w,b);await s0(w,a,{w:1,ld:1});await s0(w,a,{w:2});await s0(w,a,{w:1,ld:1});assert.equal((await s0(w,b,{ld:1})).started,false);assert.equal((await s0(w,a,{w:2,ld:1})).started,true)})

// ---- 대전 다섯 가지 (2026-12-28): 다시 저장한 말의 시각 · 앞 화면의 나가기 · 앞 판의 ld · 화면 번호
const seenOf=(w,t)=>w.st().players.find(p=>p.tok===t).seen,keep=async(w,to,a,b,x={})=>{while(w.t<to){w.t=Math.min(to,w.t+1000);await s0(w,a,x);await s0(w,b)}}
test('저장이 겹쳐 다시 해도 접속 시각이 과거로 돌아가지 않고 멀쩡한 판을 물리지 않음',async()=>{const w=world(),{a,b}=await pr(w),B0=w.st().begin,old=B0-6700;w.t=old
 const g0=w.db.get.bind(w.db),row=structuredClone(g0('1234X'));let n=0   // 첫 읽기만 옛 방을 줌 = 그사이 뒤의 말들이 먼저 저장됨
 await keep(w,old+5000,a,b);const t=w.t,last=seenOf(w,a);w.db.get=k=>n++?g0(k):row;n=0;w.t=old;await s0(w,a);w.db.get=g0;assert.ok(n>=2);assert.equal(seenOf(w,a),last)
 w.t=B0-1000;await s0(w,b);w.t=B0+100;const r=await s0(w,b);assert.equal(r.started,true);assert.equal(r.out,undefined);assert.equal(w.st().begin,B0);assert.ok(t<B0)})
test('앞 화면(w가 작은 것)의 늦은 나가기는 무시, 지금 화면의 나가기와 정말 떠난 것은 전처럼 짐',async()=>{for(const how of ['leave','gone']){const w=world(),{a,b}=await pr(w),B0=w.st().begin,L=x=>w.H({op:'leave',token:a,g:w.g[a],w:x});await s0(w,a,{w:1});w.t+=300;await s0(w,a,{w:2});await L(1);assert.equal(w.st().begin,B0);assert.equal(w.st().players.length,2)
 await keep(w,B0+500,a,b,{w:2});await L(1);let r=await s0(w,b);assert.equal(r.started,true);assert.equal(r.out,undefined);if(how==='leave')await L(2);else for(let i=0;i<17;i++){w.t+=1000;await s0(w,b)}r=await s0(w,b);assert.equal(r.out,1)}
 const v=world(),a=await nj(v,'A');await s0(v,a,{w:2});await v.H({op:'leave',token:a,w:1});assert.equal(v.st().players.length,1)})
test('앞 판(g가 옛것)의 늦은 그림 받음(ld)으로 새 판이 시작되지 않음',async()=>{const w=world(),a=await nj(w,'A');let b=await nj(w,'B');await s0(w,a);const g=w.g[a];await w.H({op:'leave',token:b});b=await nj(w,'B');await rdy(w,a);await rdy(w,b);await s0(w,b,{ld:1});await s0(w,a,{ld:1,g});assert.equal(w.st().begin,0);assert.equal((await s0(w,a,{ld:1})).started,true)})
test('START 전에 닿은 나가기는 상대의 START 뒤 저장과 겹쳐도 지지 않고, START 뒤에 닿은 나가기는 무르지 못함',async()=>{for(const ms of [-5,5]){const w=world(),{a,b}=await pr(w),B0=w.st().begin;await run(w,20,a,b);w.t=B0+ms;await w.H({op:'leave',token:b,g:w.g[b]});if(ms<0){assert.equal(w.st().begin,0);assert.equal(w.st().done,undefined)}else{assert.equal(w.st().done,true);assert.equal(w.st().out,0)}}})
test('화면 번호 w: 저장이 지워지거나 막혀도 앞 화면보다 큼',async()=>{const m=new Map(),ok={getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v)},bad={getItem(){throw 1},setItem(){throw 1}},was=globalThis.sessionStorage;let n=0;const sent=[]
 globalThis.parent={WR_TM:{api:async d=>{sent.push(d.w);return {}}}};const open=async ss=>{Object.defineProperty(globalThis,'sessionStorage',{value:ss,configurable:true,writable:true});await new Promise(k=>setTimeout(k,3));const {api}=await import('../src/tmNet.ts?w='+(++n));await api({op:'sync'})}
 await open(ok);await open(ok);m.clear();await open(ok);await open(bad);m.set('tm:w',String(Date.now()+9e6));await open(ok);delete globalThis.parent;Object.defineProperty(globalThis,'sessionStorage',{value:was,configurable:true,writable:true})
 assert.equal(sent.length,5);for(let i=1;i<5;i++)assert.ok(Number.isInteger(sent[i])&&sent[i]>sent[i-1],sent.join())})
