// 수조(aquarium.ts)와 움직임 엔진(aquaAlive.ts)을 잇는 곳. 한 화면의 수조들이 WebGL 판 하나를 함께 씀.
// 지금 그림(img)으로 먼저 놓고, 그림이 준비되면 움직이는 그림으로 바꿔 끼움. 안 되면 img 그대로.
import {Stage,KINDS,type Alive} from './aquaAlive'
export type LiveFish={el:HTMLElement,img:HTMLElement,alive:boolean,s?:number,a?:Alive|null,mv?:Animation}
type T={host:HTMLElement,fish:LiveFish[],over?:()=>boolean}
type Wait={t:T,f:LiveFish,img:HTMLImageElement}
const mq=matchMedia('(prefers-reduced-motion: reduce)'),tanks=new Map<T,boolean>() // 수조 → 화면에 보이는지
let st:Stage|null=null,made=0,level=0,raf=0,last=0,wait:Wait[]=[],tidy=false
const io=new IntersectionObserver(es=>{for(const e of es)for(const t of tanks.keys())if(t.host===e.target)tanks.set(t,e.isIntersecting);look()})
const shown=(t:T)=>!!tanks.get(t)&&!t.over?.()
/** 화면이 다시 보일 때(돌아옴·가린 창이 닫힘): 지금 그림으로 있던 생물을 다시 움직이게 */
export function look(){for(const t of tanks.keys())if(shown(t))for(const f of t.fish)if(!f.a&&f.img instanceof HTMLImageElement)wake(t,f,f.img);kick()}
const kick=()=>{if(!raf&&!mq.matches){last=performance.now();raf=requestAnimationFrame(loop)}}
/** 쓸 수 있는 판. 끊긴 뒤 수조를 다시 채우면 새로 만들되 세 번까지만 */
const stage=()=>{if(st&&!st.ok&&st.gl&&level<4&&made<4){st.free();st=null}if(!st){st=new Stage();st.level=level;made++}return st.ok?st:null}
/** 수조에 넣은 생물을 움직이는 그림으로 (그림을 다 받은 뒤) */
export function wake(t:T,f:LiveFish,img:HTMLImageElement){
 if(!KINDS[f.el.dataset.id!])return
 if(!tanks.has(t)){tanks.set(t,true);io.observe(t.host)}
 if(mq.matches)return // 수조는 적어 두었다가 '동작 줄이기'를 끄면 움직임
 const go=()=>{if(f.alive&&!wait.some(w=>w.f===f)){wait.push({t,f,img});kick()}}
 if(img.complete&&img.naturalWidth)go();else img.addEventListener('load',go,{once:true})
}
/** 수조를 비운 뒤 */
export function rest(t:T){tanks.delete(t);io.unobserve(t.host);wait=wait.filter(w=>w.t!==t);st?.sweep();st?.small()}
function swap({t,f,img}:Wait){
 if(!f.alive||!f.el.isConnected||f.a)return
 const g=stage();if(!g)return
 if(g.full())for(const o of tanks.keys())if(!shown(o))g.drop(o.fish.flatMap(x=>x.a??[])) // 가려진 수조의 자리를 내줌
 const box=document.createElement('div'),s=f.s!
 const a=g.add(f.el.dataset.id!,img,s,()=>{f.a=null;img.style.transform=box.style.transform;box.replaceWith(img);f.img=img});if(!a){if(g.again(f.el.dataset.id!))setTimeout(()=>{if(tanks.has(t))wake(t,f,img)},500);return}
 // 누르는 범위와 돌아서는 모습은 img와 같게: 같은 크기의 상자가 돌고, 움직이는 그림은 그 안에서 넘쳐 보이기만 함
 box.style.cssText=`position:relative;width:${s}px;height:${s}px;transition:transform .8s ease-in-out`;box.style.transform=img.style.transform
 a.el.style.position='absolute';a.el.style.left=a.el.style.top='0';a.el.style.pointerEvents='none'
 box.append(a.el);img.replaceWith(box);f.img=box;f.a=a
}
/** '동작 줄이기'를 켠 동안: 모두 지금 그림 */
function calm(){wait=[];st?.clear();st?.free()}
function loop(now:number){
 raf=0;if(mq.matches)return calm()
 const raw=(now-last)/1000;last=now
 // 처음 넣을 때 한꺼번에 준비하면 멈칫하므로 한 장에 조금씩
 for(const t0=performance.now();wait.length&&performance.now()-t0<6;){const i=wait.findIndex(w=>shown(w.t));if(i<0)break;const w=wait.splice(i,1)[0];try{swap(w)}catch{}tidy=true}
 if(tidy&&!wait.length){tidy=false;st?.trim()}
 let on=wait.some(w=>shown(w.t))
 for(const t of tanks.keys()){const v=shown(t);for(const f of t.fish){const a=f.a;if(!a)continue;a.on=v;if(!v)continue;on=true
  // 지금 얼마나 빨리 가는 중인지 (0 쉼 ~ 1): 이동 애니메이션의 진행에서 셈
  const m=f.mv,p=m?.playState==='running'?m.effect?.getComputedTiming().progress:null;a.want=p==null||p<=0||p>=1?0:Math.min(1,1.5*Math.sin(Math.PI*p))}}
 if(st?.ok){st.frame(raw);level=Math.max(level,st.level)}
 if(on||st?.list.some(a=>a.on&&a.el.isConnected))raf=requestAnimationFrame(loop) // 뒤쪽은 빠져나가는 중인 마지막 생물
}
mq.addEventListener('change',()=>mq.matches?calm():look())
// 다른 앱을 보는 사이 끊겼으면 돌아왔을 때 다시 움직이게
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&st&&!st.ok&&level<4)look()})
addEventListener('pageshow',e=>{if(e.persisted)look()})
// 화면을 떠나면 판을 바로 돌려줌 (여러 번 여닫아도 쌓이지 않게)
addEventListener('pagehide',()=>{if(!st)return;st.off();st=null;made=0})
