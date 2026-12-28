/** 트리플매치 대전 통신: 리조트(parent.WR_TM)를 거쳐 대전 서버 tm-match로. 리조트 밖에서 열리면 대전 서버가 없음 */
export type Session={token:string,code:string,demo:boolean}
export const KEY='whales:tmarena:resume:v1'
/** 하던 경기가 있을 때 열린 다른 방의 초대 코드: 그 경기가 끝나거나 나가면 이 방으로 (tmArena.ts 끝부분) */
export const INV='tm:invite'
/** 2026-12-28 2차 감사: 늦게 닿은 말을 서버가 가려내게 붙임. g = 마지막으로 본 준비 번호, w = 이 화면을 연 번호(연 시각, 앞 번호보다는 늘 크게). 2026-12-28: 저장(sessionStorage)이 지워지거나 막혀도 1로 돌아가 서버가 계속 거절하지 않게 */
let G:number|undefined,GT=0
const W=(()=>{let n=Date.now();try{n=Math.max(n,(+sessionStorage.getItem('tm:w')!||0)+1);sessionStorage.setItem('tm:w',String(n))}catch{}return n})()
export async function api(d:object):Promise<any>{const R=(parent as any).WR_TM;if(!R)throw Error('net');const r=await R.api({g:G,w:W,...d});if(r?.g!==undefined&&r.t>=GT){G=r.g;GT=r.t}return r}
/** 진주 묻기. 인터넷 문제(net)로 답을 못 받으면 두 번까지 더 물음. 서버는 한 경기에 한 번만 셈하고, 다시 물으면 처음 정한 결과를 그대로 돌려줌 */
export async function pay(token:string,gap=[800,2000]):Promise<any>{for(let n=0;;n++){let r:any;try{r=await (parent as any).WR_TM?.pay?.(token)}catch{r={e:'net'}}if(r?.e!=='net'||n>=gap.length)return r??null;await new Promise(k=>setTimeout(k,gap[n]))}}
/** 이 휴대폰의 진주 장부(서버에 저장하지 않음): got = 이미 더한 경기, owe = 아직 확실한 답을 못 받은 경기[번호표, 처음 적은 시각]. 서버는 결과를 이틀 둠 */
const BOX='tm:pays:v1',box=():{got:string[],owe:[string,number][]}=>{let b:any;try{b=JSON.parse(localStorage.getItem(BOX)||'{}')}catch{}return {got:b?.got||[],owe:(b?.owe||[]).filter((x:any)=>Date.now()-x[1]<172800000)}}
export const owed=()=>box().owe.map(x=>x[0])
const put=(b:any)=>{try{localStorage.setItem(BOX,JSON.stringify(b));return true}catch{return false}}
/** 진주를 받아 지갑에 더함(add). 새로 고침·다시 들어옴·다시 묻기로 같은 결과를 또 받아도 한 번만 더함.
 *  묻기 전에 owe에 먼저 적음: 묻는 도중 앱을 닫아도 대전 방에 다시 들어오면 물음. none(다른 계정이거나 결과가 아직 없음)·login은 확실한 답이 아니므로 남겨 둠 */
export async function settle(token:string,add:(n:number)=>void,gap?:number[]):Promise<any>{
 const o=box();if(!o.got.includes(token)&&!o.owe.some(x=>x[0]===token)){o.owe=[...o.owe,[token,Date.now()] as [string,number]].slice(-10);put(o)}
 const r=await pay(token,gap),b=box(),had=b.got.includes(token)
 if(had||r&&!['net','none','login'].includes(r.e))b.owe=b.owe.filter(x=>x[0]!==token)
 if(r?.ok&&!had)b.got=[...b.got,token].slice(-50)
 if(!put(b))return {e:'net'}   // 장부를 못 적으면 더하지 않음
 if(r?.ok&&!had&&r.p>0)add(r.p)
 return r
}
