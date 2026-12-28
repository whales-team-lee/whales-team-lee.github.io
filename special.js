/* 요일 놀이 (2026-12-27 대표 결정): 보물찾기(수·토) · 고양이 찾기(일). 규칙·진주는 docs/지침/레벨_보상_퀴즈.md '요일 퀘스트', docs/진주경제_상점.md.
   index.html이 부르는 곳: card(퀘스트 창) · start · step(걷기 다음) · floor(바닥 그린 뒤) · cats(숨은 고양이) · at(화면이 볼 곳) · over(맨 위) · lock(움직임 멈춤) · kind(하는 중인 놀이)
   숨은 자리는 special/spots.json(게임 좌표의 칸 번호). 맵이나 물건 자리를 바꾸면 다시 계산할 것. 어떤 자리도 서버나 다른 회원에게 보내지 않음.
   하루 한 번·단계·진주는 서버 sp_start·sp_end(docs/supabase_special.sql). 비회원이거나 서버 문장을 아직 안 넣었으면 기기에서 계산.
   하는 중인 판은 wr_sp(이 기기에만, account.js LOCAL)에 두어 앱을 껐다 켜도 같은 자리에서 이어짐. 단계와 오늘 결과는 wr_spl */
window.SP=(()=>{
let E,P,cx,cam,W2S,SPOT=null,g=null,busy=false,fx=[],bar,dock,now=0;
const $=(s,e=document)=>e.querySelector(s),dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y),rnd=(a,b)=>a+Math.random()*(b-a),pick=a=>a[Math.random()*a.length|0],band=l=>l<=3?0:l<=6?1:2;
/* 단계 구간(1~3 · 4~6 · 7~10). 거리 1칸 = 0.5m
   보물: n 바늘이 움직이는 거리, s 바늘이 도는 거리, w 흔들림 [기본, 거리마다], f 가짜 신호, b 모두 찾기 보너스, free 세 개 한꺼번에
   고양이: hr 야옹이 들리는 거리, iv 우는 간격(초), sp 뛰면 놀라는 거리(게임의 빠른 걸음 26.5에 맞춤, 예시 23에서 8·12·16), fl 달아나는 횟수, mv 걸어가도 옮김 */
const MD=[{n:40,s:4,w:[4,.52],f:0,b:1},{n:28,s:3.2,w:[7,.9],f:1,b:3},{n:20,s:3,w:[9,1.3],f:3,b:5,free:1}],
 CM=[{hr:60,iv:4,sp:9,fl:1,b:1},{hr:40,iv:6,sp:14,fl:2,b:3},{hr:24,iv:9,sp:18,fl:3,mv:1,b:5}],
 AREA=[['해변',[0,1,2]],['풀장과 요가장 쪽',[3,4,5,11]],['건물이 모인 아래쪽',[6,8,10]]],HOME={x:294,y:326},DIGS=5,LIM=300,
 /* 유물: [파일, 이름, 등급 0·1 희귀·2 전설, 한 줄]. 나올 비율은 등급마다 20·15·5, 진주 2·5·15 */
 RI=[['float','유리 부표',0,'플라스틱이 나오기 전에 어부들이 그물을 띄우던 유리공이에요.'],['tewak','해녀 테왁',0,'해녀가 물 위에서 안고 쉬던 도구예요. 옛날에는 박으로 만들었어요.'],['coin','옛 동전',0,'뱃사람의 주머니에서 떨어진 것 같은 은빛 동전이에요.'],['bottle','유리병 편지',0,'누군가 바다에 띄워 보낸 편지예요. 글씨가 번져 읽을 수 없어요.'],['lantern','등대 랜턴',1,'전기가 없던 시절 등대지기가 들고 다니던 기름등이에요.'],['helmet','놋쇠 잠수 헬멧',2,'1800년대부터 쓰인 잠수 헬멧이에요. 배 위에서 호스로 공기를 보내 주었어요.']],
 PR=[2,5,15],WT=[20,15,5],RN=['','희귀','전설'],CAT=[['cat_gray','회색이'],['cat_black','검정이'],['cat_cheese','치즈']],NM={chest:'보물찾기',cat:'고양이 찾기'};
const DET='<svg viewBox="0 0 140 146" aria-hidden="true"><path d="M46 108h48v26a8 8 0 0 1-8 8H54a8 8 0 0 1-8-8z" fill="#12606F" stroke="#1D2B33" stroke-width="5" stroke-linejoin="round"/><circle cx="70" cy="66" r="58" fill="#1C8C9A" stroke="#1D2B33" stroke-width="5"/><path d="M12 66a58 58 0 0 0 116 0a58 44 0 0 1-116 0z" fill="#126A77"/><circle cx="70" cy="66" r="58" fill="none" stroke="#1D2B33" stroke-width="5"/><circle cx="70" cy="66" r="43" fill="#FFFDF6" stroke="#1D2B33" stroke-width="5"/><g stroke="#9DB6BA" stroke-width="4" stroke-linecap="round"><path d="M70 30v6M70 96v6M34 66h6M100 66h6M45 41l4 4M91 87l4 4M95 41l-4 4M45 91l4-4"/></g><g class="nd"><path d="M70 32l10 34H60z" fill="#F2614B" stroke="#1D2B33" stroke-width="4" stroke-linejoin="round"/><path d="M70 100L60 66h20z" fill="#C9D6D8" stroke="#1D2B33" stroke-width="4" stroke-linejoin="round"/></g><circle cx="70" cy="66" r="6" fill="#1D2B33"/><circle class="led" cx="70" cy="126" r="9" fill="#5B3A36" stroke="#1D2B33" stroke-width="4"/></svg>';
const im={};const art=k=>im[k]||(im[k]=Object.assign(new Image(),{src:'special/'+k+'.svg?v=1'})),pic=k=>`<img src="special/${k}.svg?v=1" alt="">`;
/* ---- 기록 ---- */
/* 서버 답은 6초까지만 기다림: 답이 없으면 놀이가 멈춘 채로 남음. 늦게 닿아도 같은 판이라 두 번 받지 않음(tk) */
const call=(n,a)=>Promise.race([E.chRpc(n,a),new Promise(r=>setTimeout(r,6000,{err:'late'}))]);
const uid=()=>{try{return localStorage.getItem('ac_uid')||''}catch(e){return''}},keep=()=>{const s=E.jget('wr_sp',null);return s&&s.u===uid()?s:null},
 save=()=>{if(g)E.store('wr_sp',JSON.stringify(g.s))},lvl=()=>E.jget('wr_spl',{})||{},doneToday=k=>{const l=lvl();return l.d===E.day()&&l.k===k?l:null};
/* 씨앗이 같으면 자리도 같음: 앱을 껐다 켜도 자리가 바뀌지 않음 */
function rng(a){return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
function relics(r){const L=[0,1,2,3,4,5],o=[];while(o.length<3){let z=r()*L.reduce((a,i)=>a+WT[RI[i][2]],0),k=0;while((z-=WT[RI[L[k]][2]])>0)k++;o.push(L.splice(k,1)[0])}return o.join('')}
const pearls=s=>{const b=band(s.lv),n=s.got.length;return s.k==='cat'?n*3+(n===3?CM[b].b:0):[...s.r].slice(0,n).reduce((a,c)=>a+PR[RI[+c][2]],0)+(n===3?MD[b].b:0)};
/* 시작: 회원은 서버가 단계·씨앗·유물을 정함 */
async function begin(k){const local=()=>{const s=Math.random()*2147483647|0;return{k,d:E.day(),lv:Math.min(10,Math.max(1,lvl()[k]||1)),s,r:k==='chest'?relics(Math.random):'',u:uid()}};
 if(!E.acIn())return local();const r=await call('sp_start',{p_k:k});if(r.err==='PGRST202')return local();if(r.err||!r.d){E.toast('연결이 안 돼요. 잠시 뒤 다시 해 주세요');return null}
 if(r.d.done){mark(k,r.d);E.toast('오늘은 이미 했어요');return null}if(r.d.e){E.toast('지금은 할 수 없어요');return null}return{k,d:r.d.d,lv:r.d.lv,s:r.d.s,r:r.d.r||'',u:uid(),sv:1,tk:Math.random().toString(36).slice(2,12)}}/* tk: 이 기기의 판 표시(두 기기에서 두 번 받지 않게) */
function mark(k,r){const l=lvl();l[k]=r.lv;l.d=r.d;l.k=k;l.n=r.n;l.p=r.p;E.store('wr_spl',JSON.stringify(l))}
/* 끝내기: 찾은 수를 알리고 진주를 받음. 서버에 못 보냈으면 wr_sp에 남겨 두었다가 다시 보냄. 돌려줌 = 받은 진주(null 아직) */
let paying=false,dup=false;async function settle(){const s=keep();if(!s||s.end==null||paying)return null;paying=true;dup=false;try{let p=pearls(s),n=s.got.length,lv=Math.min(10,s.lv+(s.got.length===3?1:0));
 if(s.sv){if(!E.acIn())return null;const r=await call('sp_end',{p_d:s.d,p_n:s.end,p_t:s.tk||''});if(r.err||!r.d||r.d.e==='login')return null;p=+r.d.p||0;lv=+r.d.lv||s.lv;if(r.d.dup){dup=true;n=+r.d.n||0}}
 const l=lvl();if(l.d&&l.d>s.d)l[s.k]=Math.max(l[s.k]||1,lv),E.store('wr_spl',JSON.stringify(l));else mark(s.k,{lv,d:s.d,n,p});
 E.store('wr_sp','');if(dup)return 0;if(p)E.gain(p,NM[s.k]);return p}finally{paying=false}}
/* 지난 날에 하다 만 판은 그때까지 찾은 만큼 받고 끝냄. 못 보낸 결과도 다시 보냄 */
const late=s=>!!s&&(s.end!=null||s.d!==E.day());async function flush(){const s=keep();if(!late(s)||g)return;if(s.end==null){s.end=s.got.length;E.store('wr_sp',JSON.stringify(s))}await settle()}
/* ---- 소리 ---- */
function beep(ns,ty='triangle',v=.12){if(!E.snd())return;try{const A=E.ac();let t=A.currentTime;for(const[f,d]of ns){const o=A.createOscillator(),q=A.createGain();o.type=ty;o.frequency.setValueAtTime(f,t);q.gain.setValueAtTime(v,t);q.gain.exponentialRampToValueAtTime(.001,t+d);o.connect(q).connect(A.destination);o.start(t);o.stop(t+d);t+=d*.7}}catch(e){}}
function meow(v=1,up,pan=0){if(!E.snd())return;try{const A=E.ac(),t=A.currentTime,o=A.createOscillator(),f=A.createBiquadFilter(),q=A.createGain(),D=up?.3:.55;o.type='sawtooth';o.frequency.setValueAtTime(up?700:480,t);o.frequency.linearRampToValueAtTime(up?1100:820,t+D*.35);o.frequency.linearRampToValueAtTime(up?800:430,t+D);f.type='bandpass';f.Q.value=1.6;f.frequency.setValueAtTime(900,t);f.frequency.linearRampToValueAtTime(2000,t+D*.4);f.frequency.linearRampToValueAtTime(800,t+D);q.gain.setValueAtTime(.001,t);q.gain.linearRampToValueAtTime(.16*v,t+.06);q.gain.exponentialRampToValueAtTime(.001,t+D);o.connect(f).connect(q);let z=q;if(pan&&A.createStereoPanner){z=A.createStereoPanner();z.pan.value=pan;q.connect(z)}z.connect(A.destination);o.start(t);o.stop(t+D)}catch(e){}}
/* ---- 퀘스트 창 ---- */
const cats=(got=[0,1,2],h=92)=>{const s=h/134;return `<div class="cats">${CAT.map(([k],i)=>{const m=E.PETS.sheets[k];return `<i style="${got.includes(i)?'':'opacity:.25;'}width:${84*h/92}px;height:${h}px;background-image:url(${m.img});background-size:${m.fw*4*s}px auto;background-position:${42*h/92-75*s}px ${-(m.fh*4+6)*s}px"></i>`}).join('')}</div>`};
function card(k,lock){const s=keep(),d=doneToday(k),on=s&&s.k===k&&s.d===E.day()&&s.end==null,lv=on?s.lv:lvl()[k]||1,c=k==='chest';
 return `<div class="spc"><div class="pic">${c?DET:cats()}</div><h3>${NM[k]}<em>${lv}단계</em></h3><p>${d?(c?`유물 ${d.n}개를 찾았어요`:`고양이 ${d.n}마리를 찾았어요`):c?'땅속에 묻힌 옛 다이빙 유물 3개를 찾아요. 탐지기 바늘이 빙글빙글 돌면 파세요. 5번까지 팔 수 있어요.':'나무와 건물 뒤에 숨은 고양이 3마리를 5분 안에 찾아요. 뛰면 놀라서 달아나요.'}</p>${d?`<div class="gn">${E.gTxt(d.p,0)}</div>`:''}${lock?`<p class="hs qlk">${lock}</p>`:''}<button type="button" class="go" data-q="${k}"${lock||d?' disabled':''}>${d?'완료':on?'이어서 하기':'시작하기'}</button></div>`}
function popup(html,label,btn,f){const el=document.createElement('div');el.className='hsheet';el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-label',label);el.innerHTML=`<div class="hcard chs"><div class="spc">${html}</div><button type="button" class="go">${btn}</button></div>`;document.body.appendChild(el);const b=$('button',el);b.onclick=()=>{el.remove();f()};b.focus();return el}
/* ---- 시작 ---- */
async function start(k){if(g||busy)return;if(E.riding()){E.toast('배에서 내린 뒤에 할 수 있어요');return}if(E.DW.o){E.toast('산책을 마치면 할 수 있어요');return}if(doneToday(k))return;busy=true;
 try{if(!SPOT)SPOT=await Promise.race([fetch('special/spots.json?v=1').then(r=>r.json()),new Promise((_,n)=>setTimeout(n,6000))])/* 6초까지만 기다림: 답이 없으면 다시 누를 수 있게 */.then(j=>({dig:j.dig.map(([z,L])=>[z,L.map(q=>[q[0]+.5,q[1]+.5])]),cat:j.cat.map(L=>L.map(q=>[q[0]+.5,q[1]+.5]))}));
  await flush();if(late(keep())){E.toast('연결이 안 돼요. 잠시 뒤 다시 해 주세요');return}if(doneToday(k))return;/* 못 보낸 지난 판부터: 새로 시작하면 그 진주와 단계를 잃음 */
  let s=keep();if(!s||s.k!==k||s.d!==E.day()||s.end!=null){s=await begin(k);if(!s)return;s.got=[];s.t=0;if(k==='chest'){s.dg=DIGS;s.fx=[]}else s.fl=[]}
  E.off();now=0;fx=[];g={k,s,V:(k==='cat'?CM:MD)[band(s.lv)],b:band(s.lv),lock:0,tr:[],ho:[],nx:0,bl:0,an:0,sp:0};save();document.documentElement.classList.add('spon');window.WX&&WX.play(true);
  if(k==='chest'){RI.forEach(q=>art(q[0]));chestInit()}else catInit();hud(1)}catch(e){E.toast('연결이 안 돼요. 잠시 뒤 다시 해 주세요')}finally{busy=false}}
function stop(){g=null;fx=[];bar.hidden=dock.hidden=true;document.documentElement.classList.remove('spon');window.WX&&WX.play(false)}
/* 잠깐 멈추기: 오늘 안에 퀘스트 창에서 이어서 함(공식 세션에 다녀올 때) */
function pause(){if(!g||g.lock||g.rv)return;save();stop();E.toast('오늘 안에 이어서 할 수 있어요')}
/* ---- 보물찾기 ---- */
function chestInit(){const r=rng(g.s.s),pk=a=>a[r()*a.length|0],shuf=a=>{a=a.slice();for(let i=a.length;i>1;){const j=r()*i--|0;[a[i],a[j]]=[a[j],a[i]]}return a},far=(x,y,m,L)=>L.every(q=>Math.hypot(q.x-x,q.y-y)>m),dig=SPOT.dig;g.ts=[];
 if(g.V.free){for(let i=0;i<4000&&g.ts.length<3;i++){const z=pk(dig),[x,y]=pk(z[1]);if(far(x,y,60,g.ts)&&Math.hypot(x-HOME.x,y-HOME.y)>30)g.ts.push({x,y,z:z[0],fk:[]})}
  const F=[];for(let i=0;i<4000&&F.length<g.V.f;i++){const[x,y]=pk(pk(dig)[1]);if(far(x,y,26,[...g.ts,...F]))F.push({x,y,fake:1})}g.ts[0].fk=F}
 else for(const[z,L]of g.b?shuf(AREA).map(([t,z])=>[t,dig[pk(z)][1]]):shuf(dig).slice(0,3)){const[x,y]=pk(L),t={x,y,z,fk:[]};for(const[a,b]of shuf(L)){if(t.fk.length>=g.V.f)break;if(far(a,b,14,[t,...t.fk]))t.fk.push({x:a,y:b,fake:1})}g.ts.push(t)}
 g.ts.forEach((t,i)=>{t.i=i;t.fk.forEach((f,j)=>f.i=i*4+j)});
 dock.innerHTML=DET+'<button type="button" id="spDig"></button>';dock.hidden=false;$('#spDig').onclick=digGo;digBtn();const q=g.s.lh;/* 다 찾았거나 다 판 뒤 앱이 꺼졌던 판이면 바로 끝냄 */if(!left().length)fin();else if(g.s.dg<=0)reveal(q&&{x:q[0],y:q[1]},q&&q[2]);else next(1)}
const left=()=>g.ts.filter(t=>!g.s.got.includes(t.i)),aim=()=>g.V.free?left():left().slice(0,1),fakes=()=>(g.V.free?g.ts[0].fk:(aim()[0]||{fk:[]}).fk).filter(f=>!g.s.fx.includes(f.i)),near=()=>aim().reduce((a,b)=>dist(P,b)<dist(P,a)?b:a);
function next(first){const t=aim()[0];g.nx=0;if(g.V.free){if(first)E.say('리조트 어딘가에 유물이 묻혀 있어요. 돌아다니며 신호를 찾아요',4.5)}else if(t)E.say(g.b?`이번 보물은 ${E.KT(t.z)} 어딘가에 있어요`:`이번 보물은 ${E.KT(t.z)}에 있어요`,3.6)}
function digBtn(){const b=$('#spDig');if(b){b.innerHTML=E.KT('파기')+`<small>${E.KT(g.s.dg+'번')}</small>`;b.disabled=g.s.dg<=0}}
function digGo(){if(!g||g.k!=='chest'||g.lock||g.dt>0||g.s.dg<=0||!E.onMap()||P.pickT>0)return;const c=E.cell(P.x,P.y);if(c===2||c===13){E.toast('물속에서는 팔 수 없어요');return}g.s.dg--;save();digBtn();P.path=[];P.sit=null;P.emo=null;P.run=false;g.dt=.9;P.pickT=.9;beep([[150,.09],[120,.09],[150,.09],[110,.12]],'triangle',.16)}
function chestStep(dt){
 if(g.dt>0){g.dt-=dt;if((g.pf=(g.pf||0)-dt)<0){g.pf=.09;for(let i=0;i<3;i++)fx.push({x:P.x-1,y:P.y-1,p:1,vx:rnd(-80,80),vy:rnd(-190,-90),ox:0,oy:0,c:pick(['#B98650','#8F5F33','#D9B27C']),a:.6})}if(g.dt<=0)dug();return}
 /* 가장 가까운 신호(진짜·가짜) 하나에만 반응. 가짜는 깜빡임과 소리가 불규칙함 */
 const V=g.V;if(!left().length)return;if(V.free&&g.s.t>180&&!g.s.got.length&&!g.s.hn){g.s.hn=near().z;save();E.say(`${E.KT(g.s.hn)}에서 뭔가 느껴져요!`,4)}
 let q=near(),d=dist(P,q);for(const f of fakes()){const e=dist(P,f);if(e<d){d=e;q=f}}g.src=q;let iv=0;if(d<60)iv=d>V.n?.6+(d-V.n)/(60-V.n)*1.2:d>V.s?.24+(d-V.s)/(V.n-V.s)*.8:.13;
 if(iv){g.nx-=dt;if(g.nx>iv*2.4)g.nx=iv;if(g.nx<=0){g.nx=q.fake?iv*pick([.35,.5,1.3,2.2]):iv;g.bl=.075;beep([[d>V.n?420:d>V.s?820-d*6:1180,.05]],'square',.045)}}else g.nx=0;g.bl-=dt;
 if(d<=V.s){g.sp+=dt*820;g.an=g.sp%360}else if(d<=V.n){const[a,b]=W2S(P.x,P.y),[u,v]=W2S(q.x,q.y),t=Math.atan2(u-a,-(v-b))*57.3,wb=(V.w[0]+(d-V.s)*V.w[1])*(Math.sin(now*2.3)*.65+Math.sin(now*5.1+1)*.35);g.an+=(((t+wb-g.an)%360+540)%360-180)*Math.min(1,dt*6);g.sp=g.an}else{g.an+=(((-g.an)%360+540)%360-180)*Math.min(1,dt*3)}
 $('.led',dock).setAttribute('fill',g.bl>0?'#FF5A3C':'#5B3A36');const nd=$('.nd',dock);nd.setAttribute('transform',`rotate(${g.an.toFixed(1)} 70 66)`);nd.setAttribute('opacity',d<=V.n?1:.35)}
function dug(){const c=near(),D=dist(P,c),hit=D<=g.V.s+1,jk=hit?null:fakes().find(f=>dist(P,f)<=g.V.s+1),h={x:P.x-1,y:P.y-1},G0=g,s=g.s;g.ho.push(h);
 if(hit){const q=RI[+s.r[s.got.length]];s.got.push(c.i);save();g.lock=1;beep([[523,.12],[659,.12],[784,.12],[1047,.3]]);pop(P.x,P.y,'찾았다!');const last=s.got.length>=3||s.dg<=0;
  setTimeout(()=>{if(g!==G0)return;popup(`<span class="rar r${q[2]}">${q[2]?RN[q[2]]+' · ':''}진주 ${PR[q[2]]}</span><img class="rl" src="special/${q[0]}.svg?v=1" alt=""><h3>${q[1]}</h3><p>${q[3]}</p>`,q[1],last?'결과 보기':'다음 보물 찾기',()=>{if(g!==G0)return;g.lock=0;if(s.got.length>=3)fin();else if(s.dg<=0)reveal();else next()})},700);return}
 beep([[220,.12],[160,.2]]);const m=Math.max(3,Math.round(D/2));if(jk){s.fx.push(jk.i);save();pop(P.x,P.y,'빈 깡통','#C9D6D8')}
 if(s.dg<=0){s.lh=[h.x,h.y,m];save();E.say('더 팔 수 없어요',1.5);g.lock=1;setTimeout(()=>{if(g===G0)reveal(h,m)},1100);return}
 if(jk){const t=E.store('wr_spj');E.store('wr_spj','1');E.say(t?'빈 깡통이었어요! 가짜 신호였어요':'빈 깡통이었어요! 가짜 신호는 깜빡임이 들쭉날쭉해요',t?2.6:5)}else E.say(`여기에는 없어요. ${m}m쯤 떨어져 있어요`,3.2)}
/* 다 팠는데 못 찾은 보물: 화면이 그 자리로 가서 유물·거리·점선 */
function reveal(h,m){const c=near(),q=RI[+g.s.r[g.s.got.length]];g.lock=1;h=h||{x:P.x-1,y:P.y-1};g.rv={t:0,c,h,q,m:m||Math.max(3,Math.round(dist(P,c)/2)),end:5.2}}
/* ---- 고양이 찾기 ---- */
function zone(x,y){if(!zone.z)zone.z=SPOT.dig.map(([n,l])=>[n,l.reduce((a,q)=>a+q[0],0)/l.length,l.reduce((a,q)=>a+q[1],0)/l.length]);return zone.z.reduce((a,b)=>Math.hypot(b[1]-x,b[2]-y)<Math.hypot(a[1]-x,a[2]-y)?b:a)[0]}
const area=y=>y<222?'해변 쪽':y<308?'풀장과 요가장 쪽':'건물이 모인 아래쪽';
function catInit(){const r=rng(g.s.s),L=SPOT.cat[g.b].slice(),s=g.s,A=[];for(let i=L.length;i>1;){const j=r()*i--|0;[L[i],L[j]]=[L[j],L[i]]}for(const m of [50,25,0])for(const[x,y]of L){if(A.length>=3)break;const d=Math.hypot(x-HOME.x,y-HOME.y);if(d>40&&d<190&&A.every(q=>Math.hypot(q.x-x,q.y-y)>m))A.push({x,y})}
 g.d=CAT.map(([sk,n],i)=>({kind:'cat',sk,n,i,...A[i],a:1.57,ph:0,mode:'idle',t:9,st:s.got.includes(i)?'with':'hide',o:s.got.indexOf(i),fl:s.fl[i]??g.V.fl,by:rnd(1,g.V.iv),mvn:1,path:[]}));
 for(const d of g.d){if(d.st==='with'){d.x=P.x;d.y=P.y}else if(s.t&&dist(P,d)<30){/* 이어서 할 때 바로 옆이면 다른 자리로 */const q=pick(SPOT.cat[g.b].filter(h=>Math.hypot(h[0]-P.x,h[1]-P.y)>45&&g.d.every(e=>e===d||Math.hypot(h[0]-e.x,h[1]-e.y)>20)));if(q)[d.x,d.y]=q}}
 E.say('야옹 소리가 들리면 근처에 숨어 있어요. 멈춰서 잘 살펴보세요',4.5)}
function flee(d,sneak){const T=SPOT.cat[g.b],o=T.filter(h=>{const a=Math.hypot(h[0]-d.x,h[1]-d.y);return a>(sneak?14:48)&&a<(sneak?34:105)&&Math.hypot(h[0]-P.x,h[1]-P.y)>a*.8&&g.d.every(q=>q===d||Math.hypot(h[0]-q.x,h[1]-q.y)>20)});let p=null;for(let i=0;i<4&&!(p&&p.length);i++){const t=pick(o.length?o:T);p=E.dwPath(d.x,d.y,t[0],t[1])}
 if(sneak)d.mvn--;if(!p||!p.length)return;d.path=p;d.st='run';d.sn=sneak;if(sneak)return;d.fl--;g.s.fl[d.i]=d.fl;save();E.say(d.n+(d.fl?'가 놀라서 달아났어요!':'가 달아났어요. 이제 지쳤어요'),2.8);meow(1,1)}
function follow(d,v,dt){let m=v*dt,mv=false;while(d.path.length&&m>0){const[a,b]=d.path[0],dx=a-d.x,dy=b-d.y,r=Math.hypot(dx,dy);if(r>.05){d.a=Math.atan2(dy,dx);mv=true}if(r<=m){d.x=a;d.y=b;d.path.shift();m-=r}else{d.x+=dx/r*m;d.y+=dy/r*m;m=0}}return mv}
function catStep(dt,moving){const V=g.V,s=g.s,run=moving&&P.run,H=g.d.filter(d=>d.st!=='with');
 {const l=g.tr[0];if((!l||Math.hypot(l[0]-P.x,l[1]-P.y)>.4)&&E.dwOk(P.x,P.y)){g.tr.unshift([P.x,P.y]);if(g.tr.length>60)g.tr.pop()}}
 if(!s.got.length&&!s.hn&&s.t>120&&H.length){const q=H.reduce((a,b)=>dist(P,b)<dist(P,a)?b:a);s.hn=1;g.hint=[q,g.b===2?area(q.y):zone(q.x,q.y)];save();E.say(`${E.KT(zone(q.x,q.y))}에서 야옹 소리가 났어요!`,4.5)}
 for(const d of g.d){const r=dist(P,d);
  if(d.st==='hide'){d.mode='idle';if((d.by-=dt)<0){d.by=V.iv*rnd(.85,1.2);if(r<V.hr){const v=1-r/V.hr,u=W2S(d.x,d.y)[0]-W2S(P.x,P.y)[0],sd=g.b<2?(Math.abs(u)<45?'':u<0?'왼쪽 ':'오른쪽 '):'';meow(.25+v*.75,0,g.b<2?Math.max(-1,Math.min(1,u/220)):0);E.say(sd?sd+(v>.65?'바로 근처에서 야옹!':v>.3?'가까이에서 야옹':'멀리서 야옹…'):v>.65?'바로 근처에서 야옹!':v>.3?'가까이에서 야옹':'어디선가 야옹…',2.2)}}
   if(d.fl>0&&run&&r<V.sp)flee(d,0);else if(V.mv&&d.mvn>0&&moving&&r>9&&r<20&&Math.random()<dt*.12)flee(d,1);else if(r<3)found(d)}
  else if(d.st==='run'){d.mode='walk';d.ph+=dt*13;if(!follow(d,d.sn?15:31,dt)){d.st='hide';d.mode='idle';d.by=d.sn?2:rnd(6,9)}}
  else{/* 찾은 고양이: 지나온 길을 따라오다 가끔 앉음 */d.rs=(d.rs??rnd(5,9))-dt;if(d.rs<-1.4)d.rs=rnd(5,9);const q=g.tr[Math.min(g.tr.length-1,6+d.o*6)];d.mode='idle';if(q&&d.rs>0){const a=Math.hypot(q[0]-d.x,q[1]-d.y);if(a>.6){d.mode='walk';d.path=[q];follow(d,Math.min(38,a*5),dt);d.ph+=dt*10}}}}
 if(s.t>=LIM||!g.d.some(d=>d.st!=='with')){g.lock=1;const G0=g,ls=g.d.filter(d=>d.st!=='with');ls.forEach(d=>{d.path=[];d.st='hide';d.mode='idle'});if(ls.length)E.say('시간이 다 됐어요',1.5);setTimeout(()=>{if(g!==G0)return;if(ls.length)g.rv={t:0,ls,end:.2+ls.length*2.3};else fin()},1100)}}
function found(d){d.o=g.s.got.length;g.s.got.push(d.i);d.st='with';d.path=[];save();pop(d.x,d.y,d.n+' 찾았다!');beep([[660,.12],[990,.22]])}
/* ---- 끝 ---- */
async function fin(){if(!g)return;g.lock=1;const s=g.s,k=g.k,n=s.got.length,c=k==='chest',V=g.V,rv=g.rv;s.end=n;save();const p=await settle(),two=dup;stop();const v=p==null?pearls(s):p;
 popup(`<div class="pic"${c&&n?' hidden':''}>${c?DET:cats(s.got)}</div><h3>${n===3?'모두 찾았어요!':n?(c?`유물 ${n}개를 찾았어요`:`고양이 ${n}마리를 찾았어요`):'이번에는 못 찾았어요'}</h3>${c&&n?`<div class="got">${[...s.r].slice(0,n).map(i=>`<span>${pic(RI[+i][0])}${RI[+i][1]}</span>`).join('')}</div>`:''}${v?`<div class="gn">${E.gTxt(v,0)}</div>`:''}${two?'<p class="fine">진주는 다른 기기에서 이미 받았어요</p>':n===3?`<p class="fine">모두 찾기 보너스 진주 ${V.b}</p>`:''}${c&&rv?`<p class="fine">놓친 유물: ${rv.q[1]}</p>`:''}${n===3&&s.lv<10&&!two?`<p class="fine">다음에는 ${s.lv+1}단계예요</p>`:''}${p==null?'<p class="fine">인터넷에 연결되면 진주를 받아요</p>':''}`,NM[k],'확인',()=>{})}
/* ---- 매 화면 ---- */
function step(dt,moving){now+=dt;if(!g)return;const show=E.onMap()&&!g.rv;if(bar.hidden===show)bar.hidden=!show;const ds=show&&g.k==='chest';if(dock.hidden===ds)dock.hidden=!ds;
 fx=fx.filter(f=>(f.a-=dt)>0);if(g.rv){const v=g.rv;v.t+=dt;if(v.c&&v.t>1&&!v.b){v.b=1;beep([[392,.14],[330,.14],[262,.3]])}if(v.t>v.end&&!v.x){v.x=1;fin()}return}
 if(g.lock||!E.onMap()||document.querySelector('.hsheet'))return;/* 창을 연 동안은 시간도 멈춤 */g.s.t+=dt;if((g.sv=(g.sv||0)+dt)>5){g.sv=0;save()}
 if(g.k==='chest')chestStep(dt);else catStep(dt,moving);if(g)hud()}
function hud(force){const s=g.s,c=g.k==='chest',H=c?null:g.d.find(d=>d.st!=='with');let h;
 if(c)h=g.V.free?s.hn||'신호를 찾아 돌아다녀요':(aim()[0]||{}).z||'';else if(!H)h='';else if(H.st==='run')h=`${H.n}: 달아나는 중`;else if(g.b<2)h=`${H.n}: ${g.b?area(H.y):zone(H.x,H.y)}`;else h=g.hint&&g.hint[0].st!=='with'?`${g.hint[0].n}: ${g.hint[1]}`:'고양이를 찾아요';
 const t=Math.max(0,Math.ceil(LIM-s.t)),m=`${NM[g.k]} · ${s.got.length}/3`+(c?'':` · ${Math.floor(t/60)}:${String(t%60).padStart(2,'0')}`),k=m+h+document.documentElement.lang+E.KT('파기');
 if(force||g.hk!==k){g.hk=k;bar.innerHTML=`<small>${E.KT(m)}</small><div class="tt">${E.KT(h)}</div><div class="tb"><button type="button">${E.KT('잠깐 멈추기')}</button></div>`;$('button',bar).onclick=pause}
 let y=0;if(!(innerWidth>innerHeight&&innerHeight<=500))for(const id of ['stats','shoutBar']){const e=document.getElementById(id),r=e&&e.getBoundingClientRect();if(r&&r.height)y=Math.max(y,r.bottom)}y=Math.round(y+8)+'px';if(bar.style.top!==y)bar.style.top=y}
/* ---- 그리기 (나에게만) ---- */
const T=(x,y)=>{const m=W2S(x,y);return[(m[0]-cam.x)*cam.s,(m[1]-cam.y)*cam.s]};
function txt(t,x,y,z,c){cx.font=`800 ${z}px 'Noto Sans KR',sans-serif`;cx.textAlign='center';cx.textBaseline='middle';cx.lineJoin='round';cx.lineWidth=z*.28;cx.strokeStyle='#123F50';cx.strokeText(t,x,y);cx.fillStyle=c;cx.fillText(t,x,y)}
function pop(x,y,t,c='#FFD04A'){fx.push({x,y,t,c,a:1.1});for(let i=0;i<9;i++)fx.push({x,y,p:1,vx:rnd(-90,90),vy:rnd(-170,-50),ox:0,oy:-20,c:pick(['#FFD04A','#F2614B','#fff','#5DD6C4']),a:.8})}
function floor(){if(!g||g.k!=='chest')return;const v=g.rv,z=cam.s;cx.save();if(v&&v.t>1){const[a,b]=T(v.h.x,v.h.y),[u,w]=T(v.c.x,v.c.y),q=Math.min(1,(v.t-1)*1.6);cx.lineCap='round';cx.setLineDash([1,15]);for(const[c,l]of[['#123F50',10],['#FFD04A',6]]){cx.strokeStyle=c;cx.lineWidth=l;cx.beginPath();cx.moveTo(u,w);cx.lineTo(u+(a-u)*q,w+(b-w)*q);cx.stroke()}cx.setLineDash([])}
 for(const h of v&&v.t>1?[...g.ho,v.c]:g.ho){const[a,b]=T(h.x,h.y);cx.fillStyle='#5E3D20';cx.strokeStyle='#1D2B33';cx.lineWidth=2;cx.beginPath();cx.ellipse(a,b,15*z,7.5*z,0,0,7);cx.fill();cx.stroke();cx.fillStyle='#B98650';for(const[u,w,q]of[[-17,2,5],[16,4,6],[9,9,4]]){cx.beginPath();cx.ellipse(a+u*z,b+w*z,q*z,q*.7*z,0,0,7);cx.fill();cx.stroke()}}cx.restore()}
function over(dt){if(!g)return;const z=cam.s;cx.save();for(const f of fx){const[a,b]=T(f.x,f.y);cx.globalAlpha=Math.min(1,f.a*2);if(f.p){f.ox+=f.vx*dt;f.oy+=f.vy*dt;f.vy+=380*dt;cx.fillStyle=f.c;cx.strokeStyle='#123F50';cx.lineWidth=1.5;cx.beginPath();cx.arc(a+f.ox*z,b+f.oy*z,4*z,0,7);cx.fill();cx.stroke()}else txt(E.KT(f.t),a,b-(80+(1.1-f.a)*34)*z,22,f.c)}cx.globalAlpha=1;
 const v=g.rv;if(v&&v.c&&v.t>1){const[a,b]=T(v.c.x-.6,v.c.y-.6),q=Math.min(1,(v.t-1)*2.2),w=64*q,i=art(v.q[0]);if(i.complete&&i.naturalWidth)cx.drawImage(i,a-w/2,b-w-14*q-Math.sin(now*3)*3,w,w);if(q>=1){txt(E.KT('여기 있었어요!'),a,b-w-42,22,'#FFD04A');txt(E.KT(v.q[1])+' · '+E.KT(`${v.m}m 떨어진 곳`),a,b+36,15,'#fff')}}
 if(v&&v.ls){const d=v.ls[Math.min(v.ls.length-1,v.t/2.3|0)];if(v.t%2.3>.6){const[a,b]=T(d.x,d.y),r=52+Math.sin(now*5)*4,m=E.PETS.sheets[d.sk],q=m.sc*1.75;cx.lineWidth=9;cx.strokeStyle='#123F50';cx.beginPath();cx.arc(a,b-16*z,r,0,7);cx.stroke();cx.lineWidth=5;cx.strokeStyle='#FFD04A';cx.stroke();const i=catIm(d.sk);if(i.complete&&i.naturalWidth){cx.save();cx.beginPath();cx.arc(a,b-16*z,r-3,0,7);cx.clip();cx.globalAlpha=.85;cx.drawImage(i,0,m.fh*4,m.fw,m.fh,a-m.fw/2*q*z*1.3,b-m.ground_y*q*z*1.3+4,m.fw*q*z*1.3,m.fh*q*z*1.3);cx.restore()}txt(E.KT('여기 있었어요!'),a,b-r-40,22,'#FFD04A');txt(E.KT(d.n),a,b+r+4,16,'#fff')}}
 cx.restore()}
const catIm=k=>im[k]||(im[k]=Object.assign(new Image(),{src:E.PETS.sheets[k].img}));
function at(){const v=g&&g.rv;if(!v)return null;const q=v.ls?v.ls[Math.min(v.ls.length-1,v.t/2.3|0)]:v.c;return W2S(q.x,q.y)}
function init(o){E=o;({P,cx,cam,W2S}=o);bar=document.getElementById('spBar');dock=document.getElementById('spDock');
 setTimeout(flush,5000);setInterval(flush,20000);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)save()});addEventListener('keydown',e=>{if(e.key===' '&&g&&g.k==='chest'&&!e.repeat&&E.onMap()&&!/^(INPUT|TEXTAREA|BUTTON)$/.test(e.target.tagName)){e.preventDefault();digGo()}})}
return{init,card,start,step,floor,over,at,cats:()=>g&&g.k==='cat'?g.d:[],kind:()=>g?g.k:'',lock:()=>!!g&&!!(g.lock||g.rv||g.dt>0),tw:null,get g(){return g},relics,rng,MD,CM,RI}})();
