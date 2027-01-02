// @ts-ignore 글자로 받아 shadow DOM에 넣음
import css from './tmAd.css?inline'
import {resort,tr} from './wallet'
/** 짧은 광고 (2026-12-27 대표, 2027-01-02 모두 화면 가득 한 모양으로). 마린커넥트와 트리플매치가 함께 씀. 휴대폰 세로만.
 *  보상(fullAd): 하트 받기·+30초·이어하기 — 5초 뒤 X를 눌러 닫으면 보상 한 번. 늘 REWARD.  사이(between): 판이 끝나고 다음으로 넘어갈 때 3판마다, TURN을 차례로.
 *  새 광고는 TURN에 한 줄 + 그림 ui/ad_*.webp(2:3). 자리 맞춤은 tmAd.css의 같은 이름(p) */
type Ad={p:string,dark?:1,h:string,s:string,b:string,go:string}   // p 그림·모양 이름, dark 짙은 글자, h 제목, s 설명, b 단추, go 리조트가 여는 화면(WR_PEARL.adGo) 또는 주소
const REWARD=():Ad=>({p:'resort',dark:1,h:tr('프리다이버들이<br>모이는 리조트','The resort where<br>freedivers meet'),s:tr('버디를 불러 함께 놀아요','Bring your buddies along'),b:tr('친구 초대하기','Invite friends'),go:'invite'})
const TURN=():Ad[]=>[
 {p:'contest',h:tr('프리다이빙 대회를<br>여시나요?','Hosting a freediving<br>competition?'),s:tr('일정을 보내 주시면 리조트에 올려 드려요',"Send us the schedule and we'll post it"),b:tr('일정 보내기','Send schedule'),go:'contest'},
 {p:'seminar',h:tr('강사님, 당신의<br>세미나를 홍보하세요','Instructors,<br>promote your seminar'),s:tr('강의실과 수영장에 포스터를 걸어 드려요',"We'll put up your poster at the resort"),b:tr('세미나 홍보하기','Promote my seminar'),go:'ad'},
 {p:'card',dark:1,h:tr('이번 주말,<br>어디서 다이빙하세요?','Where are you diving<br>this weekend?'),s:tr('전국 다이빙풀 한눈에 보기','All dive pools in Korea at a glance'),b:tr('풀장 찾기','Find a pool'),go:'../pools.html'},
]
const SEC=5,EVERY=3,DAY=10,KEY='mc_ads'   // 규칙 docs/진주경제_상점.md 5장. KEY는 이 기기에만(회원 기록으로 보내지 않는 이름)
const pic=(a:Ad)=>'./ui/ad_'+a.p+'.webp'
/** 광고 단추가 나올 때 그림을 미리 받음 */
export const preAd=()=>{new Image().src=pic(REWARD())}
function open(a:Ad,done:()=>void){
 const d=document.createElement('dialog');d.id='ad';d.tabIndex=-1;d.setAttribute('aria-label',tr('광고','Ad'))
 d.style.cssText='position:fixed;inset:0;width:100%;height:100dvh;max-width:none;max-height:none;margin:0;padding:0;border:0;border-radius:0;outline:0;box-shadow:none;background:#0a1a2e;overflow:hidden;animation:none;transform:none'.replace(/;|$/g,'!important;')
 const host=document.createElement('div');host.style.cssText='position:absolute;inset:0';d.append(host)
 const w=document.createElement('div');w.className='adv '+a.p+(a.dark?' dark':'')
 const url=a.go.includes('/')
 w.innerHTML=`<img class="pic" alt="" src="${pic(a)}"><div class="top"><span class="logo">FREEDIVE</span><button type="button" class="shut" disabled><svg viewBox="0 0 42 42" aria-hidden="true"><circle class="bg" cx="21" cy="21" r="17.6"/><circle class="go" cx="21" cy="21" r="17.6" pathLength="100" stroke-dasharray="100" stroke-linecap="round"/></svg><span></span></button></div>
 <div class="txt"><h1>${a.h}</h1><p class="sub">${a.s} <span class="mark">AD</span></p>${url?`<a class="cta" target="_blank" rel="noopener" href="${a.go}">${a.b}</a>`:`<button type="button" class="cta">${a.b}</button>`}</div>`
 const st=document.createElement('style');st.textContent=css;host.attachShadow({mode:'open'}).append(st,w)
 const img=w.querySelector<HTMLImageElement>('.pic')!;img.onerror=()=>img.remove()   // 그림을 못 받아도 바탕색 위에 글과 단추는 그대로
 const shut=w.querySelector<HTMLButtonElement>('.shut')!,ring=shut.querySelector<SVGElement>('.go')!,num=shut.querySelector('span')!
 let left=SEC,last=performance.now(),over=false
 const end=()=>{if(over||left>0)return;over=true;d.close();d.remove();done()}
 const tick=(now:number)=>{   // 새 창이나 리조트 화면(일정 보내기·광고 문의)에 가 있는 동안에는 줄지 않음
  if(over)return
  if(!document.hidden&&!resort()?.adOn?.())left=Math.max(0,left-Math.min(.25,Math.max(0,(now-last)/1000)))
  last=now;const n=Math.ceil(left);ring.style.strokeDashoffset=String(100*(1-left/SEC));num.textContent=n?String(n):'✕';shut.setAttribute('aria-label',n?tr('남은 시간 '+n+'초',n+' seconds left'):tr('닫기','Close'))
  if(left>0)requestAnimationFrame(tick);else shut.disabled=false
 }
 shut.onclick=end;d.addEventListener('cancel',e=>{e.preventDefault();end()})
 d.addEventListener('close',()=>{if(!over&&d.isConnected)d.showModal()})   // 뒤로 가기를 거듭 눌러도 5초 전에는 그대로
 let t=0;if(!url)w.querySelector<HTMLElement>('.cta')!.onclick=()=>{   // 리조트가 게임 위에 화면을 얹음: 광고와 하던 판은 그대로 남음
  const R=resort();if(R?.adGo){R.adGo(a.go);return}
  w.querySelector('.say')?.remove();const s=document.createElement('div');s.className='say';s.setAttribute('role','status');s.textContent=tr('리조트 안에서 열 수 있어요','Available inside the resort');w.append(s);clearTimeout(t);t=window.setTimeout(()=>s.remove(),1800)}
 document.body.append(d);d.showModal();d.focus();requestAnimationFrame(tick)
}
export const fullAd=(done:()=>void)=>open(REWARD(),done)
const cnt=(v:unknown)=>Number.isSafeInteger(v)&&(v as number)>0?v as number:0   // 저장된 값이 0 이상의 정수가 아니면 0
/** 판이 끝난 창에서 넘어갈 때 한 번씩 부름. home이면 세기만 하고 광고는 다음 기회에. 가입 첫날·공식 시간은 리조트(WR_PEARL.ad)가 막고, 튜토리얼 임무 중·인터넷이 없을 때도 안 나옴 */
export function between(next:()=>void,home=false){
 const day=new Date(Date.now()+324e5).toISOString().slice(0,10),ads=TURN();let l={d:day,n:0,g:0,i:0}   // d 날짜, n 오늘 본 수, g 지난 광고 뒤 판 수, i 다음 차례(날이 바뀌어도 이어 감)
 try{const o=JSON.parse(localStorage.getItem(KEY)||'null');if(o)l={...l,g:cnt(o.g),i:cnt(o.i)%ads.length,n:o.d===day?cnt(o.n):0}}catch{}
 const a=ads[l.i]||ads[0]
 l.g=Math.min(EVERY,l.g+1);const R=resort(),show=!home&&l.g>=EVERY&&l.n<DAY&&navigator.onLine!==false&&!R?.tut?.()&&(R?.ad?.()??true)
 if(show){l.g=0;l.n++;l.i=(l.i+1)%ads.length}else if(l.g===EVERY-1)new Image().src=pic(a)
 try{localStorage.setItem(KEY,JSON.stringify(l))}catch{}
 if(show)open(a,next);else next()
}
