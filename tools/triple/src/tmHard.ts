import E,{type T} from './tmEngine.mjs'
/** 트리플매치 21단계부터의 판 (2026-12-27 대표 결정: '보통'): 뒤로 갈수록 장수·그림 종류·층이 함께 늘어남. 풀리는 순서를 먼저 정하고 그림을 붙이므로 모든 판은 아이템 없이 끝까지 풀 수 있음 */
export type Spec={tiles:number,kinds:number,layers:number,open:number,w:number,h:number}
const mix=(a:number[][],s:number)=>{let i=0;while(i<a.length-2&&s>a[i+1][0])i++;const [p,q]=[a[i],a[i+1]],t=Math.max(0,Math.min(1,(s-p[0])/(q[0]-p[0])));return p.map((v,j)=>v+(q[j]-v)*t)}
/** [단계, 장수, 그림 종류, 층, 한꺼번에 벌여 놓는 그림 수] */
export const CURVE=[[21,36,11,3,2.6],[50,48,14,4,3.2],[150,60,18,4,3.8],[300,72,21,5,4],[999,84,24,5,4.2]]
export function hardSpec(stage:number,harder=0):Spec{
 const [,n,k,l,o]=mix(CURVE,stage),hard=stage%10===0,wave=hard?0:((stage*7)%5-2)*3          // 판마다 조금씩 다르게
 const tiles=Math.round((hard?Math.min(n,stage<=30?33:stage<=40?42:60):n+wave)/3)*3
 return {tiles,kinds:Math.min(28,Math.floor(tiles/3),Math.round(k*tiles/n)+harder),layers:Math.round(l),open:Math.min(6,o+harder*.3),w:tiles<=42?6:7,h:tiles<=42?6:7}}
const OFF=[[0,0],[1,1],[1,0],[0,1],[1,1],[0,0]]
/** 판 하나. pick 번호가 같으면 늘 같은 판 */
export function buildHard(stage:number,sp:Spec,pick:number):{tiles:T[],solution:number[]}{
 const r=E.rng((stage*92821+pick*7919+1703)>>>0),{w,h}=sp,tiles:T[]=[],prof=E.profile(stage+pick%7)
 const want=[...Array(sp.layers)].map((_,z)=>1-z*.13),sum=want.reduce((a,b)=>a+b,0)
 const at=(z:number)=>{const [dx,dy]=OFF[z%6],out:{x:number,y:number,z:number,k:string,v:number}[]=[];for(let y=0;y<h-(dy?1:0);y++)for(let x=0;x<w-(dx?1:0);x++){const p={x:2*x+dx+9-w,y:2*y+dy+7-h,z,k:''};if(z&&!tiles.some(t=>t.z===z-1&&E.covers(p as T,t)))continue;out.push({...p,v:2.2*E.score(prof,x+dx/2,y+dy/2,w,h,z)+r()*.9})}return out.sort((a,b)=>b.v-a.v)}
 for(let z=0;z<sp.layers;z++){const n=z===sp.layers-1?sp.tiles-tiles.length:Math.round(sp.tiles*want[z]/sum);for(const {v,...p} of at(z).slice(0,n))tiles.push({...p,id:tiles.length} as T)}
 // 자리가 모자라면 아래층부터 채움
 for(let z=0;z<6&&tiles.length<sp.tiles;z++)for(const {v,...p} of at(z)){if(tiles.length>=sp.tiles)break;if(!tiles.some(t=>t.z===z&&t.x===p.x&&t.y===p.y))tiles.push({...p,id:tiles.length} as T)}
 if(tiles.length!==sp.tiles)throw Error('target size')
 // 그림 묶음: 종류를 고르게, 같은 그림의 묶음끼리는 떨어지게
 const kinds=E.shuffle(E.kinds.slice(0,sp.kinds),r),groups=sp.tiles/3,bag:string[]=[];while(bag.length<groups)bag.push(...E.shuffle(kinds,r));bag.length=groups
 // 푸는 순서대로 그림을 붙임: 쟁반은 6칸까지만 쓰고, open 만큼의 그림을 벌여 놓음
 const o=E.order(tiles,r),held:[string,number][]=[];let load=0,g=0
 for(const t of o){
  const canNew=g<groups&&load<=4&&!held.some(q=>q[0]===bag[g]),done=held.filter(q=>q[1]===2)
  const wantNew=canNew&&(!held.length||held.length<sp.open-r()*1.2)
  let q:[string,number]|undefined
  if(!wantNew&&held.length)q=load>=5&&done.length?done[Math.floor(r()*done.length)]:held[Math.floor(r()*held.length)]
  if(load>=6&&!(q&&q[1]===2))q=done[0]
  if(!q){if(!canNew){q=done[0]||held[0];if(!q)throw Error('fill')}else{q=[bag[g++],0];held.push(q)}}
  t.k=q[0];q[1]++;load++;if(q[1]===3){held.splice(held.indexOf(q),1);load-=3}
  if(load>=7)throw Error('fill')
 }
 if(held.length)throw Error('fill')
 // 특수 타일: 지금까지와 같은 단계에 (하트 3장·물음표 1장·얼음 1장)
 if(stage%10!==0){
  if(stage>=31&&stage%17===0){const k=bag[groups-1];let n=0;for(const t of o)if(t.k===k&&n<3){t.k='heart_bonus';n++}}
  if(stage>=51&&stage%3===0){const t=o.find((t,i)=>i>=3&&t.k!=='heart_bonus');if(t)t.special='mystery'}
  if(stage>=101&&stage%4===1){const c:Record<string,number>={};let mc=0;for(const t of o){if(mc>=3&&!t.special&&t.k!=='heart_bonus'){t.special='ice';t.unlockCount=3;break}c[t.k]=(c[t.k]||0)+1;if(c[t.k]===3){c[t.k]=0;mc++}}}
 }
 return {tiles,solution:o.map(t=>t.id)}
}
/** 번호 하나로 판을 정함: 뒤 한 자리(8가지)는 더 어렵게 하는 정도 */
export const hardBoard=(stage:number,no:number)=>buildHard(stage,hardSpec(stage,no%8),no>>3)
