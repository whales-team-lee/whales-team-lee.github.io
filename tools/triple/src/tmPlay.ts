import './tablet'
import {walletHtml} from './walletPill'
import {ask} from './askBox'
import {preferences,savePreferences,applyQuality,vibrate,settings} from './preferences'
import './followup.css'
import {prize} from './prize'
import {playStars} from './starFx'
import {burst as partyBurst} from './burstFx'
import {gloom} from './failFx'
import {newCreatures} from './newFx'
import {comboPop,milestone,comboTimer,comboEnd,isMilestone} from './comboFx'
import {music,musicRate,musicDuck} from './music'
import {change,read,resort,serverBuy,tr,en} from './wallet'
import {between,fullAd,preAd} from './tmAd'
import {limit} from './stages'
import {KOREA_FROM,setPad} from './scenes'
import {tmStageBg} from './tmScenes'
import {BASE,ALL_IDS} from './species'
import {sfx,preload} from './tmSound'
import {assign} from './tmSpecies'
import {isNew,FREE_MIX,CONTINUE_MS,CONTINUE_LOW,newGame,pick,legal,undo,safeShuffle,removal,bomb,erasable,continued,stuck,isTimed,timeLimit,ITEM_MAX,TRAY,type Game} from './tmRules'
import {heartWait} from './tmHeart'
import type {T} from './tmEngine.mjs'
import {book,saveBook,reached,items,addItem,ITEMS,ITEM_NAMES,ITEM_PRICE,firstClear,metIds,dailyEvent,saveTime,clockText,heartTaken,takeHeart,type Loot} from './tmSave'
import './style.css'
import './popup.css'
import './dive.css'
import './result.css'
import './play2.css'
import './mc.css'
import './pop2.css'
import './triple.css'

const el=(id:string)=>document.getElementById(id)!
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
sessionStorage.setItem('whales:home','./triple.html')
document.documentElement.lang=en?'en':'ko'
for(const n of ['char_success','char_fail','word_success','word_fail','word_ready','word_start'])new Image().src='./ui/'+n+'.webp'
applyQuality()

const CONTINUE_PRICE=10,COMBO_MS=5000
let level=reached(),ta=new URLSearchParams(location.search).get('ta')==='1'   // ta: 홈의 타임어택으로 들어온 판(옛 배치)
{const q=Number(new URLSearchParams(location.search).get('stage'));if(Number.isInteger(q)&&q>0&&q<=level)level=q}
let G:Game=newGame(1),face:Record<string,string>={}
let state:'ready'|'playing'|'paused'|'won'|'lost'='ready'
let active=false,eraser=false,busy=false,used=0,ad=false,combo=0,best=0,last=-Infinity,total=0,serial=0
let timed=false,limitMs=0,startAt=0,spent=0,lastTick=-1,reason:'full'|'time'|'locked'='full'

// 위쪽 바: 일시정지 · 지갑 · 콤보
{const hd=document.querySelector('main header')!;hd.append(el('combo'));const box=hd.querySelector('div')!;box.classList.add('wallet');box.innerHTML='<span class="wp"></span>';const paint=()=>{box.querySelector('.wp')!.innerHTML=walletHtml()};change(()=>{});paint();setInterval(paint,1000)
 hd.querySelector(':scope>span')?.remove()
 const sec=document.querySelector('main section')!;const tk=document.querySelector('main .track')!;sec.insertBefore(tk,el('clock'));const sw=new Image();sw.className='sw';sw.alt='';sw.src='./ui/stopwatch.webp';sec.prepend(sw)}
const trayBox=el('tray');for(let i=0;i<TRAY;i++)trayBox.append(document.createElement('i'))
const board=el('board'),fly=el('fly'),sheet=el('sheet') as HTMLDialogElement
const buttons=ITEMS.map((id,i)=>{const b=document.createElement('button');b.innerHTML='<img alt="" src="./ui/'+id+'.webp"><b></b><i class="cnt"></i>';b.querySelector('b')!.textContent=ITEM_NAMES[i][+en];b.onclick=()=>use(i);el('items').append(b);return b})

