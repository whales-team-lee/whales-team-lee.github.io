// @ts-ignore 글자로 받아 shadow DOM에 넣음
import css from './tmAd.css?inline'
import {resort,tr} from './wallet'
/** 짧은 광고 (2026-12-27 대표). 마린커넥트와 트리플매치가 함께 씀. 휴대폰 세로만.
 *  화면 전체(fullAd): 하트 받기·+30초·이어하기 — 5초 뒤 X를 눌러 닫으면 보상 한 번.  가운데 카드(between): 판이 끝나고 다음으로 넘어갈 때 3판마다.
 *  운영전고칠것: 그림(ui/ad_full·ad_card)·글·주소는 모두 예시 → 실제 광고로. 강습 안내 주소가 정해지면 '준비중' 대신 연결 */
const SEC=5,EVERY=3,DAY=10,KEY='mc_ads'   // 규칙 docs/진주경제_상점.md 5장. KEY는 이 기기에만(회원 기록으로 보내지 않는 이름)
const pic=(f:string)=>'./ui/'+f+'.webp'
/** 광고 단추가 나올 때 그림을 미리 받음 */
export const preAd=()=>{new Image().src=pic('ad_full')}
function open(kind:string,html:string,paint:(d:HTMLElement,left:number)=>void,done:()=>void){
 const d=document.createElement('dialog');d.id='ad';d.tabIndex=-1;d.setAttribute('aria-label',tr('광고','Ad'))
 d.style.cssText='position:fixed;inset:0;width:100%;height:100dvh;max-width:none;max-height:none;margin:0;padding:0;border:0;border-radius:0;outline:0;box-shadow:none;background:#0a1a2e;overflow:hidden;animation:none;transform:none'.replace(/;|$/g,'!important;')
 const host=document.createElement('div');host.style.cssText='position:absolute;inset:0';d.append(host)
 const w=document.createElement('div');w.className='adv '+kind;w.innerHTML=html;const st=document.createElement('style');st.textContent=css;host.attachShadow({mode:'open'}).append(st,w)
 const shut=w.querySelector<HTMLButtonElement>('.shut')!;shut.disabled=true
 let left=SEC,last=performance.now(),over=false
 const end=()=>{if(over||left>0)return;over=true;d.close();d.remove();done()}
 const tick=(now:number)=>{   // 새 창으로 나가 있는 동안에는 줄지 않음
  if(over)return
  if(!document.hidden)left=Math.max(0,left-Math.min(.25,Math.max(0,(now-last)/1000)))
  last=now;paint(w,left);if(left>0)requestAnimationFrame(tick);else shut.disabled=false
 }
 shut.onclick=end;d.addEventListener('cancel',e=>{e.preventDefault();end()})
 d.addEventListener('close',()=>{if(!over&&d.isConnected)d.showModal()})   // 뒤로 가기를 거듭 눌러도 5초 전에는 그대로
 document.body.append(d);d.showModal();d.focus();requestAnimationFrame(tick)
 return w
}
export function fullAd(done:()=>void){
 const d=open('full',`<img class="pic" alt="" src="${pic('ad_full')}"><div class="top"><span class="logo">FREEDIVE</span><button type="button" class="shut"><svg viewBox="0 0 42 42" aria-hidden="true"><circle class="bg" cx="21" cy="21" r="17.6"/><circle class="go" cx="21" cy="21" r="17.6" pathLength="100" stroke-dasharray="100" stroke-linecap="round"/></svg><span></span></button></div>
 <div class="txt"><h1>${tr('프리다이빙 처음이세요?<br>혼자 들어가지 마세요','New to freediving?<br>Never dive alone')}</h1><p class="sub">${tr('강사와 함께하는 입문 강습 · AD · 예시','Beginner course with an instructor · AD · Sample')}</p><button type="button" class="cta">${tr('강습 알아보기','About the course')}</button></div>`,
 (d,left)=>{const n=Math.ceil(left),b=d.querySelector('.shut')!;b.querySelector<SVGElement>('.go')!.style.strokeDashoffset=String(100*(1-left/SEC));b.querySelector('span')!.textContent=n?String(n):'✕';b.setAttribute('aria-label',n?tr('남은 시간 '+n+'초',n+' seconds left'):tr('닫기','Close'))},done)
 let t=0;d.querySelector<HTMLElement>('.cta')!.onclick=()=>{d.querySelector('.say')?.remove();const s=document.createElement('div');s.className='say';s.setAttribute('role','status');s.textContent=tr('준비중','Coming soon');d.append(s);clearTimeout(t);t=window.setTimeout(()=>s.remove(),1800)}
}
function cardAd(done:()=>void){
 open('card',`<div class="box"><img alt="" src="${pic('ad_card')}"><span class="logo">FREEDIVE</span><span class="mark">${tr('AD · 예시','AD · Sample')}</span></div><h1>${tr('이번 주말,<br>어디서 다이빙하세요?','Where are you diving<br>this weekend?')}</h1><p class="sub">${tr('전국 다이빙풀 한눈에 보기','All dive pools in Korea at a glance')}</p><a class="cta" target="_blank" rel="noopener" href="../pools.html">${tr('풀장 찾기','Find a pool')}</a><button type="button" class="shut"></button>`,
 (d,left)=>{const n=Math.ceil(left);d.querySelector('.shut')!.textContent=n?tr(n+'초 뒤 닫기','Close in '+n+'s'):'✕  '+tr('닫기','Close')},done)
}
/** 판이 끝난 창에서 넘어갈 때 한 번씩 부름. home이면 세기만 하고 광고는 다음 기회에. 가입 첫날·공식 시간은 리조트(WR_PEARL.ad)가 막고, 튜토리얼 임무 중·인터넷이 없을 때도 안 나옴 */
export function between(next:()=>void,home=false){
 const day=new Date(Date.now()+324e5).toISOString().slice(0,10);let l={d:day,n:0,g:0}
 try{const o=JSON.parse(localStorage.getItem(KEY)||'null');if(o)l=o.d===day?o:{...l,g:o.g||0}}catch{}
 l.g=Math.min(EVERY,l.g+1);const R=resort(),show=!home&&l.g>=EVERY&&l.n<DAY&&navigator.onLine!==false&&!R?.tut?.()&&(R?.ad?.()??true)
 if(show){l.g=0;l.n++}else if(l.g===EVERY-1)new Image().src=pic('ad_card')
 try{localStorage.setItem(KEY,JSON.stringify(l))}catch{}
 if(show)cardAd(next);else next()
}
