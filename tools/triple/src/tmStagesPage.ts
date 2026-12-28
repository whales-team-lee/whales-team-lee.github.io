import './tablet'
import {music} from './music'
import {openSettings} from './settingsPop'
import {mountWallet} from './walletPill'
import {tr,en} from './wallet'
import {unlocked,limit,type RecordBook} from './stages'
import {PER_SCENE,setPad} from './scenes'
import {tmSceneOf as sceneOf,tmStageName as stageName,tmStageBg as stageBg} from './tmScenes'
import {mcb,round,el,info} from './battleUi'
import './stages.css'
import './triple.css'
document.documentElement.lang=en?'en':'ko'
const $=(s:string)=>document.getElementById(s)!
const main=document.querySelector('main')!
const pop=$('pop') as HTMLDialogElement
let book:RecordBook={}
try{book=JSON.parse(localStorage.getItem('whales:triple:solo:v1')||'{}')??{}}catch{}
const cur=unlocked(book)
const PER=PER_SCENE,pages=Math.ceil(limit/PER)
let page=Math.floor((cur-1)/PER)
const play=(n:number)=>location.href='./triple_play.html?stage='+n
main.querySelector('h2')!.textContent=tr('스테이지','Stages')
$('stars').textContent=String(Object.values(book).reduce((a,r)=>a+(r?.stars||0),0))
$('cur').textContent=tr('STAGE '+cur+' 도전 중','Now on STAGE '+cur)
$('go').querySelector('span')!.textContent='STAGE '+cur+tr(' 시작',' Start')
$('go').onclick=()=>play(cur)
$('tip').textContent=tr('아이템 없이 깨면 별 3개를 받아요','Clear without items for 3 stars')
$('gear').onclick=()=>openSettings(pop)
function stars(n:number,size='s'){
 const b=el('span','st '+size)
 for(let i=0;i<3;i++){const im=new Image();im.alt='';im.src='./ui/star.webp';if(i>=n)im.className='off';b.append(im)}
 return b
}
function detail(n:number){
 const r=book[n]!
 pop.replaceChildren();pop.className='ribbon stagePop'
 const x=round('close',tr('닫기','Close'),()=>pop.close());x.classList.add('x')
 pop.append(el('h2','','STAGE '+n),x,stars(r.stars,'l'),el('p','scene',stageName(n)),mcb(tr('다시 도전','Try again'),'y primary','retry',()=>play(n)))
 pop.showModal()
}
function draw(){
 const from=page*PER+1,to=Math.min(limit,from+PER-1),sc=sceneOf(from)
 $('scene').textContent=sc?stageName(from):tr('새로운 바다','New sea')
 $('range').textContent='STAGE '+from+' ~ '+to
 main.style.setProperty('--sg-bg','url('+new URL(stageBg(from),location.href).href+')');setPad(stageBg(from))
 ;($('prev') as HTMLButtonElement).disabled=page<=0
 ;($('next') as HTMLButtonElement).disabled=page>=pages-1
 const cells=$('cells');cells.replaceChildren()
 for(let n=from;n<=to;n++){
  const b=document.createElement('button')
  const done=!!book[n]?.stars,now=n===cur
  b.className='cell '+(now?'cur':done?'done':'lock')
  if(n%10===0)b.classList.add('ta')
  if(now){b.innerHTML='<b>'+n+'</b><img alt="" src="./ui/play.webp">';b.onclick=()=>play(n)}
  else if(done){b.innerHTML='<b>'+n+'</b>';b.append(stars(book[n]!.stars));b.onclick=()=>detail(n)}
  else{b.innerHTML='<img alt="" src="./ui/lock.png"><small>'+n+'</small>';b.setAttribute('aria-label','STAGE '+n+' '+tr('잠김','locked'));b.onclick=()=>b.animate([{transform:'translateX(0)'},{transform:'translateX(-5px)'},{transform:'translateX(5px)'},{transform:'translateX(0)'}],{duration:260})}
  cells.append(b)
 }
}
$('prev').onclick=()=>{if(page>0){page--;draw()}}
$('next').onclick=()=>{if(page<pages-1){page++;draw()}}
draw()

mountWallet(document.querySelector('.ar-top')!)

// 홈과 같은 배경음을 이어서 재생(첫 터치 뒤 시작)
window.addEventListener('pointerdown',()=>music(0,()=>true),{once:true})