// ---- 타일 그리기: 타일마다 요소 하나를 계속 쓰고 자리만 옮김
type V={n:HTMLElement,sig:string}
const views=new Map<number,V>()
let landing:T[]=[]                                   // 3개가 모여 사라지기 직전인 타일(잠깐 쟁반에 보임)
const art=(t:T)=>t.k==='heart_bonus'?'./ui/heart.webp':'./tiles/t/'+face[t.k]+'.webp'
const iceLeft=(t:T)=>t.special==='ice'?Math.max(0,(t.unlockCount||3)-G.matchCount):0
function view(t:T){
 let v=views.get(t.id)
 if(!v){const n=document.createElement('button');n.className='tl';n.dataset.id=String(t.id);fly.append(n);v={n,sig:''};views.set(t.id,v);n.addEventListener('pointerdown',e=>{e.preventDefault();tap(t.id)});n.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tap(t.id)}})}
 return v
}
let geo={s:48,ux:0,uy:0,ox:0,oy:0,x0:0,y0:0}
let bounds={x0:0,x1:1,y0:0,y1:1}
function measure(){
 const h=fly.getBoundingClientRect(),z=h.width/fly.offsetWidth||1,b=board.getBoundingClientRect()
 const W=b.width/z,H=b.height/z,rx=bounds.x1-bounds.x0,ry=bounds.y1-bounds.y0
 const s=Math.floor(Math.min(W/(rx*.51+1),(H-6)/(ry*.525+1.022),58)*10)/10
 geo={s,ux:s*.51,uy:s*.525,x0:bounds.x0,y0:bounds.y0,ox:(b.left-h.left)/z+(W-(rx*.51+1)*s)/2,oy:(b.top-h.top)/z+(H-(ry*.525+1.022)*s)/2}
}
function slot(i:number){const h=fly.getBoundingClientRect(),z=h.width/fly.offsetWidth||1,r=trayBox.children[Math.min(i,TRAY-1)].getBoundingClientRect();return {x:(r.left-h.left)/z,y:(r.top-h.top)/z,s:r.width/z}}
const place=(n:HTMLElement,x:number,y:number,s:number,z:number)=>{n.style.transform='translate('+x.toFixed(1)+'px,'+y.toFixed(1)+'px) scale('+(s/geo.s).toFixed(3)+')';n.style.zIndex=String(z)}
/** 쟁반에 보이는 순서: 사라지기 직전 타일은 제자리에 둠 */
function shown(){const a=[...G.tray];for(const t of landing){const at=a.map(u=>u.k).lastIndexOf(t.k);at<0?a.push(t):a.splice(at+1,0,t)}return a}
function draw(){
 fly.style.setProperty('--s',geo.s+'px')
 const live=new Set<number>()
 G.board.forEach(t=>{
  live.add(t.id);const {n}=view(t),v=views.get(t.id)!,free=legal(G,t),ice=iceLeft(t),cov=!free&&!ice,sig=[t.k,face[t.k],t.special==='mystery',ice].join()
  if(v.sig!==sig){
   if(v.sig&&t.special==='ice')sfx('ice',.1)
   v.sig=sig
   n.innerHTML=t.special==='mystery'?'<b class="q">?</b>':'<img alt="" draggable="false" src="'+art(t)+'">'+(ice?'<img class="ice" alt="" draggable="false" src="./ui/tile_ice'+Math.min(3,ice)+'.webp">':'')
   n.classList.toggle('item',t.k==='heart_bonus')
   n.setAttribute('aria-label',t.special==='mystery'?tr('물음표 타일','Mystery tile'):t.k==='heart_bonus'?tr('하트','Heart'):face[t.k])
  }
  n.classList.toggle('cov',cov);n.classList.toggle('iced',!!ice);n.classList.remove('held');n.classList.toggle('can',eraser&&free&&erasable(G,t))
  place(n,geo.ox+(t.x-geo.x0)*geo.ux,geo.oy+(t.y-geo.y0)*geo.uy,geo.s,10+Math.round(t.z*400+t.y*8+t.x/4))
 })
 shown().forEach((t,i)=>{live.add(t.id);const v=view(t),{n}=v;if(v.sig!=='tray'+t.k+face[t.k]){v.sig='tray'+t.k+face[t.k];n.innerHTML='<img alt="" draggable="false" src="'+art(t)+'">';n.classList.toggle('item',t.k==='heart_bonus')}n.classList.remove('cov','iced','can');n.classList.add('held');const p=slot(i);place(n,p.x,p.y,p.s,3000+i)})
 for(const [id,v] of views)if(!live.has(id)){v.n.remove();views.delete(id)}
 trayBox.classList.toggle('warn',G.tray.length>=TRAY-2&&state==='playing')
 el('status').textContent=tr('남은 타일 ','Tiles left ')+(G.board.length+G.tray.length)
 const have=items();buttons.forEach((b,i)=>{b.querySelector('i')!.textContent=have[i]?String(have[i]):'+';b.disabled=timed||usedUp();b.classList.toggle('armed',i===2&&eraser)})
 const nm=el('name');nm.textContent=eraser?tr('지울 타일을 고르세요','Pick a tile to erase'):timed&&!startAt&&state==='playing'?tr('첫 타일을 누르면 시간이 시작돼요','Time starts on your first tap'):level===1?tr('같은 생물 3개를 쟁반에 모으세요','Collect 3 matching creatures'):timed||resort()?.tut?.()?'':usedUp()?tr('아이템을 다 썼어요 (한 판에 ','No items left (')+ITEM_MAX+tr('개까지)',' per stage)'):tr('아이템 남은 횟수 ','Item uses left ')+(ITEM_MAX-used)
 document.body.classList.toggle('lesson',!!nm.textContent);document.body.classList.toggle('timed',timed)
}
function comboShow(){el('combo').innerHTML='<small>COMBO</small>×'+combo;comboTimer(el('combo'),combo,COMBO_MS)}
function breakCombo(){comboEnd(el('combo'),combo,tr('끝','END'));combo=0;comboShow()}
setInterval(()=>{
 if(state!=='playing')return
 if(combo&&performance.now()-last>COMBO_MS)breakCombo()
 if(timed)tick()
},100)
const elapsed=()=>spent+(startAt?performance.now()-startAt:0)
function tick(){
 const left=Math.max(0,limitMs-elapsed()),n=Math.ceil(left/1000)
 el('clock').textContent=Math.floor(n/60)+':'+String(n%60).padStart(2,'0')
 el('progress').style.width=100*left/limitMs+'%';el('progress').style.background=n<=5?'#ef4c5b':n<=10?'#ff934b':n<=20?'#f5d658':'#55ffe0'
 musicRate(state==='playing'&&startAt&&n<=10&&n>0?1.15:1)
 if(state==='playing'&&startAt&&n<=10&&n>0&&n!==lastTick){lastTick=n;sfx('tick')}
 if(state==='playing'&&!left){reason='time';lose()}
}

