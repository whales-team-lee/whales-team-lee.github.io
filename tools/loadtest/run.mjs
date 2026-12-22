/* 부하 시험: 가짜 회원 n명이 실제 게임과 같은 간격으로 서버를 부른다 (시험용 Supabase 프로젝트에서만).
   사용: node tools/loadtest/run.mjs <설정.json> <인원 1~100> <초 최대 300>   설정.json = {"url":"https://….supabase.co","key":"공개 키(publishable)"} — 저장소 밖에 둘 것
   멈추는 기준: 15초 동안 응답 95%가 2초를 넘거나 실패가 5%를 넘으면 바로 멈춤 */
import https from 'node:https';import http from 'node:http';import fs from 'node:fs';import zlib from 'node:zlib';
const [cf,ns,ss]=process.argv.slice(2),C=JSON.parse(fs.readFileSync(cf,'utf8')),N=+ns,SEC=+ss,REAL='wbspqgciwsnqiiblmvzi';
if(!(Number.isInteger(N)&&N>=1&&N<=100&&SEC>=5&&SEC<=300))throw Error('인원 1~100, 시간 5~300초');
const U=new URL('/rest/v1/rpc/lt_rpc',C.url);if(U.hostname.includes(REAL))throw Error('실제 서버에는 실행하지 않습니다');
if(!/\.supabase\.co$/.test(U.hostname)&&U.hostname!=='127.0.0.1')throw Error('주소 확인: '+U.hostname);
if(/^sb_secret_/.test(C.key))throw Error('비밀 키가 아니라 공개 키를 넣어 주세요');
const H=U.protocol==='https:'?https:http,agent=new H.Agent({keepAlive:true,maxSockets:N*2,scheduling:'lifo'});
const R=[];let stop='',fly=0;const t00=Date.now(),wait=ms=>new Promise(r=>setTimeout(r,ms)),rnd=(a,b)=>a+Math.random()*(b-a),r2=v=>Math.round(v*100)/100;
function call(u,f,a={}){return new Promise(ok=>{const b=JSON.stringify({u,f,a}),t=performance.now();let n=0,done=false;fly++;
  const end=(e,d,st)=>{if(done)return;done=true;fly--;R.push({at:Date.now()-t00,f,t:performance.now()-t,n,up:Buffer.byteLength(b),e,le:d&&d.d&&d.d.e,ms:d&&d.ms,st});ok(d&&d.d||null)};
  const q=H.request(U,{method:'POST',agent,headers:{apikey:C.key,'content-type':'application/json','accept-encoding':'gzip','content-length':Buffer.byteLength(b)}},r=>{const c=[];
    r.on('data',x=>{n+=x.length;c.push(x)});r.on('error',()=>end('끊김'));r.on('end',()=>{n+=r.rawHeaders.join('').length;try{let z=Buffer.concat(c);if(r.headers['content-encoding']==='gzip')z=zlib.gunzipSync(z);
      if(r.statusCode!==200){end('HTTP '+r.statusCode+' '+z.toString().slice(0,90));return}end('',JSON.parse(z))}catch(e){end('읽기 실패')}})});
  q.setTimeout(10000,()=>{end('10초 초과');q.destroy()});q.on('error',e=>end(e.code||'연결 실패'));q.end(b)})}
