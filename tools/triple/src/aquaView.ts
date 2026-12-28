// 방명록 맨 위 대표 아쿠아리움 (2026-12-28 사용자): 수조만 그림. 게임 화면·소리·저장은 부르지 않음.
// 리조트(index.html gaShow)가 이 화면을 틀에 넣고 WR_AQ.show({n:수조 번호, f:{생물 번호:수}, t:밤})을 부름
import {Tank} from './aquarium'
import {aquaBg} from './scenes'
let off=false,last:string[]=[]
const held:(()=>void)[]=[]
class View extends Tank{swim(f:Parameters<Tank['swim']>[0]){if(off)held.push(()=>this.swim(f));else super.swim(f)}}
const host=document.getElementById('tank')!,tank=new View(host,.3)
/** 화면 밖이거나 다른 앱을 보는 동안에는 물고기와 물방울을 멈춤 */
const stop=(v:boolean)=>{if(v===off)return;off=v;for(const a of document.getAnimations())if(v)a.pause();else if(a.playState==='paused')a.play();if(!v)for(const f of held.splice(0))f()}
let seen=true
const check=()=>stop(!seen||document.hidden)
new IntersectionObserver(e=>{seen=e[e.length-1].isIntersecting;check()}).observe(host)
document.addEventListener('visibilitychange',check)
const MAX=60 // 한 번에 그리는 수: 많으면 종류마다 고르게 줄임
;(window as any).WR_AQ={get off(){return off},show(a:{n:number,f:Record<string,number>,t?:boolean}){
 host.style.backgroundImage='url('+aquaBg(a.n,!!a.t)+')'
 const f={...a.f},ids:string[]=[]
 for(let more=true;more&&ids.length<MAX;){more=false;for(const id of Object.keys(f).sort())if(f[id]>0&&ids.length<MAX){f[id]--;ids.push(id);more=true}}
 last=ids;tank.fill(ids);return ids.length
}}
// 화면을 돌리면 새 크기에 맞춰 다시 놓음 (바닥에 붙은 생물은 안 움직이므로)
let w=innerWidth;addEventListener('resize',()=>{if(innerWidth!==w){w=innerWidth;tank.fill(last)}})