// ---- 플레이
const pop=(ts:T[],gone=false)=>{for(const t of ts){const v=views.get(t.id);if(!v)continue;const g=v.n.cloneNode(true) as HTMLElement;g.classList.add('ghost');fly.append(g);const tf=v.n.style.transform
 g.animate([{transform:tf,opacity:1},{transform:tf+' scale(1.16)',opacity:1,offset:.3},{transform:tf+' scale(.2)',opacity:0}],{duration:reduced?80:gone?380:280,easing:'ease-in',fill:'forwards'}).onfinish=()=>g.remove()
 if(!reduced){const r=v.n.getBoundingClientRect(),h=fly.getBoundingClientRect(),z=h.width/fly.offsetWidth||1;for(let i=0;i<6;i++){const d=document.createElement('u');d.className='drop'+(i%2?' w':'');d.style.left=(r.left-h.left+r.width/2)/z+'px';d.style.top=(r.top-h.top+r.height/2)/z+'px';fly.append(d);const a=i*Math.PI/3+.4,k=26+i%3*10;d.animate([{transform:'translate(-50%,-50%) scale(.5)',opacity:0},{opacity:1,offset:.25},{transform:'translate(calc(-50% + '+Math.cos(a)*k+'px),calc(-50% + '+(Math.sin(a)*k+14)+'px)) scale(.3)',opacity:0}],{duration:420,delay:80,easing:'ease-out',fill:'both'}).onfinish=()=>d.remove()}}}}
