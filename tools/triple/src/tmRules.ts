import E,{type T} from './tmEngine.mjs'
import {hardBoard} from './tmHard.ts'
import {PICK} from './tmHardPick.ts'
/** 새로 만든 판을 쓰는 단계인지 (21단계부터, tmHard.ts). 1~20단계는 원래 배치 */
export const isNew=(n:number)=>!!PICK[n]
export type Game={board:T[],tray:T[],history:T[],matchKinds:Record<string,number>,matchCount:number,continued:number}
export const TRAY=7
/** 한 판 제한: 아이템은 네 가지 합쳐서, 이어하기는 진주·광고 합쳐서 */
export const ITEM_MAX=2,CONTINUE_MAX=1
/** 막혔을 때 공짜로 다시 섞어 주는 마지막 단계 (2026-12-27 대표 결정: 21단계부터는 없음) */
export const FREE_MIX=20
/** 시간 제한이 있는 어려운 판(10단계마다)에서 이어할 때: 섞지 않고 3장만 돌려놓음. 시간이 다 됐으면 30초 더, 쟁반이 찼으면 남은 시간 그대로(10초보다 적게 남았으면 10초) */
export const CONTINUE_MS=30000,CONTINUE_LOW=10000
export const isTimed=(n:number)=>n%10===0&&n>=10&&n<=990
export const timeLimit=(n:number)=>n<=24?30:n<=30?45:n<=42?60:90
export const legal=(g:Game,t:T)=>E.legal(t,g.board,g.matchKinds,g.matchCount)
/** old: 홈의 타임어택은 옛 배치로 (옛 최고 기록과 견주려고) */
export function newGame(stage:number,old=false):Game{const b=!old&&isNew(stage)?hardBoard(stage,PICK[stage]):E.build(stage,isTimed(stage),false,isTimed(stage));return {board:b.tiles,tray:[],history:[],matchKinds:{},matchCount:0,continued:0}}
const clone=(g:Game):Game=>JSON.parse(JSON.stringify(g))
/** 같은 그림끼리 붙여 놓기 */
export function sortTray(a:T[]){const seq=[...new Set(a.map(t=>t.k))];a.sort((x,y)=>seq.indexOf(x.k)-seq.indexOf(y.k))}
/** 타일을 쟁반으로. 3개가 모이면 그 3개를 돌려줌 */
export function pick(g:Game,t:T):T[]{
 g.board=g.board.filter(u=>u.id!==t.id);g.tray.push(t);g.history.push(t);sortTray(g.tray)
 const same=g.tray.filter(u=>u.k===t.k)
 if(same.length<3)return []
 const three=same.slice(0,3);g.tray=g.tray.filter(u=>!three.includes(u));g.history=[]
 g.matchKinds[t.k]=(g.matchKinds[t.k]||0)+1;g.matchCount++
 return three
}
function solvePath(g:Game,seed=1,forced:number[]|null=null){
 const c=clone(g),r=E.rng(seed),path:number[]=[]
 while(c.board.length){
  if(c.tray.length>=TRAY)return null
  const avail=c.board.filter(t=>legal(c,t));if(!avail.length)return null
  const held=E.counts(c.tray),vis=E.counts(avail)
  const t=forced?avail.find(x=>x.id===forced[path.length]):avail.map(x=>({x,v:(held[x.k]===2?1000:0)+(vis[x.k]>=3-(held[x.k]||0)?100:0)+(held[x.k]||0)*25+vis[x.k]*5+c.board.filter(y=>E.covers(x,y)).length*4+r()*15-(c.tray.length>=5&&!held[x.k]?120:0)})).sort((a,b)=>b.v-a.v)[0].x
  if(!t)return null
  path.push(t.id);pick(c,t);if(c.tray.length>=TRAY)return null
 }
 return c.tray.length?null:path
}
export function verified(g:Game,tries=8){for(let i=0;i<tries;i++)if(solvePath(g,731+i*429))return true;return false}
/** 섞기: 풀 수 있는 배치로만 */
export function safeShuffle(g:Game){
 if(!g.board.some(t=>t.special)){
  for(let n=0;n<6;n++){const seed=8197+Math.floor(Math.random()*90000),c=clone(g),path=E.order(c.board,E.rng(seed)).map(t=>t.id)
   if(E.repair(c.board,c.tray,[],E.rng(seed))&&solvePath(c,1,path)){g.board=c.board;g.history=[];return true}}
  return false
 }
 for(let n=0;n<24;n++){const seed=8197+Math.floor(Math.random()*90000),c=clone(g),path=E.order(c.board,E.rng(seed)).map(t=>t.id)
  if(E.repair(c.board,c.tray,[],E.rng(seed))&&solvePath(c,1,path)){for(const t of c.board)if(t.k==='heart_bonus')delete t.special;g.board=c.board;g.history=[];return true}}
 const labels=g.board.filter(t=>!t.special).map(t=>t.k),salt=Math.floor(Math.random()*90000)
 for(let i=0;i<10;i++){const c=clone(g),p=E.shuffle(labels,E.rng(661+i*731+salt));let n=0;for(const t of c.board)if(!t.special)t.k=p[n++];if(verified(c,3)){g.board=c.board;g.history=[];return true}}
 return false
}
export function undo(g:Game){const t=g.history[g.history.length-1];if(!t||!g.tray.some(u=>u.id===t.id))return null;g.tray=g.tray.filter(u=>u.id!==t.id);g.board.push(t);g.history.pop();return t}
export const erasable=(g:Game,t:T)=>t.special!=='mystery'&&!(t.special==='ice'&&E.specialLocked(t,g.board,g.matchKinds,g.matchCount))
/** 고른 타일과 같은 그림을 3개 단위로 없앰. 없앤 뒤에도 풀 수 있을 때만 */
export function removal(g:Game,selected:T[]):{game:Game,ids:number[]}|null{
 if(!selected.length)return null
 const chosen=E.counts(selected);let first:{game:Game,ids:number[]}|null=null;const t0=performance.now()
 for(let attempt=0;attempt<16;attempt++){
  const ids=new Set(selected.map(t=>t.id)),groups:Record<string,number>={}
  for(const [k,n] of Object.entries(chosen)){
   const need=Math.ceil(n/3)*3-n
   let pool=[...g.board,...g.tray].filter(t=>t.k===k&&!ids.has(t.id)&&erasable(g,t))
   if(!attempt)pool.sort((a,b)=>Number(legal(g,b))-Number(legal(g,a))||b.z-a.z);else pool=E.shuffle(pool,E.rng(781+attempt*541))
   if(pool.length<need)return null
   pool.slice(0,need).forEach(t=>ids.add(t.id));groups[k]=(n+need)/3
  }
  const c=clone(g);c.board=c.board.filter(t=>!ids.has(t.id));c.tray=c.tray.filter(t=>!ids.has(t.id));c.history=[]
  for(const [k,n] of Object.entries(groups)){c.matchKinds[k]=(c.matchKinds[k]||0)+n;c.matchCount+=n}
  if(verified(c,8))return {game:c,ids:[...ids]}
  first??={game:c,ids:[...ids]};if(performance.now()-t0>40)break
 }
 return first   // 어려운 판은 자동 풀이가 못 풀 때가 많음. 같은 그림 3장을 없애는 것은 판을 더 나쁘게 하지 않으므로 그대로 씀
}
export function bomb(g:Game){for(let n=Math.min(3,g.tray.length);n>=1;n--){const p=removal(g,g.tray.slice(0,n));if(p)return p}return null}
/** 이어하기: 쟁반의 뒤 3개를 판으로 돌려놓음 (한 판 CONTINUE_MAX번까지). 보통 판은 풀 수 있게 섞고, hard(10단계마다의 어려운 판)는 섞지 않음(2026-12-27 대표 결정)
 * time: 시간만 다 된 것이면 판은 그대로. 이미 막힌 판이면 똑같이 3개를 돌려놓음 */
export function continued(g:Game,hard=false,time=false):Game|null{
 if(g.continued>=CONTINUE_MAX)return null
 const c=clone(g);c.history=[];c.continued++
 if(time&&c.tray.length<TRAY&&!stuck(c))return c
 c.board.push(...c.tray.splice(-3))
 if(hard)return c
 if(c.board.some(t=>t.special))return verified(c,12)||safeShuffle(c)?c:null
 return safeShuffle(c)?c:null
}
export const stuck=(g:Game)=>g.board.length>0&&(g.board.some(t=>t.special)?!g.board.some(t=>legal(g,t)):!E.immediateMatchPossible(g.board,g.tray,[]))
