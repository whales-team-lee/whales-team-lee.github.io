import {change,read} from './wallet'
import {limit,type RecordBook} from './stages'
/** 트리플매치 저장. 하트·진주·생물(아쿠아리움)은 마린커넥트와 같은 지갑을 씀 */
export const ITEMS=['tm_undo','shuffle','tm_eraser','bomb'],ITEM_PRICE=[2,3,5,8],ITEM_NAMES=[['되돌리기','Undo'],['섞기','Shuffle'],['지우개','Eraser'],['폭탄','Bomb']]
const get=<A>(k:string,d:A):A=>{try{return JSON.parse(localStorage.getItem(k)||'null')??d}catch{return d}}
const put=(k:string,v:unknown)=>{try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}}
export const book=()=>get<RecordBook>('whales:triple:solo:v1',{})
export const saveBook=(b:RecordBook)=>put('whales:triple:solo:v1',b)
export const reached=(b=book())=>{let n=1;while(n<limit&&b[n]?.stars)n++;return n}
export const items=()=>get<number[]>('whales:triple:items:v1',[3,3,3,3])
export function addItem(i:number,n:number){const a=items();if(a[i]+n<0)return false;a[i]+=n;return put('whales:triple:items:v1',a)}
export const times=()=>get<Record<string,number>>('whales:triple:ta:v1',{})
export function saveTime(stage:number,ms:number){const t=times();if(t[stage]&&t[stage]<=ms)return false;t[stage]=ms;put('whales:triple:ta:v1',t);return true}
export const clockText=(ms:number)=>{ms=Math.max(0,Math.floor(ms));return String(Math.floor(ms/60000)).padStart(2,'0')+':'+String(Math.floor(ms/1000)%60).padStart(2,'0')+'.'+String(ms%1000).padStart(3,'0')}
/** 하루 미션 (웨일스퍼즐 V08.6 값 그대로, 한국 시간 0시에 새로 시작) */
export type Daily={day:string,wins:number,discoveries:number,claimed:Record<string,boolean>}
export const MISSIONS=[{id:'win3',key:'wins',goal:3,pearls:5,items:2,ko:'스테이지 3회 성공',en:'Clear 3 stages'},{id:'win5',key:'wins',goal:5,pearls:5,items:3,ko:'스테이지 5회 성공',en:'Clear 5 stages'},{id:'discover1',key:'discoveries',goal:1,pearls:5,items:0,ko:'생물 1마리 만나기',en:'Meet 1 creature'}] as const
const today=()=>new Date(Date.now()+32400000).toISOString().slice(0,10)
export function daily():Daily{const d=get<Daily|null>('whales:triple:daily:v1',null);return d&&d.day===today()?d:{day:today(),wins:0,discoveries:0,claimed:{}}}
export function dailyEvent(key:'wins'|'discoveries'){const d=daily();d[key]++;put('whales:triple:daily:v1',d)}
export const missionReady=()=>{const d=daily();return MISSIONS.some(m=>!d.claimed[m.id]&&d[m.key]>=m.goal)}
export function claim(id:string):number[]|null{
 const d=daily(),m=MISSIONS.find(x=>x.id===id);if(!m||d.claimed[id]||d[m.key]<m.goal)return null
 d.claimed[id]=true;put('whales:triple:daily:v1',d);change(w=>{w.pearls+=m.pearls})
 const got=[0,0,0,0];for(let i=0;i<m.items;i++){const k=Math.floor(Math.random()*4);got[k]++;addItem(k,1)}
 return got
}
/** 하트 타일: 단계마다 한 번만 */
const heartKey=(stage:number)=>'tm:v1:'+stage+':heart'
export const heartTaken=(stage:number)=>!!read().claimed[heartKey(stage)]
export function takeHeart(stage:number){return change(w=>{const k=heartKey(stage);if(w.claimed[k])return false;w.claimed[k]=true;w.hearts++;return true})}
export type Loot={id:string,count:number}
/** 처음 깼을 때만: 진주 2 · 5단계마다 생물 1 · 끝자리 3·8 단계 아이템 1 */
export function firstClear(stage:number,onBoard:string[],pool:string[],met:Set<string>):Loot[]{
 const loot:Loot[]=[{id:'pearl',count:2}]
 change(w=>{w.pearls+=2;w.claimed['tm:v1:'+stage+':pearl']=true})   // 받은 기록(tm:v1:단계:이름): 서버가 확인할 때 씀
 if(stage%5===3){const i=Math.floor(Math.random()*4);addItem(i,1);loot.push({id:ITEMS[i],count:1});change(w=>{w.claimed['tm:v1:'+stage+':'+ITEMS[i]]=true})}
 if(stage%5===0){
  const a=onBoard.filter(id=>!met.has(id)),b=pool.filter(id=>!met.has(id)),from=a.length?a:b.length?b:onBoard,id=from[Math.floor(Math.random()*from.length)]
  change(w=>{w.owned??={};w.owned[id]=(w.owned[id]||0)+1;w.claimed['tm:v1:'+stage+':'+id]=true});loot.push({id,count:1});dailyEvent('discoveries')
 }
 return loot
}
export const metIds=()=>{let m:string[]=[];try{m=JSON.parse(localStorage.getItem('whales:dex:met')||'[]')}catch{};const o=read().owned||{};return new Set([...m,...Object.keys(o).filter(k=>o[k]>0)])}