function tap(id:number){
 if(state!=='playing'||busy||sheet.open)return
 const t=G.board.find(u=>u.id===id);if(!t)return
 const v=views.get(id)!
 if(!legal(G,t)){sfx('locked');v.n.firstElementChild?.animate([{transform:'translateX(0)'},{transform:'translateX(-4px)'},{transform:'translateX(4px)'},{transform:'none'}],{duration:200});return}
 if(eraser){erase(t);return}
 if(G.tray.length>=TRAY)return   // 사라지는 중인 3개는 이미 쟁반에서 빠졌으므로 세지 않음(세면 맞춘 직후 0.23초 동안 누른 것이 사라짐)
 if(timed&&!startAt){startAt=performance.now()}
 const wasQ=t.special==='mystery'
 if(t.special)delete t.special
 v.n.style.zIndex='3000'
 const three=pick(G,t);sfx(wasQ?'reveal':'tap');vibrate(8)
 if(three.length){
  landing.push(...three)
  const now=performance.now();combo=now-last<=COMBO_MS?combo+1:1;last=now;best=Math.max(best,combo);const c=combo,run=serial
  draw()
  if(t.k==='heart_bonus'&&takeHeart(level))sfx('collect',.2)
  setTimeout(()=>{
   if(run!==serial)return
   pop(three);landing=landing.filter(u=>!three.includes(u));draw()
   comboShow();sfx('match'+Math.max(1,Math.min(5,c)));vibrate(18)
   if(isMilestone(c)){milestone(c,gaps());sfx('combo',.12)}else comboPop(board,50,4,c)
   after()
  },reduced?60:230)
 }else{draw();setTimeout(after,reduced?20:180)}
}
function gaps():[number,number][]{const t=trayBox.getBoundingClientRect(),b=board.getBoundingClientRect(),i=el('items').getBoundingClientRect();return [[t.bottom,b.top+Math.max(0,(b.height-(bounds.y1-bounds.y0)*geo.uy)/2)],[b.top+b.height*.4,i.top]]}
function after(){
 if(state!=='playing'||landing.length)return
 if(!G.board.length&&!G.tray.length){win();return}
 if(G.tray.length>=TRAY){reason='full';lose();return}
 if(level>FREE_MIX){if(!ta&&G.board.length&&!G.board.some(t=>legal(G,t))){reason='locked';lose()}return}   // 21단계부터는 공짜로 섞어 주지 않음(섞기 아이템·이어하기로만). 고를 타일이 하나도 없으면 멈춘 것처럼 보이지 않게 바로 알림
 if(timed||!stuck(G))return
 if(G.board.some(t=>t.special)){reason='locked';lose();return}
 if(TRAY-G.tray.length>=2&&safeShuffle(G)){sfx('shuffle');spin();toast(tr('자동으로 섞었어요','Auto-shuffled'))}
}
function spin(){for(const t of G.board){const n=views.get(t.id)?.n.querySelector('img:not(.ice)');n?.animate([{transform:'rotate(0) scale(1)'},{transform:'rotate(180deg) scale(.5)',offset:.5},{transform:'rotate(360deg) scale(1)'}],{duration:reduced?1:460,easing:'ease-in-out'})}setTimeout(draw,reduced?0:220)}
function toast(s:string){const b=document.createElement('b');b.className='tmtoast';b.textContent=s;document.querySelector('main')!.append(b);b.animate([{opacity:0,transform:'translate(-50%,8px)'},{opacity:1,transform:'translate(-50%,0)',offset:.12},{opacity:1,transform:'translate(-50%,0)',offset:.85},{opacity:0,transform:'translate(-50%,-6px)'}],{duration:1700}).onfinish=()=>b.remove()}