const live=()=>!stop&&Date.now()-t00<SEC*1000;
/* 게임과 같은 간격 (index.html otSync 2.5초·방 안 5초 / stSync 약 8초 / shoutPull 10초 / chat_me 20초 / btSync 20초·해변 4초 / boSync 4초·출발 준비 1.8초 / chat_poll 3초 / 저장 바뀌었을 때) */
async function every(ms,fn){await wait(rnd(0,ms));while(live()){const t=Date.now();await fn();await wait(Math.max(50,ms-(Date.now()-t)))}}
function diver(u){const chat=u%10===0,beach=u%5===1,busy=u%7===3;let x=rnd(150,350),y=beach?rnd(150,200):rnd(200,400),n=0,sh=0,ch=0,trash=[];
  every(chat||busy?5000:2500,async()=>{const a={x:r2(x),y:r2(y),d:'down',n};if(chat)a.b='chat';else if(busy)a.b='game';
    else if(Math.random()<.55){const w=[];for(let i=0;i<5;i++){x=Math.min(500,Math.max(20,x+rnd(-6,6)));y=Math.min(500,Math.max(20,y+rnd(-6,6)));w.push([r2(x),r2(y)])}a.w=w}
    else{a.a=Math.random()<.5?'sit':'wave';n++;if(a.a==='sit')a.s=[0,0,.12,.12]}await call(u,'map_sync',a)});
  every(8000,async()=>{const d=await call(u,'st_sync');if(d&&d.s)trash=d.s;if(trash.length&&Math.random()<.08){const t=trash[Math.floor(Math.random()*trash.length)];await call(u,'st_pick',{z:t.z,n:t.n,g:t.g})}});
  every(10000,async()=>{const d=await call(u,'sh_poll',sh?{after:sh}:{});if(d&&d.l&&d.l.length)sh=d.l.at(-1).id});
  every(20000,()=>call(u,'chat_me'));every(beach?4000:20000,()=>call(u,'bt_sync',{s:u===1||u===6?0:-1}));
  if(beach)every(u%10===1?1800:4000,()=>call(u,'boat_sync',u%10===1&&Math.random()<.1?{op:'on',n:0}:{n:0}));
  if(chat){every(3000,async()=>{const d=await call(u,'chat_poll',ch?{after:ch}:{});if(d&&d.msgs&&d.msgs.length)ch=d.msgs.at(-1).id});every(25000,()=>call(u,'chat_send',{t:'부하 시험 말 '+u+' '+Math.floor(Math.random()*1e6)}))}
  const pad='x'.repeat(30);every(60000,()=>call(u,'save',{wr_pearl:String(Math.floor(rnd(0,999))),wr_pad:Array.from({length:900},()=>pad+Math.random().toString(36).slice(2,6)).join('')}))}
/* 2026-12-22 새 방식(TICK=1): 맵 알림 map_tick 하나에 작은 쓰레기 8초·외치기 10초·큰 쓰레기 4/20초·보트 4초·알림 20초를 실음, 받은 차림은 kv로 알려 다시 받지 않음 (index.html otX) */
function diver2(u){const chat=u%10===0,beach=u%5===1,busy=u%7===3;let x=rnd(150,350),y=beach?rnd(150,200):rnd(200,400),n=0,sh=0,ch=0,trash=[];const kv=new Map(),at={st:0,sh:0,bt:0,bo:0,me:0};
  every(chat||busy?5000:2500,async()=>{const a={x:r2(x),y:r2(y),d:'down',n};if(chat)a.b='chat';else if(busy)a.b='game';
    else if(Math.random()<.55){const w=[];for(let i=0;i<5;i++){x=Math.min(500,Math.max(20,x+rnd(-6,6)));y=Math.min(500,Math.max(20,y+rnd(-6,6)));w.push([r2(x),r2(y)])}a.w=w}
    else{a.a=Math.random()<.5?'sit':'wave';n++;if(a.a==='sit')a.s=[0,0,.12,.12]}
    const t=Date.now(),X={};if(t-at.st>7000){X.st=1;at.st=t}if(!chat&&!busy&&t-at.sh>10000){X.sh={after:sh||''};at.sh=t}if(t-at.bt>=(beach?3800:20000)){X.bt=u===1||u===6?0:-1;at.bt=t}
    if(beach&&u%10!==1&&t-at.bo>=3000){X.bo={n:0};at.bo=t}if(t-at.me>20000){X.me=1;at.me=t}
    a.kv=[...kv].map(([k,v])=>k+':'+v);const d=await call(u,'map_tick',{...a,xt:X});if(!d)return;
    if(d.m&&d.m.l)for(const q of d.m.l)if(q.v)kv.set(q.u,q.v);if(d.st&&d.st.s)trash=d.st.s;if(d.sh&&d.sh.l&&d.sh.l.length)sh=d.sh.l.at(-1).id});
  every(8000,async()=>{if(trash.length&&Math.random()<.08){const t=trash[Math.floor(Math.random()*trash.length)];await call(u,'st_pick',{z:t.z,n:t.n,g:t.g})}});
  if(beach&&u%10===1)every(1800,()=>call(u,'boat_sync',Math.random()<.1?{op:'on',n:0}:{n:0}));/* 출발 준비 중인 사람은 보트를 따로 1.8초마다 */
  if(chat){every(3000,async()=>{const d=await call(u,'chat_poll',ch?{after:ch}:{});if(d&&d.msgs&&d.msgs.length)ch=d.msgs.at(-1).id});every(25000,()=>call(u,'chat_send',{t:'부하 시험 말 '+u+' '+Math.floor(Math.random()*1e6)}))}
  const pad='x'.repeat(30);every(60000,()=>call(u,'save',{wr_pearl:String(Math.floor(rnd(0,999))),wr_pad:Array.from({length:900},()=>pad+Math.random().toString(36).slice(2,6)).join('')}))}
