// 트리플매치 홈: 마린커넥트 홈(아쿠아리움·꾸미기·방생·설정)을 그대로 쓰고 버튼만 바꿈
sessionStorage.setItem('whales:home','./triple.html')
{const m=sessionStorage.getItem('mc:booted'),t=sessionStorage.getItem('tm:booted');t?sessionStorage.setItem('mc:booted','1'):sessionStorage.removeItem('mc:booted');sessionStorage.setItem('tm:booted','1');void m}
const aqua=new URLSearchParams(location.search).get('aqua')==='1'
await import('./home')
if(aqua)history.replaceState(null,'','./triple.html')
import './triple.css'
import {tr,en,read,change,serverBuy} from './wallet'
import {ask} from './askBox'
import {reached,book,items,addItem,ITEMS,ITEM_NAMES,ITEM_PRICE,MISSIONS,daily,claim,missionReady,times,clockText} from './tmSave'
import {walletHtml} from './walletPill'
import {collect} from './prize'
const id=(s:string)=>document.getElementById(s)!,d=id('pop') as HTMLDialogElement
const icon=(s:string)=>'<img alt="" src="./ui/'+s+'.webp">'
const wallet=()=>{id('mcwallet').innerHTML=walletHtml()}
const play=id('play') as HTMLAnchorElement;play.textContent=tr('게임 시작','Play')+' · '+reached();play.href='./triple_stages.html'
id('loader').querySelector('.ld-tip')!.textContent=tr('TIP · 같은 생물 3개를 쟁반에 모아 보세요','TIP · Collect three matching creatures in the tray')
function show(title:string,tone=''){d.replaceChildren();d.className='ribbon '+tone;const h=document.createElement('h2');h.textContent=title;d.append(h);const x=document.createElement('button');x.className='mc-round x';x.setAttribute('aria-label',tr('닫기','Close'));x.innerHTML=icon('close');x.onclick=()=>d.close();d.append(x);if(!d.open)d.showModal()}
const list=()=>{const l=document.createElement('div');l.className='tmlist';d.append(l);return l}
function row(l:HTMLElement,a:string,b:string,label:string,cls:string,fn:()=>void,off=false,img=''){const r=document.createElement('div');r.className='tmrow';r.innerHTML='<span></span><small></small><button class="mcb sm '+cls+'">'+(img?icon(img):'')+'<span></span></button>';r.querySelector('span')!.textContent=a;r.querySelector('small')!.textContent=b;const k=r.querySelector('button')!;k.querySelector('span')!.textContent=label;k.disabled=off;k.onclick=fn;l.append(r)}
// 타임어택: 깬 10·20·30… 단계 기록 다시 도전
{const a=id('tt') as HTMLAnchorElement;a.removeAttribute('href');a.setAttribute('role','button');a.tabIndex=0
 a.onclick=e=>{e.preventDefault();show(tr('타임어택','Time attack'));const now=reached(),b=book(),t=times(),l=list();let n=0
  for(let s=990;s>=10;s-=10){if(s>now||!b[s]?.stars)continue;n++;row(l,'STAGE '+s,t[s]?tr('최고 ','Best ')+clockText(t[s]):tr('기록 없음','No record'),tr('다시 도전','Retry'),'y',()=>location.href='./triple_play.html?stage='+s+'&ta=1')}
  if(!n){const p=document.createElement('p');p.textContent=tr('STAGE 10을 깨면 열려요','Clear STAGE 10 to open');l.append(p)}}}
// 1:1 대전 (2026-12-26)
{const a=id('bt') as HTMLAnchorElement;a.href='./triple_arena.html';a.querySelector('span')!.textContent=tr('1:1 대전','Battle')}
// 미션: 순위는 서버 연결 전이라 그 자리에 둠
{const a=id('rank');a.innerHTML=icon('gift')+'<span>'+tr('미션','Missions')+'</span><i class="dot" hidden></i>'
 const dot=a.querySelector('i') as HTMLElement,paint=()=>{dot.hidden=!missionReady()};paint()
 const open=()=>{show(tr('오늘의 미션','Today\'s missions'));const v=daily(),l=list();for(const m of MISSIONS){const c=Math.min(m.goal,v[m.key]),done=v.claimed[m.id];row(l,m[en?'en':'ko'],c+' / '+m.goal+' · '+tr('진주 ','Pearls ')+m.pearls+(m.items?tr(' · 아이템 ',' · Items ')+m.items:''),done?tr('완료','Done'):tr('받기','Claim'),done?'w':'y',()=>{if(claim(m.id)){wallet();paint();open();collect('pearl',en,l)}},done||c<m.goal)}}
 a.onclick=e=>{e.preventDefault();open()}}
// 상점
function store(){
 show(tr('상점','Shop'),'orange');const w=read(),have=items(),bal=document.createElement('p');bal.className='balance';bal.innerHTML=icon('pearl')+'<b>'+w.pearls+'</b>'+icon('heart')+'<b>'+w.hearts+'</b>';d.append(bal)
 const g=document.createElement('div');g.className='shopgrid';d.append(g)
 const offer=(label:string,img:string,cost:number,key:string,give:()=>void)=>{const c=document.createElement('div');c.className='card';c.innerHTML=icon(img)+'<b></b>';c.querySelector('b')!.textContent=label;const b=document.createElement('button');b.className='mcb sm shop '+(w.pearls<cost?'w':'y');b.innerHTML=icon('pearl')+'<span>'+cost+'</span>';b.disabled=w.pearls<cost
  b.onclick=async()=>{if(!await ask(tr('구매하시겠습니까?','Confirm purchase?'),tr('구매','Buy'),tr('취소','Cancel')))return;if(!await serverBuy(key))return;if(change(v=>{if(v.pearls<cost)return false;v.pearls-=cost;return true})){give();wallet();store()}};c.append(b);g.append(c)}
 for(const n of [1,5])offer(tr('하트','Hearts')+' ×'+n,'heart',n===1?2:9,'heart:'+n,()=>change(v=>{v.hearts+=n}))
 ITEMS.forEach((it,i)=>{for(const n of [1,5])offer(ITEM_NAMES[i][+en]+' ×'+n+' ('+have[i]+')',it,n===1?ITEM_PRICE[i]:Math.floor(ITEM_PRICE[i]*4.5),'tm'+i+':'+n,()=>{addItem(i,n)})})
}
id('shop').onclick=store
export {}