// ---- 아이템
const usedUp=()=>used>=ITEM_MAX&&!resort()?.tut?.()
function spend(i:number){if(!addItem(i,-1))return false;used++;return true}
function use(i:number){
 if(state!=='playing'||busy||landing.length||sheet.open||timed||usedUp())return
 if(!items()[i]){buy(i);return}
 if(i===2){eraser=!eraser;sfx('click');draw();return}
 eraser=false
 if(i===0){const t=undo(G);if(!t){draw();toast(tr('되돌릴 타일이 없어요','Nothing to undo'));return}spend(i);sfx('reveal');draw()}
 else if(i===1){if(!safeShuffle(G)){draw();toast(tr('지금은 섞을 수 없어요','Cannot shuffle now'));return}spend(i);sfx('shuffle');spin()}
 else{const p=bomb(G);if(!p){draw();toast(G.tray.length?tr('지금은 쓸 수 없어요','Not available now'):tr('쟁반이 비어 있어요','The tray is empty'));return}spend(i);apply(p,'bomb')}
}
function erase(t:T){if(!erasable(G,t)){toast(tr('다른 타일을 골라 주세요','Pick another tile'));return}const p=removal(G,[t]);if(!p){toast(tr('이 타일은 지금 지울 수 없어요','Cannot erase this tile now'));return}eraser=false;spend(2);apply(p,'hammer')}
function apply(p:{game:Game,ids:number[]},snd:string){
 const all=[...G.board,...G.tray].filter(t=>p.ids.includes(t.id)),hearts=all.filter(t=>t.k==='heart_bonus').length/3
 pop(all,true);sfx(snd);vibrate(30);if(hearts)takeHeart(level)
 G=p.game;busy=true;draw();const run=serial;setTimeout(()=>{if(run!==serial)return;busy=false;after()},reduced?50:360)
}
function buy(i:number){
 hold();dialog(ITEM_NAMES[i][+en],tr('아이템이 없어요','You are out of this item'))
 sheet.className='ribbon'
 const im=new Image();im.src='./ui/'+ITEMS[i]+'.webp';im.alt='';im.className='buyimg';sheet.append(im)
 const cost=ITEM_PRICE[i],b=button(tr('구매 ','Buy ')+cost,async()=>{if(!await serverBuy('tm'+i+':1'))return;if(change(w=>{if(w.pearls<cost)return false;w.pearls-=cost;return true})){addItem(i,1);sfx('pearl')}resume()},true,{icon:'pearl'})
 b.disabled=read().pearls<cost
 button(tr('닫기','Close'),resume)
}

// ---- 창
function dialog(title:string,body=''){sheet.replaceChildren();sheet.className='';const h=document.createElement('h2');h.textContent=title;sheet.append(h);if(body){const p=document.createElement('p');p.textContent=body;sheet.append(p)}if(!sheet.open)sheet.showModal()}
function button(text:string,action:()=>void,primary=false,o:{c?:string,icon?:string}={}){const b=document.createElement('button');b.onclick=action;b.innerHTML=(o.icon?'<img alt="" src="./ui/'+o.icon+'.webp">':'')+'<span></span>';b.querySelector('span')!.textContent=text;b.className='mcb '+(o.c||(primary?'y':'b'))+(primary?' primary':'');sheet.append(b);return b}
function rounds(list:[string,string,()=>void,string?][]){const row=document.createElement('div');row.className='rounds';for(const [icon,label,fn,badge] of list){const b=document.createElement('button');b.className='mc-round';b.setAttribute('aria-label',label);b.innerHTML='<img alt="" src="./ui/'+icon+'.webp">'+(badge?'<i>'+badge+'</i>':'');b.onclick=fn;row.append(b)}sheet.append(row);return row}
function cue(w:'ready'|'start'){sheet.replaceChildren();sheet.className='cue cue-'+w;const i=document.createElement('img');i.alt=w==='ready'?'READY!':'START!';i.src='./ui/word_'+w+'.webp';sheet.append(i);if(!sheet.open)sheet.showModal()}
function hold(){if(state!=='playing')return;state='paused';if(startAt){spent+=performance.now()-startAt;startAt=0;resumeClock=true}}
let resumeClock=false
function resume(){if(state!=='paused'||!active)return;sheet.close();state='playing';last=performance.now();if(resumeClock){startAt=performance.now();resumeClock=false}draw()}
function endAttempt(){if(!active)return;active=false;serial++;if(!resort()?.tut?.())change(w=>{if(w.hearts>0){if(w.hearts>=5)w.at=Date.now();w.hearts--}})}
async function abandon(action:()=>void,kind:'retry'|'home'='retry'){
 const q=kind==='home'?[tr('하트 1개를 사용하고\n홈으로 나갈까요?','Leave to home for 1 heart?'),tr('홈으로','Home')]:[tr('하트 1개를 사용하고\n처음부터 다시 시작할까요?','Restart for 1 heart?'),tr('다시 시작','Restart')]
 if(active&&state!=='lost'&&!await ask(q[0],q[1],tr('취소','Cancel'),'no'))return
 endAttempt();action()
}
const home=()=>{location.href='./triple.html'}
function pause(){
 if(!active||state==='won'||state==='lost'||state==='ready')return
 hold();fly.style.visibility='hidden'
 dialog(tr('일시정지','Paused'),'STAGE '+level);sheet.className='ribbon'
 button(tr('계속하기','Resume'),()=>{fly.style.visibility='';resume()},true,{icon:'play'})
 button(tr('다시 시작 · ♥1','Restart · ♥1'),()=>abandon(begin),false,{icon:'retry'})
 button(tr('홈으로','Home'),()=>abandon(home,'home'),false,{icon:'home'})
 const p=preferences()
 rounds([[p.sfx?'sound':'mute',tr('효과음','Sound effects'),()=>{const q=preferences();q.sfx=q.sfx?0:85;savePreferences(q);pause()}],['music',tr('음악','Music'),()=>{const q=preferences();q.bgm=q.bgm?0:40;savePreferences(q);pause()}],['vibration',tr('진동','Vibration'),()=>{const q=preferences();q.vibration=!q.vibration;savePreferences(q);pause()}],['settings',tr('설정','Settings'),()=>{dialog(tr('설정','Settings'));sheet.className='ribbon';settings(sheet,en);button(tr('뒤로','Back'),pause,true,{icon:'exit'})}]])
 const rb=sheet.querySelectorAll<HTMLElement>('.rounds .mc-round');rb[1].classList.toggle('off',!p.bgm);rb[2].classList.toggle('off',!p.vibration)
}
sheet.oncancel=e=>{e.preventDefault();if(state==='paused'){fly.style.visibility='';resume()}}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&state==='playing')pause()})
window.addEventListener('pagehide',endAttempt)
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
el('next').onclick=pause