const pc=(a,p)=>a.length?a.sort((m,n)=>m-n)[Math.min(a.length-1,Math.floor(a.length*p))]:0;
const p0=await call(1,'ping');if(!p0||!p0.ok){console.log('시험용 서버 준비가 안 됐습니다:',R[0]);process.exit(1)}R.length=0;
for(let i=1;i<=N;i++)setTimeout(()=>{if(live())(process.env.TICK?diver2:diver)(i)},(i-1)/N*8000);every(60000,()=>call(1+Math.floor(Math.random()*N),'sh_send',{t:'시험 외치기 '+Math.floor(Math.random()*1e6)}));
while(live()){await wait(1000);const w=R.filter(r=>r.at>Date.now()-t00-15000),bad=w.filter(r=>r.e).length,sl=pc(w.filter(r=>!r.e).map(r=>r.t),.95);
  if(w.length>=30&&(bad/w.length>.05||sl>2000)){stop=`멈춤: 실패 ${(bad/w.length*100).toFixed(1)}% · 95% 응답 ${Math.round(sl)}ms`}}
const dur=(Date.now()-t00)/1000;for(let i=0;i<110&&fly;i++)await wait(100);
const row=(k,a)=>{const g=a.filter(r=>!r.e);return{기능:k,번:a.length,'초당':+(a.length/dur).toFixed(1),'보통 ms':Math.round(pc(g.map(r=>r.t),.5)),'95% ms':Math.round(pc(g.map(r=>r.t),.95)),'최대 ms':Math.round(pc(g.map(r=>r.t),1)),'서버 안 95% ms':Math.round(pc(g.map(r=>r.ms||0),.95)),실패:a.length-g.length,'받은 KB':Math.round(a.reduce((s,r)=>s+r.n,0)/1024)}};
const T=[row('모두',R),...[...new Set(R.map(r=>r.f))].map(f=>row(f,R.filter(r=>r.f===f)))];console.table(T);
const E={};for(const r of R)if(r.e||r.le)E[(r.e||'규칙:'+r.le)]=(E[r.e||'규칙:'+r.le]||0)+1;const mb=R.reduce((s,r)=>s+r.n,0)/1048576;
const S={인원:N,초:+dur.toFixed(0),결과:stop||'끝까지 완료','1명 1시간 받은 MB':+(mb/N/dur*3600).toFixed(2),'받은 MB':+mb.toFixed(2),오류:E};console.log(JSON.stringify(S));
fs.writeFileSync(cf.replace(/\.json$/,'')+`_결과_${N}명${process.env.TICK?"_새방식":""}.json`,JSON.stringify({S,T},null,1));fs.writeFileSync(cf.replace(/\.json$/,'')+`_기록_${N}명${process.env.TICK?"_새방식":""}.json`,JSON.stringify(R.map(r=>[r.at,r.f,Math.round(r.t),r.ms||0,r.e||r.le||''])));agent.destroy();process.exit(0);
