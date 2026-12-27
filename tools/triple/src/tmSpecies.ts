import E from './tmEngine.mjs'
import {BASE,URI,ALL_IDS} from './species'
import {KOREA_FROM} from './scenes'
import {tmSceneOf} from './tmScenes'
/** 작게 보면 헷갈리는 생물끼리는 한 판에 하나만 */
const ALIKE=[['009','056','057','061','084','060','022','093'],['025','070','072','073','063','074'],['030','092','027'],['005','065','066'],['004','008'],['007','082'],['006','064'],['012','095','085'],['013','018','089','094','096'],['017','033','048'],['058','059','075','088','074'],['015','083'],['020','026','100','045'],['003','049','031'],['086','087','040','090'],['088','046','011'],['038','078','076','079'],['019','042'],['062','097','077'],['069','037','034'],['050','051','002','071','091'],['035','080'],['016','036','052'],['021','067'],['047','041'],['010','043','029'],['024','099'],['023','098']]
const group=new Map<string,number>();ALIKE.forEach((a,i)=>a.forEach(id=>{if(!group.has(id))group.set(id,i)}))
/** 단계의 타일 종류(k0…)마다 생물 번호를 붙임. 151단계 전에는 우리바다 생물이 나오지 않음 */
export function assign(kinds:string[],stage:number,turn:number):Record<string,string>{
 const r=E.rng(stage*7349+turn*104651+11),open=stage>=KOREA_FROM,korea=open&&!!tmSceneOf(stage)?.korea
 const B=E.shuffle(BASE.map(t=>t.id),r),U=E.shuffle(URI.map(t=>t.id),r)
 // 처음 단계는 알아보기 쉬운 생물부터
 const easy=['001','002','003','004','006','010','012','014','015','007','011','019','021']
 const pool=stage<=10?[...E.shuffle(easy,r),...B]:!open?B:korea?U.flatMap((u,i)=>[u,B[i]]).concat(B.slice(U.length)):E.shuffle([...B,...U],r)
 const pick:string[]=[],used=new Set<number>()
 for(const strict of [true,false])for(const id of pool){if(pick.length>=kinds.length)break;if(pick.includes(id))continue;const g=group.get(id);if(strict&&g!==undefined&&used.has(g))continue;if(g!==undefined)used.add(g);pick.push(id)}
 return Object.fromEntries(kinds.map((k,i)=>[k,pick[i]]))
}
export {ALL_IDS}