// ---- 처음 나올 때 한 번 보여 주는 안내
function intro(next:()=>void){
 const seen=(k:string)=>{try{return !!localStorage.getItem('whales:tmintro:'+k)}catch{return true}}
 const list:[string,boolean][]=[['basic',level===1],['time',timed],['question',G.board.some(t=>t.special==='mystery')],['ice',G.board.some(t=>t.special==='ice')]]
 const key=list.find(([k,on])=>on&&!seen(k))?.[0];if(!key){next();return}
 const TX:Record<string,[string,string,string,string]>={basic:['3개 모으기','Match three','밝은 타일을 눌러 쟁반에 담으세요.\n같은 생물 3개가 모이면 사라져요.\n쟁반 7칸이 가득 차면 끝나요.','Tap bright tiles to put them in the tray.\nThree of a kind disappear.\nA full tray of 7 ends the game.'],time:['타임어택','Time attack','10단계마다 시간 안에 깨야 해요.\n이 판에서는 아이템을 쓸 수 없어요.','Every 10th stage is timed.\nItems cannot be used here.'],question:['물음표','Mystery tile','어떤 생물인지 담아 봐야 알 수 있어요.','You find out what it is once it is in the tray.'],ice:['얼음','Ice','3개 모으기를 할 때마다\n얼음이 한 겹씩 녹아요.','Each match of three\nmelts one layer of ice.']}
 const [a,b,c,d]=TX[key];sheet.replaceChildren();sheet.className='ribbon introCard'
 const h=document.createElement('h2');h.textContent=key==='basic'?tr('게임 방법','How to play'):key==='time'?tr('타임어택','Time attack'):tr('새 장애물!','New obstacle!')
 const fig=document.createElement('div');fig.className='ifig tmfig '+key
 const tile=(id:string,x='')=>'<span class="tl"><img alt="" src="./tiles/t/'+id+'.webp">'+x+'</span>'
 fig.innerHTML=key==='basic'?tile('001')+tile('001')+tile('001'):key==='time'?'<img class="big" alt="" src="./ui/stopwatch.webp">':key==='ice'?tile('003','<img class="ice" alt="" src="./ui/tile_ice3.webp">'):'<span class="tl"><b class="q">?</b></span>'
 const t=document.createElement('b');t.textContent=tr(a,b);if(key==='time')t.hidden=true;const p=document.createElement('p');p.textContent=tr(c,d);sheet.append(h,fig,t,p)
 button(tr('알겠어요','Got it'),()=>{try{localStorage.setItem('whales:tmintro:'+key,'1')}catch{};sheet.close();next()},true,{icon:'confirm'})
 if(!sheet.open)sheet.showModal()
}
function count3(){const run=++serial;state='ready';fly.style.visibility='';cue('ready');sfx('readystart');setTimeout(()=>{if(run!==serial)return;cue('start');setTimeout(()=>{if(run!==serial)return;sheet.close();state='playing';if(document.hidden){pause();return}draw()},550)},800)}

