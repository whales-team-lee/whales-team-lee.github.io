import type {T} from './tmEngine.mjs'
export type Side={n:number,tray:number[],gone:number[],triples:number,fulls:number,until:number,done:boolean}
export const LEAD:number,LOAD:number,CD:number,LIMIT:number,LOCK:number,GRACE:number,SYNC:number,TRAY:number,PACE:number,AWAY:number,WAIT:number,STAGES:number[]
export function boardOf(seed:number):T[]
export function side():Side
export function tapTile(b:T[],s:Side,id:number,now:number,slack?:number):'ok'|'match'|'full'|'wait'|'bad'
export function newRoom(code:string,seed:number):any
export function join(r:any,code:string,now:number,uid:string,tok:string,seed:number):any
export function act(r:any,tok:string,q:any,now:number):any
