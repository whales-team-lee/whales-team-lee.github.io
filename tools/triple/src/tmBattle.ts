// 트리플매치 1:1 대전 경기 (2026-12-26). 규칙은 서버와 같은 tmMatch.mjs. 누른 순서를 모아 보내고(SYNC) 상대 점수를 받음. demo = 컴퓨터와 연습(서버 안 씀)
import './tablet'
import {walletHtml} from './walletPill'
import {ask} from './askBox'
import {applyQuality,vibrate} from './preferences'
import './followup.css'
import {comboPop,comboTimer,comboEnd} from './comboFx'
import {music,musicRate} from './music'
import {change,tr,en} from './wallet'
import {tmStageBg} from './tmScenes'
import {setPad,padUrl,padMode} from './scenes'
import {sfx,preload} from './tmSound'
import {assign} from './tmSpecies'
import {avatar} from './battleUi'
import E,{type T} from './tmEngine.mjs'
import {boardOf,side,tapTile,newRoom,act,CD,LIMIT,LOCK,GRACE,SYNC,TRAY,AWAY,type Side} from './tmMatch.mjs'
import {api,settle,KEY,INV,type Session} from './tmNet'
import './style.css'
import './popup.css'
import './dive.css'
import './result.css'
import './play2.css'
import './mc.css'
import './pop2.css'
import './triple.css'
import './tmBattle.css'
const el=(id:string)=>document.getElementById(id)!
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
document.documentElement.lang=en?'en':'ko';document.title='TRIPLE MATCH · BATTLE';applyQuality()
const S:Session|null=(()=>{try{return JSON.parse(sessionStorage.getItem(KEY)||'null')}catch{return null}})()
const lobby=()=>location.replace('./triple_arena.html')
if(!S)lobby();else run(S)
function run(S:Session){
{const hd=document.querySelector('main header')!;hd.append(el('combo'));const box=hd.querySelector('div')!;box.classList.add('wallet');box.innerHTML='<span class="wp">'+walletHtml()+'</span>';hd.querySelector(':scope>span')?.remove()
 const sec=document.querySelector('main section')!,tk=document.querySelector('main .track')!;sec.insertBefore(tk,el('clock'));const sw=new Image();sw.className='sw';sw.alt='';sw.src='./ui/stopwatch.webp';sec.prepend(sw)}
const trayBox=el('tray');for(let i=0;i<TRAY;i++)trayBox.append(document.createElement('i'))
const board=el('board'),fly=el('fly')
{const q=el('next');q.querySelector('img')!.src='./ui/exit.webp';q.setAttribute('aria-label',tr('나가기','Leave'));q.onclick=()=>void leave()}
el('items').innerHTML='<div class="tduel">'+[0,1].map(i=>'<div class="ds t'+i+'">'+avatar(i,38)+'<div><b>'+(i?tr('상대','Rival'):tr('나','Me'))+'</b><span><i></i></span></div><strong>0</strong></div>').join('')+'</div>'
const rows=[...document.querySelectorAll<HTMLElement>('.ds')]
let B:T[]=[],me:Side=side(),face:Record<string,string>={},picks:number[]=[],acked=0,begin=0,foe={triples:0,tray:0,gone:false},started=false,over=false,ended=false,sending=false,again=false,contact=performance.now(),combo=0,last=-Infinity,lastTick=-1,shakeUntil=0,offline=false
// 시작 맞추기 (2026-12-27): 서버 시계(t)와의 차이는 가장 빨리 온 답으로 잼. ld = 판 그림을 다 받음, soft = 지금 나가도 지지 않음
let off=0,rtt=Infinity,ld=0,soft=true,seedOn=-1
const now=()=>performance.now(),left=()=>Math.max(0,begin+LIMIT-Math.max(now(),begin))
// ---- 연습 상대: 2.4초에 하나씩(보통 사람보다 조금 느림), 덮이지 않은 타일만 보고 고름
let room:any=null
function bot(){if(!room||room.done||now()<room.begin)return;const p=room.players[1],b=B,s=p.s as Side,off=new Set([...s.tray,...s.gone]),on=b.filter(t=>!off.has(t.id)),av=on.filter(t=>!E.blocked(t,on));if(!av.length||now()<s.until)return
 const held=E.counts(b.filter(t=>s.tray.includes(t.id))),vis=E.counts(av);const v=(t:T)=>(held[t.k]===2?1000:0)+(vis[t.k]>=3-(held[t.k]||0)?100:0)+(held[t.k]||0)*25+Math.random()*60-(s.tray.length>=5&&!held[t.k]?120:0)
 const x=tapTile(b,s,av.sort((a,c)=>v(c)-v(a))[0].id,now());if(x==='match'&&s.triples>room.players[0].s.triples)room.first=1;p.seen=now();if(s.done&&!room.done){room.done=true;room.out=1}}
async function call(d:any){if(!S.demo)return api({...d,token:S.token})
 if(!room){room=newRoom('DEMO',Math.floor(Math.random()*1e6));room.players=['me','cpu'].map((tok,team)=>({tok,uid:tok,team,seen:now(),s:side()}));room.begin=now()+CD;room.end=room.begin+LIMIT;setInterval(bot,2400)}
 room.players[1].seen=now();return JSON.parse(JSON.stringify(act(room,'me',d,now())))}   // 서버처럼 복사본을 받음: 그대로 받으면 내 쟁반과 심판의 쟁반이 같은 것이 되어 두 번 눌림
// ---- 그리기
const views=new Map<number,{n:HTMLElement,sig:string}>()
let landing:number[]=[],order:number[]=[]
const tile=(id:number)=>B.find(t=>t.id===id)!
let geo={s:48,ux:0,uy:0,ox:0,oy:0,x0:0,y0:0},bounds={x0:0,x1:1,y0:0,y1:1}
function measure(){const h=fly.getBoundingClientRect(),z=h.width/fly.offsetWidth||1,b=board.getBoundingClientRect(),W=b.width/z,H=b.height/z,rx=bounds.x1-bounds.x0,ry=bounds.y1-bounds.y0,s=Math.floor(Math.min(W/(rx*.51+1),(H-6)/(ry*.525+1.022),58)*10)/10
 geo={s,ux:s*.51,uy:s*.525,x0:bounds.x0,y0:bounds.y0,ox:(b.left-h.left)/z+(W-(rx*.51+1)*s)/2,oy:(b.top-h.top)/z+(H-(ry*.525+1.022)*s)/2}}
function slot(i:number){const h=fly.getBoundingClientRect(),z=h.width/fly.offsetWidth||1,r=trayBox.children[Math.min(i,TRAY-1)].getBoundingClientRect();return {x:(r.left-h.left)/z,y:(r.top-h.top)/z,s:r.width/z}}
function view(id:number){let v=views.get(id);if(!v){const n=document.createElement('button');n.className='tl';n.dataset.id=String(id);n.innerHTML='<img alt="" draggable="false" src="./tiles/t/'+face[tile(id).k]+'.webp">';fly.append(n);v={n,sig:''};views.set(id,v);n.addEventListener('pointerdown',e=>{e.preventDefault();tap(id)});n.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tap(id)}})}return v.n}
const place=(n:HTMLElement,x:number,y:number,s:number,z:number)=>{n.style.transform='translate('+x.toFixed(1)+'px,'+y.toFixed(1)+'px) scale('+(s/geo.s).toFixed(3)+')';n.style.zIndex=String(z)}
function draw(){
 fly.style.setProperty('--s',geo.s+'px');const off=new Set([...me.tray,...me.gone]),on=B.filter(t=>!off.has(t.id)),hold=[...me.tray,...landing]
 for(const t of on){const n=view(t.id);n.classList.toggle('cov',E.blocked(t,on));n.classList.remove('held');place(n,geo.ox+(t.x-geo.x0)*geo.ux,geo.oy+(t.y-geo.y0)*geo.uy,geo.s,10+Math.round(t.z*400+t.y*8+t.x/4))}
 order=order.filter(i=>hold.includes(i));for(const i of hold)if(!order.includes(i)){const at=order.map(j=>tile(j).k).lastIndexOf(tile(i).k);at<0?order.push(i):order.splice(at+1,0,i)}
 order.forEach((id,i)=>{const n=view(id),p=slot(i);n.classList.remove('cov');n.classList.add('held');place(n,p.x,p.y,p.s,3000+i)})
 const live=new Set([...on.map(t=>t.id),...hold]);for(const [id,v] of views)if(!live.has(id)){v.n.remove();views.delete(id)}
 trayBox.classList.toggle('warn',me.tray.length>=TRAY-2&&!over);el('status').textContent=tr('남은 타일 ','Tiles left ')+(on.length+me.tray.length);score()
}
function score(){const all=Math.max(1,B.length/3);[me.triples,foe.triples].forEach((v,i)=>{const s=rows[i].querySelector('strong')!;if(s.textContent!==String(v)){s.textContent=String(v);if(!reduced)s.animate([{scale:1},{scale:1.45},{scale:1}],{duration:320})}(rows[i].querySelector('span i') as HTMLElement).style.width=100*v/all+'%';rows[i].classList.toggle('lead',v>(i?me.triples:foe.triples))})}
function comboShow(){el('combo').innerHTML='<small>COMBO</small>×'+combo;comboTimer(el('combo'),combo,5000)}
function say(s:string){if(el('name').textContent===s)return;el('name').textContent=s;document.body.classList.toggle('lesson',!!s)}
function toast(s:string){document.querySelector('.tmtoast')?.remove();const b=document.createElement('b');b.className='tmtoast';b.textContent=s;document.querySelector('main')!.append(b);b.animate([{opacity:0},{opacity:1,offset:.12},{opacity:1,offset:.85},{opacity:0}],{duration:1900}).onfinish=()=>b.remove()}
const pop=(ids:number[])=>{for(const id of ids){const v=views.get(id);if(!v)continue;const g=v.n.cloneNode(true) as HTMLElement;g.classList.add('ghost');fly.append(g);const tf=v.n.style.transform;g.animate([{transform:tf,opacity:1},{transform:tf+' scale(1.16)',opacity:1,offset:.3},{transform:tf+' scale(.2)',opacity:0}],{duration:reduced?80:280,easing:'ease-in',fill:'forwards'}).onfinish=()=>g.remove()}}
// ---- 누르기
function tap(id:number){
 if(!started||over||now()<begin||left()<=0)return
 const x=tapTile(B,me,id,now()),n=views.get(id)?.n
 if(x==='bad'||x==='wait'){sfx('locked');n?.firstElementChild?.animate([{transform:'translateX(0)'},{transform:'translateX(-4px)'},{transform:'translateX(4px)'},{transform:'none'}],{duration:200});return}
 picks.push(id);vibrate(8);sfx('tap')
 if(x==='match'){const three=me.gone.slice(-3);landing.push(...three);const t=now();combo=t-last<=5000?combo+1:1;last=t;const c=combo;draw()
  setTimeout(()=>{pop(three);landing=landing.filter(i=>!three.includes(i));draw();el('combo').innerHTML='<small>COMBO</small>×'+c;comboTimer(el('combo'),c,5000);sfx('match'+Math.min(5,c));vibrate(18);comboPop(board,50,4,c)},reduced?60:230)
  if(me.done){over=true;void sync()}
 }else if(x==='full'){shakeUntil=now()+LOCK;combo=0;comboShow();sfx('fail',.05);vibrate(60);draw();toast(tr('쟁반이 가득 찼어요! 모두 판으로 돌아갔어요','Tray full! Tiles went back to the board'));fly.classList.add('locked');setTimeout(()=>fly.classList.remove('locked'),LOCK);void sync()
 }else draw()
}
// ---- 서버와 맞추기
async function sync(full=0){
 if(ended)return;if(sending){again=true;return}sending=true
 const from=acked,send=picks.slice(0,120)
 try{const t0=now(),r=await call({op:'sync',from,picks:send,...(started?{seed:seedOn}:{})/* 어느 판에서 누른 것인지 */,...(full?{full:1}:{}),...(ld&&!started?{ld:1}:{})});if(ended)return;contact=now();offline=false
  if(r.t&&contact-t0<rtt){rtt=contact-t0;off=r.t-(t0+rtt/2);if(started&&r.at&&now()<begin-900)begin=r.at-off}
  soft=!r.started||!!r.soft
  if(!r.started&&r.out===undefined){if(r.wait?.go){void prep(r.seed);return}back(r);return}
  if(!started)start(r,now()-(now()-t0)/2)
  if(r.me?.state&&(r.bad||full)){me={...r.me.state,until:now()+r.me.state.until};picks=[];acked=r.n;over=false;landing=[]}
  else{const got=Math.max(0,r.n-acked);picks=picks.slice(got);acked=r.n}
  if(r.foe)foe=r.foe;draw()
  if(r.out!==undefined){void finish(r);return}
 }catch(e:any){const m=e?.message;if(m==='session'){void lost();return}if(now()-contact>AWAY+2000){done({void:true,cut:true,sub:tr('인터넷 연결이 끊겨 경기를 이어갈 수 없어요.','The connection was lost.')});return}offline=true}
 finally{sending=false}
 if(again){again=false;void sync()}
}
/** 시작 전으로 돌아감: 상대가 나갔거나 화면이 늦게 열림 → 같은 방에서 다시 기다림 */
function back(r:any){ended=true;clearInterval(clock);sessionStorage.setItem('tm:why',r.wait?.late?'late':r.count<2?'left':'');sessionStorage.setItem(KEY,JSON.stringify({...S,wait:1}));lobby()}
const setBoard=(seed:number)=>{B=boardOf(seed);face=assign([...new Set(B.map(t=>t.k))],50,seed)},bgOf=(seed:number)=>new URL(tmStageBg(1+seed%150),location.href).href
/** 둘 다 준비한 뒤: 판 그림과 배경을 미리 받고 서버에 알림(ld). 그림마다 세 번까지, 그래도 안 되면 빼고 시작 */
async function prep(seed:number){
 if(seedOn===seed)return;seedOn=seed;ld=0;setBoard(seed)
 const one=async(src:string)=>{for(let n=0;n<3;n++){if(await new Promise<boolean>(k=>{let got=false;const i=new Image(),t=setTimeout(()=>k(got),6000)/* 그림은 왔는데 푸는 일(decode)이 안 끝나면 받은 것으로 침 */,end=()=>{clearTimeout(t);k(true)};i.onload=()=>{got=true;(i.decode?.()||Promise.resolve()).then(end,end)};i.onerror=()=>{clearTimeout(t);setTimeout(()=>k(false),400)};i.src=src}))return}}
 await Promise.all([...new Set(Object.values(face))].map(id=>one('./tiles/t/'+id+'.webp')).concat(one(padMode()?padUrl(bgOf(seed)):bgOf(seed))))
 if(seedOn===seed&&!ended){ld=1;void sync()}
}
function start(r:any,at:number){
 started=true;seedOn=r.seed;setBoard(r.seed);begin=r.at?r.at-off:at-r.elapsed
 const xs=B.map(t=>t.x),ys=B.map(t=>t.y);bounds={x0:Math.min(...xs),x1:Math.max(...xs),y0:Math.min(...ys),y1:Math.max(...ys)}
 document.documentElement.style.setProperty('--stage-bg','url('+bgOf(r.seed)+')');setPad(bgOf(r.seed))
 el('status').dataset.stage=S.demo?tr('연습','Practice'):tr('대전','Battle');fly.classList.add('still');measure();draw();requestAnimationFrame(()=>requestAnimationFrame(()=>fly.classList.remove('still')));if(now()<begin)count()
 if(sessionStorage.getItem(INV))toast(tr('하던 경기를 마치면 초대받은 방으로 가요','Finish this match, then join the invited room'))
}
function count(){const box=document.createElement('div');box.className='tmcount';document.querySelector('main')!.append(box);document.body.classList.add('counting');let was='';const iv=setInterval(()=>{const l=begin-now();if(l>5000)return;const t=l>4000?'3':l>3000?'2':l>2000?'1':l>0?'READY':'START!';if(t!==was){was=t;box.textContent=t;box.classList.toggle('w',t.length>1);if(!reduced)box.animate([{transform:'scale(.4)',opacity:0},{transform:'scale(1.12)',opacity:1,offset:.5},{transform:'scale(1)'}],{duration:260});sfx(t==='START!'?'match3':'tap')}if(l<=0){clearInterval(iv);document.body.classList.remove('counting');setTimeout(()=>box.remove(),600)}},50)}
const clock=setInterval(()=>{if(!started&&!ended)say(offline?tr('다시 연결하는 중…','Reconnecting…'):seedOn<0?'':ld?tr('상대 화면이 열리기를 기다려요','Waiting for your rival\'s screen'):tr('판을 준비하는 중…','Getting the board ready…'));if(!started||ended)return
 const l=left(),n=Math.ceil(l/1000);el('clock').textContent=Math.floor(n/60)+':'+String(n%60).padStart(2,'0');const pg=el('progress');pg.style.width=100*l/LIMIT+'%';pg.style.background=n<=10?'#ef4c5b':n<=30?'#f5d658':'#55ffe0'
 musicRate(n<=10&&n>0?1.15:1);if(n<=10&&n>0&&n!==lastTick&&now()>begin){lastTick=n;sfx('tick')}
 if(combo&&now()-last>5000){comboEnd(el('combo'),combo,tr('끝','END'));combo=0;comboShow()}
 say(offline?tr('다시 연결하는 중…','Reconnecting…'):now()<begin-5000?tr('곧 시작해요','Starting soon'):foe.gone?tr('상대가 나갔어요','Rival left'):over&&!me.done?tr('결과를 확인하는 중…','Checking the result…'):now()<shakeUntil?tr('잠깐 쉬어요 ','Wait ')+Math.ceil((shakeUntil-now())/1000):'')
 if(!l&&!over){over=true;void sync();setTimeout(()=>void sync(),GRACE+350)}
},100)
let next=now()+700;setInterval(()=>{if(ended||now()<next)return;next=now()+(!started?700:now()<begin?1500:offline||!left()?1200:SYNC);if(started&&now()<begin-300&&(!soft||now()>begin-900))return;void sync()},200)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)void sync()})
function done(x:any){if(ended)return;ended=true;clearInterval(clock);musicRate(1);sessionStorage.removeItem(KEY);sessionStorage.setItem('tm:end',JSON.stringify({code:S.code,demo:S.demo,score:[0,0],...x}));lobby()}
const claim=()=>settle(S.token,n=>change(w=>{w.pearls+=n}))
const prize=(p:any)=>p.p?tr('\n진주 +','\nPearls +')+p.p:p.why==='zero'?tr('\n한 묶음도 못 맞춰서 진주는 없어요','\nNo pearls: you made no matches'):tr('\n오늘 대전 보상 완료','\nToday\'s battle rewards done')
/** 방이 이미 새 판으로 바뀌어 결과를 못 받음(오래 화면을 떠난 사이 상대가 다시 대전): 서버에 남은 결과로 진주를 받고 승패를 보여 줌. 점수는 모르므로 – */
async function lost(){
 if(ended)return;ended=true;over=true;const p=S.demo?null:await claim(),score=['–','–'];ended=false
 if(p?.ok)done({win:p.win,score,sub:tr('자리를 비운 사이 경기가 끝났어요','The match ended while you were away')+prize(p)})
 else if(p?.e==='left')done({win:false,score,sub:tr('연결이 오래 끊겨서 졌어요','You were disconnected too long')})
 else done({void:true,cut:true,sub:tr('인터넷 연결이 끊겨 경기를 이어갈 수 없어요.','The connection was lost.')})
}
async function finish(r:any){
 if(ended)return;over=true;const mine=r.seat,win=!r.forfeited&&r.out===mine
 if(r.out==='expired'){done({void:true,sub:tr('두 사람 모두 점수가 없거나 연결이 끊겼어요.','No score, or the connection was lost.')});return}
 ended=true;foe=r.foe||foe;score();sfx(win?'win':'fail',.2);vibrate(50);say(win?tr('승리!','Victory!'):tr('아깝게 졌어요','So close!'))
 const wait=new Promise(k=>setTimeout(k,900));let sub=r.forfeited?tr('연결이 오래 끊겨서 졌어요','You were disconnected too long'):r.foe?.gone&&win?tr('상대가 나가서 승리했어요','Rival left · You win'):me.done?tr('판을 먼저 다 비웠어요!','You cleared the board first!'):win?tr('3개 모으기를 더 많이 했어요','You made more matches'):foe.triples*3>=B.length?tr('상대가 먼저 다 비웠어요','Your rival cleared it first'):foe.triples===me.triples?tr('동점 · 상대가 먼저 도착했어요','Tie · your rival got there first'):tr('상대가 더 많이 모았어요','Your rival made more matches')
 if(!S.demo&&!r.forfeited){const p=await claim();if(p?.ok)sub+=prize(p);else if(!p||p.e==='net')sub+=tr('\n인터넷 문제로 진주를 아직 못 받았어요\n대전 방에 들어오면 다시 확인해요','\nPearls not received yet (connection)\nWe\'ll check again in the lobby')}else if(S.demo)sub+=tr('\n연습은 진주가 없어요','\nNo pearls in practice')
 await wait;ended=false;done({win,score:[r.me?.triples??me.triples,foe.triples],sub})
}
async function leave(sure=false){if(ended)return;const free=()=>soft&&(!started||now()<begin-Math.max(400,rtt))/* 나간다는 소식이 서버에 닿을 여유: 인터넷이 느리면 그만큼 더 */,was=!sure&&!S.demo&&free();if(!await ask(S.demo?tr('연습을 끝낼까요?','End practice?'):was?tr('시작 전이라 나가도 지지 않아요.\n나갈까요?','Leaving before the start is not a loss.\nLeave?'):tr('지금 나가면 져요.\n나갈까요?','Leaving now counts as a loss.\nLeave?'),tr('나가기','Leave'),tr('취소','Cancel'),'no'))return;if(ended)return;if(was&&!free())return leave(true)/* 묻는 사이 시작했으면 지는 것을 알리고 다시 물음 */;ended=true;try{await call({op:'leave'})}catch{};sessionStorage.removeItem(KEY);if(sessionStorage.getItem(INV))lobby();else location.replace('./triple.html')}
let rz=0;addEventListener('resize',()=>{clearTimeout(rz);rz=window.setTimeout(()=>{if(!started)return;fly.classList.add('still');measure();draw();requestAnimationFrame(()=>fly.classList.remove('still'))},80)})
addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
window.addEventListener('pointerdown',()=>{preload();music(3,()=>1)},{once:true})
comboShow();document.body.classList.add('ready')
if(new URLSearchParams(location.search).get('qa')==='1'||sessionStorage.getItem('tm:qa'))(window as any).__tb={get me(){return me},get foe(){return foe},get B(){return B},get begin(){return begin},get over(){return over},tap,left}
void sync(1)   // 새로 고침했으면 서버에 있는 내 상태로 이어서
}