function begin(){
 endAttempt();serial++
 if(!read().hearts&&!resort()?.tut?.()){state='paused';active=false;dialog(tr('하트 충전 중','Recharging'),tr('10분마다 하트 한 개가 충전됩니다.','One heart recharges every ten minutes.'));sheet.className='ribbon';heartWait(sheet,()=>{sheet.querySelector('h2')!.textContent=tr('하트가 찼어요','Heart ready');sheet.querySelector('.primary')?.before(button(tr('시작하기','Play'),begin,false,{icon:'heart'}))});button(tr('홈','Home'),home,true,{icon:'home'});return}
 if(sheet.open)sheet.close()
 active=true;eraser=busy=ad=false;used=combo=best=0;ta&&=isTimed(level)&&!!book()[level]?.stars;last=-Infinity;landing=[];startAt=spent=0;lastTick=-1;resumeClock=false
 history.replaceState(null,'','?stage='+level+(ta?'&ta=1':''))
 document.documentElement.style.setProperty('--stage-bg','url('+new URL(tmStageBg(level),location.href).href+')');setPad(tmStageBg(level))
 const k='whales:tmart:v1:'+level;let turn=0;try{turn=Number(localStorage.getItem(k))||0;localStorage.setItem(k,String((turn+1)%997))}catch{}
 G=newGame(level,ta);if(heartTaken(level))for(const t of G.board)if(t.k==='heart_bonus')t.k='hb'   // 이미 받은 하트 타일은 생물로
 total=G.board.length;timed=isTimed(level);limitMs=timed?timeLimit(total)*1000:0
 face=assign([...new Set(G.board.map(t=>t.k))].filter(x=>x!=='heart_bonus'),level,turn)
 const xs=G.board.map(t=>t.x),ys=G.board.map(t=>t.y);bounds={x0:Math.min(...xs),x1:Math.max(...xs),y0:Math.min(...ys),y1:Math.max(...ys)}
 for(const v of views.values())v.n.remove();views.clear();fly.replaceChildren()
 document.title='TRIPLE MATCH · '+level;document.body.classList.toggle('timed',timed)
 state='ready';comboShow();el('status').dataset.stage=tr('스테이지 ','Stage ')+level
 fly.classList.add('still');measure();draw();if(timed)tick();requestAnimationFrame(()=>requestAnimationFrame(()=>fly.classList.remove('still')))
 intro(count3)
}

