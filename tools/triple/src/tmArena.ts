// 트리플매치 1:1 대전 방 (2026-12-26): 방 코드·기다리기·결과. 화면은 마린커넥트 대전 로비와 같은 틀, 경기는 tmBattle.ts
import './tablet'
import {openSettings} from './settingsPop'
import {mountWallet} from './walletPill'
import {applyQuality} from './preferences'
import {music} from './music'
import {change,tr,en} from './wallet'
import {newCode,avatar,mcb,card,el,info,result,ui} from './battleUi'
import {api,settle,owed,KEY,INV,type Session} from './tmNet'
import './tmTheme.css'
document.documentElement.lang=en?'en':'ko';applyQuality()
const $=(s:string)=>document.getElementById(s)!
const main=document.querySelector('main')!,pop=$('pop') as HTMLDialogElement,note=$('note'),lobby=$('lobby'),title=main.querySelector('h2')!
const params=new URLSearchParams(location.search)
let token='',timer=0
const RULES=()=>tr('두 사람이 똑같은 판을 각자 풀어요.\n먼저 다 비우면 바로 이겨요.\n2분이 지나면 3개 모으기를 더 많이 한 사람이 이겨요.\n쟁반 7칸이 가득 차면 모두 판으로 돌아가고 2초 쉬어요.\n아이템은 쓸 수 없어요.','You both solve the same board on your own.\nClear it first and you win at once.\nAfter 2 minutes, more matches wins.\nA full tray of 7 goes back to the board and you wait 2 seconds.\nNo items.')
title.textContent=tr('트리플매치 대전','Triple Match battle')
$('help').onclick=()=>info(pop,tr('대전 방법','How to play'),RULES()+tr('\n\n친구와 대전하는 법\n1. 초대하기로 방 코드를 보내요.\n2. 친구는 방 코드 칸에 같은 코드를 넣어요.\n3. 두 사람 모두 1 : 1 대전을 누르면 시작해요.','\n\nPlay with a friend\n1. Send the room code with Invite.\n2. Your friend enters the same code.\n3. Both tap 1 vs 1 to start.'))
const code=document.createElement('input')
code.className='code';code.maxLength=5;code.autocapitalize='characters';code.spellcheck=false;code.setAttribute('aria-label',tr('방 코드','Room code'))
code.value=(params.get('code')||newCode()).toUpperCase().replace(/[^0-9A-Z]/g,'').slice(0,5)
code.oninput=()=>{code.value=code.value.toUpperCase().replace(/[^0-9A-Z]/g,'')};code.onfocus=code.onclick=()=>setTimeout(()=>code.select(),0)
async function invite(){
 const c=code.value,url=new URL('../?go=tm&code='+c,location.href).href,text=tr('트리플매치 대전! 방 코드 ','Triple Match battle! Room code ')+c
 try{if(navigator.share){await navigator.share({title:'TRIPLE MATCH',text,url});return}await navigator.clipboard.writeText(text+'\n'+url);note.textContent=tr('초대 링크를 복사했어요','Invite link copied')}catch{note.textContent=tr('방 코드: ','Room code: ')+c}
}
const battle=(s:Session)=>{sessionStorage.setItem(KEY,JSON.stringify(s));location.replace('./triple_battle.html')}
function show(){
 const art=new Image();art.className='hero';art.alt='';art.src=ui('battle')
 const c=card(),row=el('div','row')
 row.append(mcb(tr('바꾸기','New'),'w sm','retry',()=>{code.value=newCode()}),mcb(tr('초대하기','Invite'),'b sm','share',invite))
 c.append(el('p','label',tr('방 코드 · 눌러서 친구 코드 입력','Room code · tap to enter a friend\'s code')),code,row)
 lobby.replaceChildren(art,c,mcb(tr('1 : 1 대전','1 vs 1'),'y big','battle',go),mcb(tr('컴퓨터와 연습','Practice vs CPU'),'g','play',()=>battle({token:'',code:'',demo:true})))
 note.textContent=tr('같은 방 코드로 들어온 친구와 대결해요','Battle a friend who enters the same room code')
}
function waiting(r:any){
 title.textContent=tr('대전 준비','Get ready');note.textContent=tr('TIP · 밑에 깔린 타일을 먼저 열어 주면 편해요','TIP · Uncover buried tiles early')
 const c=card(),slots=el('div','slots')
 const side=(t:number)=>{const s=el('div','slot t'+t),on=t<r.count;s.innerHTML=avatar(t,84,!on);s.append(el('small','',t===r.seat?tr('나','Me'):on?tr('상대','Rival'):tr('기다리는 중','Waiting')));return s}
 slots.append(side(0),el('b','vsTxt','VS'),side(1))
 const dots=el('div','dots');dots.innerHTML='<i></i><i></i><i></i>'
 c.append(el('h3','',tr('상대를 기다리는 중…','Waiting for a rival…')),slots,dots,el('p','label',tr('방 코드 ','Room ')+code.value+' · '+r.count+' / 2'),mcb(tr('친구 초대하기','Invite a friend'),'b','share',invite))
 lobby.replaceChildren(c)
}
function fail(a:string,b:string){clearTimeout(timer);token='';info(pop,a,b);pop.onclose=()=>location.replace('./triple_arena.html?code='+code.value)}
let bad=0,seen=-1
async function poll(){
 if(!token)return
 try{const r=await api({op:'sync',token,from:0,picks:[]});if(!token)return;bad=0
  if(r.started){battle({token,code:code.value,demo:false});return}
  if(seen!==r.count){seen=r.count;waiting(r)}
 }catch(e:any){if(++bad>=4||e?.message==='session'){fail(tr('접속 실패','Connection failed'),tr('방 코드나 인터넷을 확인해 주세요.','Check the room code and your connection.'));return}}
 timer=window.setTimeout(poll,2000)   // 기다리는 동안 2초마다 (서버 부르는 횟수를 아낌)
}
/** 방금 끝난 방: 상대가 결과를 받을 때까지(길어도 5초) 기다렸다가 저절로 들어감 */
function holding(){
 title.textContent=tr('대전 준비','Get ready');note.textContent=''
 const c=card(),dots=el('div','dots');dots.innerHTML='<i></i><i></i><i></i>'
 c.append(el('h3','',tr('새 판을 준비하는 중…','Setting up a new match…')),dots,el('p','label',tr('곧 저절로 들어가요','You\'ll join in a moment')))
 lobby.replaceChildren(c)
}
async function go(){
 if(!/^[0-9A-Z]{4,5}$/.test(code.value)){note.textContent=tr('방 코드는 숫자 4자리와 영어 1자리예요','Room code: 4 digits + 1 letter');return}
 lobby.replaceChildren();note.textContent=tr('연결 중…','Connecting…')
 const id=localStorage.getItem('whales:player')||crypto.randomUUID().slice(0,6);localStorage.setItem('whales:player',id)
 try{
  for(let n=0;!token;n++)try{token=(await api({op:'join',id,code:code.value})).token}catch(e:any){if(e?.message!=='wait'||n>=9)throw e;if(!n)holding();await new Promise(k=>setTimeout(k,1000))}
  seen=-1;await poll()}
 catch(e:any){const m=e?.message;m==='login'?fail(tr('카카오 회원만','Members only'),tr('대전은 카카오 로그인 뒤에 할 수 있어요.\n컴퓨터와 연습은 그냥 할 수 있어요.','Log in with Kakao to battle.\nPractice vs CPU is open to all.')):m==='full'?fail(tr('들어갈 수 없어요','Room full'),tr('이 방은 이미 가득 찼거나 경기가 시작됐어요.','This room is full or already playing.')):fail(tr('접속 실패','Connection failed'),tr('방 코드나 인터넷을 확인해 주세요.','Check the room code and your connection.'))}
}
$('exit').onclick=e=>{if(!token)return;e.preventDefault();const t=token;token='';clearTimeout(timer);void api({op:'leave',token:t}).catch(()=>0).finally(()=>location.href='./triple.html')}
mountWallet(document.querySelector('.ar-top')!)
$('gear').onclick=()=>openSettings(pop)
window.addEventListener('pointerdown',()=>music(3,()=>1),{once:true})
const get=(k:string)=>{try{return JSON.parse(sessionStorage.getItem(k)||'null')}catch{return null}}
const end=get('tm:end'),live=get(KEY) as Session|null,again=get('tm:again');sessionStorage.removeItem('tm:end');sessionStorage.removeItem('tm:again')
// 초대받은 방(주소의 코드)이 하던 경기와 다르면: 그 경기를 먼저 이어 하고(버리면 지니까) 초대 코드는 남겨 두었다가 끝난 뒤 방 코드 칸에 넣음
const asked=params.get('code')?code.value:'',ok=/^[0-9A-Z]{4,5}$/.test(asked)
if(!end&&live?.token){if(asked){if(ok&&asked!==live.code)sessionStorage.setItem(INV,asked);else sessionStorage.removeItem(INV)}battle(live)}
else{
const invite=ok?asked:sessionStorage.getItem(INV)||'';sessionStorage.removeItem(INV)
if(invite){code.value=invite;history.replaceState(null,'','?code='+invite)}   // 새로 고침해도 초대 코드가 남게
if(end){   // 경기가 끝나고 돌아옴
 if(!invite)code.value=end.code||code.value
 show()
 if(end.void)info(pop,end.cut?tr('연결 끊김','Disconnected'):tr('경기 무효','Match void'),end.sub)
 else result(pop,{win:end.win,score:end.score,sub:end.sub,againLabel:invite&&!end.demo?tr('초대받은 방으로','Join invited room'):undefined,again:()=>{if(end.demo){battle({token:'',code:'',demo:true});return}pop.close();void go()},rounds:[['home',tr('홈','Home'),()=>location.href='./triple.html'],['retry',tr('대전 방','Lobby'),()=>pop.close()]]})
}else{show();if(again)void go()}
// 지난 경기에서 인터넷이 끊겨 못 받은 진주를 다시 물음
void (async()=>{for(const t of owed()){const p=await settle(t,n=>change(w=>{w.pearls+=n}));if(!p||p.e==='net')break;if(p.p>0)note.textContent=tr('지난 대전 진주 +','Pearls from last battle +')+p.p}})()
}
