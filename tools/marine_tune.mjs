// 단계마다 이길 비율 고르기. 쓰는 법: OUT=결과.jsonl node tools/marine_tune.mjs <src 폴더> 28 0/1  → q-sec 를 반올림해 stages.ts 의 TUNE 글자로 (M=0, 200단계는 대표가 해 본 세기라 0)
// 마린커넥트 난이도 재기. 쓰는 법: node tools/marine_level.mjs <풀어 놓은 marine-connect/src 폴더> 28 55,155,500
// 28 = 대표가 55단계를 깬 시간(초). 결과의 p50이 stages.ts usual()의 바탕. 사람의 성공률이 아니라 짐작값
// 대표님 속도에 맞춘 흉내. 한 쌍 = 손 움직임 r + 찾기 s*(보이는 타일/(이을 수 있는 쌍+1)). s는 55단계 평균이 T55가 되게 맞춤
import {pathToFileURL} from 'node:url'
const [,,D,T55='28',lv='55']=process.argv,I=f=>import(pathToFileURL(D+'/'+f+'.ts'))
const S=await I('stages'),E=await I('engine'),R=await I('rules')
const ids=Array.from({length:100},(_,i)=>String(i).padStart(3,'0'))
const rng=s=>()=>((s=(Math.imul(s,1664525)+1013904223)>>>0)/4294967296)
export function play(n,seed){ // 쌍마다 V/(A+1) 목록 (s와 상관없이 한 번만 풀어 둠)
 const g=rng(seed),run=S.stage(n,Math.floor(g()*1e6),ids),cov=R.decorate(run.proof,n);let b=run.board,q=[],mix=0,tap=0
 for(let j=0;b.length&&j<200;j++){
  const m=R.reveal(b,cov);if(m){tap++;if(!R.revealRandom(b,cov,m,run.rocks,g))return null;continue}
  const all=[...b,...run.rocks],pr=[];for(let i=0;i<b.length;i++)if(!cov.has(b[i]))for(let k=i+1;k<b.length;k++)if(!cov.has(b[k])&&b[i].id===b[k].id&&E.route(all,b[i],b[k]))pr.push([b[i],b[k]])
  if(!pr.length){if(!R.shuffle(b,cov,seed+j,run.rocks))return null;mix++;continue}
  const p=pr[Math.floor(g()*pr.length)];q.push(b.filter(t=>E.open(b,t)).length/(pr.length+1));R.impact(cov,p);b=b.filter(t=>!p.includes(t))
 }
 return {q,mix,tap,sec:run.seconds}
}
export const R0=.6
const gs=g=>Math.sqrt(-2*Math.log(g()+1e-9))*Math.cos(6.2832*g())
export function time(p,s,g,cut=0){const day=Math.exp(.12*gs(g));let t=p.mix*.8+p.tap*.45;for(const v of p.q.slice(cut))t+=R0+s*v*Math.exp(.6*gs(g)-.18)+(g()<.04?1.2:0);return t*day}
const boards=(n,k)=>{const o=[];for(let i=0;i<k;i++){const p=play(n,9179+i*7919+n*31);if(p)o.push(p);else o.bad=(o.bad||0)+1}return o}
const mean=(P,s)=>{const g=rng(7);let t=0;for(let i=0;i<400;i++)t+=time(P[i%P.length],s,g);return t/400}
const P55=boards(55,60);let lo=0,hi=5;for(let i=0;i<30;i++){const m=(lo+hi)/2;mean(P55,m)<+T55?lo=m:hi=m}const s=(lo+hi)/2
import fs from 'node:fs'
const [me,of]=lv.split('/').map(Number),spec=n=>n<=20?.95:S.isHard(n)?.5:n<=50?.9:n<=150?.75:.67
const have=new Set((process.env.SKIP?fs.readFileSync(process.env.SKIP,'utf8').trim().split('\n'):[]).map(l=>JSON.parse(l).n)),todo=[];for(let n=11;n<=999;n++)if(!have.has(n))todo.push(n);for(let i=me;i<todo.length;i+=of){const n=todo[i];const P=boards(n,40),g=rng(n+5),ts=[];for(let i=0;i<2000;i++)ts.push(time(P[i%P.length],s,g));ts.sort((a,b)=>a-b);const w=x=>ts.filter(t=>t<=x).length/ts.length,goal=S.isHard(n)?.5:n<=20?.95+0*n:spec(n);fs.appendFileSync(process.env.OUT,JSON.stringify({n,th:S.thick(n),pr:P[0].q.length,sec:P[0].sec,win:Math.round(w(P[0].sec)*100),goal,q:+ts[Math.floor(goal*2000)].toFixed(1),bad:P.bad||0})+'\n')}