// ---- 결과
let loot:Loot[]=[],fresh:string[]=[],stars=0,newBest=false,took=0
function win(){
 took=elapsed();state='won';active=false;startAt=0;serial++;musicRate(1)
 stars=G.continued||ad?1:used?2:3
 const b=book(),first=!b[level]?.stars
 const seen=metIds(),onBoard=[...new Set(Object.values(face))],pool=level>=KOREA_FROM?ALL_IDS:BASE.map(t=>t.id)
 loot=first?firstClear(level,onBoard,pool,seen):[]
 fresh=loot.map(x=>x.id).filter(id=>ALL_IDS.includes(id)&&!seen.has(id))
 b[level]={stars:Math.max(stars,b[level]?.stars||0),score:0};saveBook(b);dailyEvent('wins')
 newBest=timed&&!G.continued&&!ad&&(ta||!isNew(level))&&saveTime(level,took)   // 최고 기록은 옛 배치에서, 이어하지 않고 깬 것끼리만
 try{resort()?.win?.()}catch{}
 sfx('win');musicDuck(3000);setTimeout(result,reduced?0:350)
}
function lose(){if(startAt){spent+=performance.now()-startAt;startAt=0}state='lost';serial++;landing=[];eraser=false;musicRate(1);draw();setTimeout(result,reason==='full'?450:100)}
function result(){
 const won=state==='won'
 if(won&&fresh.length){const ids=fresh;fresh=[];void newCreatures(ids,en,(n,d)=>sfx(n,d)).then(result);return}
 try{resort()?.played?.()}catch{}
 const why={full:tr('쟁반이 가득 찼어요','The tray is full'),time:tr('시간이 다 됐어요','Time is up'),locked:tr('고를 수 있는 타일이 없어요','No tiles left to pick')}[reason]
 dialog(won?'SUCCESS!':'FAIL',won?'STAGE '+level+(timed?' · '+clockText(took)+(newBest?tr(' · 최고 기록',' · Best time'):''):' · '+tr('최고 콤보 ','Best combo ')+best):why+' · STAGE '+level+' · '+tr('최고 콤보 ','Best combo ')+best)
 const h=sheet.querySelector('h2')!;h.className='resultWord';h.innerHTML='<img alt="'+(won?'SUCCESS!':'FAIL')+'" src="./ui/word_'+(won?'success':'fail')+'.webp">'
 const hero=new Image();hero.src='./ui/char_'+(won?'success':'fail')+'.webp';hero.alt='';hero.className='resultChar '+(won?'success':'fail');h.after(hero)
 if(won){
  const st=document.createElement('div');st.className='stars';st.setAttribute('aria-label',stars+' / 3');for(let i=0;i<3;i++){const s=new Image();s.src='./ui/star.webp';s.alt='';if(i>=stars)s.className='empty';st.append(s)}
  sheet.className='victory';partyBurst(sheet,hero);vibrate(60);hero.after(st);playStars(st,stars,i=>sfx('star'+(i+1)))
  if(loot.length){const box=document.createElement('div');box.className='loot';for(const it of loot){const i=ITEMS.indexOf(it.id),n=prize(it.id,en),s=n.querySelector('strong')!;if(i>=0)s.textContent=ITEM_NAMES[i][+en]+' +'+it.count;else if(it.count>1)s.textContent=s.textContent!.replace(/\+1$/,'+'+it.count);box.append(n)}sheet.append(box);setTimeout(()=>sfx('pearl'),480)}
  if(level<limit)button(tr('다음 단계','Next stage'),()=>between(()=>{level++;ta=false;begin()}),true,{icon:'next'})
 }else{
  sheet.className='timeout';gloom(sheet,hero);vibrate(40);sfx('fail');musicDuck(2200)
  const next=ta?null:continued(G,timed,reason==='time')   // 홈의 타임어택은 이어하기 없음
  const go=()=>{G=next!;if(timed){if(reason==='time'){spent=limitMs;limitMs+=CONTINUE_MS}else limitMs=Math.max(limitMs,spent+CONTINUE_LOW);lastTick=-1;tick()}sheet.close();combo=0;last=-Infinity;comboShow();draw();state='ready';count3()}
  if(next){
   const b=button(tr('이어하기 ','Continue ')+CONTINUE_PRICE,async()=>{if(!await serverBuy('tm:continue'))return;if(change(w=>{if(w.pearls<CONTINUE_PRICE)return false;w.pearls-=CONTINUE_PRICE;return true}))go()},false,{c:'r',icon:'pearl'});b.disabled=read().pearls<CONTINUE_PRICE;if(!b.disabled)b.classList.add('breathe')
   if(!ad){preAd();button(tr('광고 보고 이어하기','Watch ad to continue'),()=>fullAd(()=>{ad=true;go()}),false,{c:'g',icon:'ad_video'})}
  }
 }
 rounds([['home',tr('홈','Home'),()=>between(()=>abandon(home,'home'),true),won?'':'♥1'],['retry',tr('다시 도전','Try again'),()=>between(()=>abandon(begin)),won?'':'♥1']])
 sheet.classList.add('wait');const run=serial;setTimeout(()=>{if(run===serial)sheet.classList.remove('wait')},won?2300:1500)
}
let rz=0;addEventListener('resize',()=>{clearTimeout(rz);rz=window.setTimeout(()=>{fly.classList.add('still');measure();draw();requestAnimationFrame(()=>fly.classList.remove('still'))},80)})
window.addEventListener('pointerdown',()=>{preload();music(1,()=>state==='paused'?.5:1)},{once:true})
document.body.classList.add('ready')
if(import.meta.env.DEV||new URLSearchParams(location.search).get('qa')==='1')(window as any).__tm={get G(){return G},get state(){return state},tap,legal:(t:T)=>legal(G,t),face:()=>face}
begin()
