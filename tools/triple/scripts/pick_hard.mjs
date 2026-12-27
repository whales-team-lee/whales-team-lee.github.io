/* 트리플매치 21~999단계의 판 고르기: 단계마다 목표 성공률에 가까운 판 번호를 골라 src/tmHardPick.ts 를 만듦. 판을 만드는 곳은 src/tmHard.ts (장수·종류·층은 그 파일의 CURVE).
   쓰는 법: node --experimental-strip-types tools/triple/scripts/pick_hard.mjs [처음 단계] [끝 단계]   (정한 범위만 다시 고르고 나머지는 그대로 둠)
   성공률은 두 수 앞을 보는 흉내를 40번 돌린 값. 사람의 성공률이 아니라 판끼리 견주는 숫자. 고른 판은 모두 아이템 없이 끝까지 풀 수 있음 */
import fs from 'node:fs';import os from 'node:os';import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
import E from '../src/tmEngine.mjs';import {hardBoard} from '../src/tmHard.ts'
/* ===== 난이도 숫자: 여기만 고치고 다시 돌리면 됨 (목표 성공률 %) ===== */
const ramp=(n,a,b)=>a+(b-a)*(n-21)/29
export const goal=n=>n%10===0?(n<50?ramp(n,90,60):50):n<=50?ramp(n,97,85):n<=150?75:67
/* ---- 흉내: 사람처럼 보이는 타일만 알고 몇 수 앞을 봄 ---- */
const G=6
export function solver(tiles){
 const n=tiles.length,kinds=[...new Set(tiles.map(t=>t.k))],K=tiles.map(t=>kinds.indexOf(t.k)),up=tiles.map(t=>tiles.flatMap((u,j)=>E.covers(u,t)?[j]:[])),dn=tiles.map(t=>tiles.flatMap((u,j)=>E.covers(t,u)?[j]:[]))
 const smp=tiles.map((t,i)=>{const o=[];for(let a=0;a<G;a++)for(let b=0;b<G;b++){const px=t.x*.51+(a+.5)/G,py=t.y*.525+(b+.5)/G*1.02;o.push(up[i].filter(j=>{const u=tiles[j];return px>u.x*.51&&px<u.x*.51+1&&py>u.y*.525&&py<u.y*.525+1.02}))}return o})
 const vis=(live,i)=>{let c=0;for(const s of smp[i])if(!s.some(j=>live[j]))c++;return c/(G*G)},kn=kinds.length
 const play=(seed,{depth=4,width=6,noise=3,see=.2}={})=>{
  const r=E.rng(seed),live=new Uint8Array(n).fill(1),cov=Int16Array.from(up,a=>a.length),held=new Uint8Array(kn);let load=0,left=n,mc=0
  const mys=tiles.map(t=>t.special==='mystery'),ice=tiles.map(t=>t.special==='ice'?t.unlockCount||3:0)
  while(left){
   const known=new Uint8Array(n);for(let i=0;i<n;i++)if(live[i]&&!mys[i]&&vis(live,i)>=see)known[i]=1
   const ev=s=>{ // 클수록 좋음
    if(s.load>=7)return -1e5
    let v=s.m*26+s.e-s.load*s.load*1.7
    const best=Array.from({length:kn},()=>[])
    for(let i=0;i<n;i++)if(s.live[i]&&known[i]&&s.cov[i]<=4)best[K[i]].push(s.cov[i])
    for(let k=0;k<kn;k++){if(!s.held[k])continue;const need=3-s.held[k],b=best[k].sort((a,c)=>a-c);let c=0;for(let q=0;q<need;q++)c+=q<b.length?b[q]:6;v-=Math.min(c,9)*2.2;if(s.held[k]===2)v+=3}
    let open=0;for(let i=0;i<n;i++)if(s.live[i]&&!s.cov[i])open++
    return v+Math.min(open,12)*.8+r()*noise}
   let beam=[{live,cov,held,load,m:0,mc,first:-1,v:0,e:0}],bestF=-1,bestV=-1e9
   for(let d=0;d<depth&&beam.length;d++){
    const nx=[],seen=new Set()
    for(const s of beam)for(let i=0;i<n;i++){
     if(!s.live[i]||s.cov[i]||ice[i]>s.mc||!known[i]&&d)continue
     const q={live:s.live.slice(),cov:s.cov.slice(),held:s.held.slice(),load:s.load,m:s.m,mc:s.mc,e:s.e,first:s.first<0?i:s.first}
     q.live[i]=0;for(const j of dn[i])q.cov[j]--
     if(!known[i])q.load++;else{q.held[K[i]]++;q.load++;if(q.held[K[i]]===3){q.held[K[i]]=0;q.load-=3;q.m++;q.mc++;q.e+=(depth-d)*5}}
     q.e-=q.load*q.load*.25;if(q.load>=7)continue
     const key=q.first+'|'+q.live.join('');if(seen.has(key))continue;seen.add(key)
     q.v=ev(q);nx.push(q)}
    if(!nx.length)break
    nx.sort((a,b)=>b.v-a.v);beam=nx.slice(0,width)
    if(beam[0].v>-9e4&&(d===depth-1||beam[0].v>=bestV)){bestV=beam[0].v;bestF=beam[0].first}}
   if(bestF<0){const a=[];for(let i=0;i<n;i++)if(live[i]&&!cov[i]&&ice[i]<=mc)a.push(i);if(!a.length)return n-left;bestF=a[0]}
   const i=bestF;live[i]=0;left--;for(const j of dn[i])cov[j]--;held[K[i]]++;load++;if(held[K[i]]===3){held[K[i]]=0;load-=3;mc++}
   if(load>=7)return n-left}
  return n}
 return {n,play}}
export const rate=(f,N)=>{let w=0;for(let i=0;i<N;i++)w+=f(731+i*4297)?1:0;return Math.round(w/N*100)}
export function choose(n,tries=16){
 const g=goal(n),c=[];let base=n<50?1:4
 for(let q=1;q<=tries;q++){const no=q*8+base;let b;try{b=hardBoard(n,no)}catch{continue}if(!E.simulate(b).ok)continue
  const s=solver(b.tiles),w=rate(x=>s.play(x,{depth:2,width:8})===s.n,16);c.push([Math.abs(w-g),no,b,s])
  if(w>g+8)base=Math.min(7,base+1);else if(w<g-8)base=Math.max(0,base-1)
  if(c.filter(x=>x[0]<=7).length>=3)break}
 c.sort((a,b)=>a[0]-b[0]);let best=null
 // 깊이 보는 흉내가 더 못 풀면(운에 맡기는 판) 벌점
 for(const [,no,b,s] of c.slice(0,tries>16?8:3)){const w=rate(x=>s.play(x+77,{depth:2,width:8})===s.n,40),d=rate(x=>s.play(x+5,{depth:4,width:16})===s.n,8),pen=Math.abs(w-g)+(d<w?40+(w-d):0);if(!best||pen<best.pen)best={n,no,g:Math.round(g),w,d,pen:Math.round(pen),t:b.tiles.length,k:new Set(b.tiles.map(t=>t.k)).size,z:Math.max(...b.tiles.map(t=>t.z))+1};if(pen<=6)break}
 if(tries===16&&(!best||best.pen>10)){const m=choose(n,36);if(m&&(!best||m.pen<best.pen))return m}   // 목표에서 멀면 더 찾음
 return best}
if(!isMainThread){for(const n of workerData)parentPort.postMessage(choose(n))}
else if(process.argv[1]?.endsWith('pick_hard.mjs')){
 const from=+process.argv[2]||21,to=+process.argv[3]||999,W=Math.max(2,Math.min(8,os.cpus().length-5)),all=[];for(let n=from;n<=to;n++)all.push(n)
 const F=new URL('../src/tmHardPick.ts',import.meta.url),{PICK}=await import(F).catch(()=>({PICK:{}})),out={...PICK},log=[]
 await Promise.all(Array.from({length:W},(_,i)=>new Promise((ok,no)=>{const w=new Worker(new URL(import.meta.url),{workerData:all.filter((_,j)=>j%W===i)});w.on('message',m=>{if(m){out[m.n]=m.no;log.push(m);if(process.argv[4])fs.appendFileSync(process.argv[4],JSON.stringify(m)+'\n')}});w.on('error',no);w.on('exit',ok)})))
 fs.writeFileSync(F,`/** 21단계부터 단계마다 고른 판 번호 '단계:번호'. scripts/pick_hard.mjs 가 만듦 — 직접 고치지 말 것 */\nexport const PICK:Record<number,number>=Object.fromEntries((\n${Object.keys(out).map(Number).sort((a,b)=>a-b).map(n=>n+':'+out[n]).join(' ').match(/.{1,180}(?: |$)/g).map(x=>' '+JSON.stringify(x)).join('+\n')}\n).trim().split(' ').map(x=>x.split(':').map(Number)))\n`)
 console.log('고른 단계',log.length,'목표에서 10 넘게 벗어난 단계',log.filter(p=>p.pen>10).length,'못 고른 단계',all.filter(n=>!out[n]).join()||'없음')}
