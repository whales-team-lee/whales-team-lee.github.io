/* 장비 그리기 (2026-12-21, 카본핀·아이스핀 추가; 확정 아이템 5종: 마스크 V03·다이브컴퓨터 V05·웨이트벨트 V05·모노핀/바이핀·신발 V06)
   index.html의 hkBuild(불러오기)·hkCell(그리기)·hkKey(캐시 키)·hkFix(값 고치기)에서 부른다. belt.js(beltSVG)를 먼저 불러야 한다.
   착용 값 w.gear = {mask:'black'|'white', dc:'black'|'white', fin:'mono1'|'bi2'|'carbon'|'ice_white'|'ice_black'|'aurora_cool'|'aurora_warm'|'night_carbon'|'mermaid'|'basic' (머메이드핀 2026-12-21, 레일 색은 핀마다 railOf; 모노핀 V01은 2026-12-21 위아래를 뒤집어 발 넣는 곳이 위; 모노핀 V02는 2026-12-21 뺌, 엑스윙은 이름·X 무늬를 바꿔 나이트 카본), rail:레일 색, pk:풋포켓 색, bl:블레이드 색 (핀마다 고를 수 있는 색은 FINC), shoe:'flipflop_pink' 등,
                     belt:{band:'#262632', buckle:'#9daab8', ws:['#f4f6f8',…]}}  — 없는 칸은 안 입은 것
   그리는 순서: 핀 뒤 → 헤어 뒤 → 몸 → 신발 → 웨이트벨트 → 다이브컴퓨터 → 핀 위(끈) → 두상·귀 → 헤어 앞 → 마스크
   운영전고칠것: 보유 확인(G.own) 없이 값만 맞으면 그림 — 스토어·꾸미기를 넣을 때 canWear로 거를 것 */
const GEAR=(()=>{
  const P='char2/gear/',V='?v=1230';
  const NCLIP=['black','clear','ruby','azure','orange','lime','navy','aqua'],NMODE=['worn','neck'];/* 노즈클립 V03: 코 + 목끈 worn(기본) · 목에만 neck. 코에만 clip은 2026-12-23 없앰(줄 항상) */
  const MASK2=['haenyeo_black','haenyeo_white','jjapollo_black','jjapollo_black_blue','jjapollo_black_pink','jjapollo_black_purple','jjapollo_white','jjapollo_white_gold','jjapollo_white_pink','jjapollo_white_purple','mirror_black','mirror_white'];/* 2026-12-23 해녀·트윈(파일 이름 jjapollo)·미러 마스크: mask/<이름>/{worn,raised}/방향.png, 값 mup:'up'이면 머리에 올림 (기본 쓰기). 베이직 black·white는 올린 모습 하나 */
  const MASK=['black','white',...MASK2],DC=['black','white'],FIN=['mono1','bi2','carbon','ice_white','ice_black','aurora_cool','aurora_warm','night_carbon','mermaid','basic'];
  const RAIL={white:'#ffffff',pink:'#ed5099',blue:'#179dda',red:'#f14c51',black:'#232330'},RAILFIN=['ice_white','ice_black','aurora_cool','aurora_warm','night_carbon','mermaid'];const RAILDEF={night_carbon:'black',mermaid:'orange'};
  /* 핀 색 고르기 (2026-12-29 대표): 핀마다 고를 수 있는 풋포켓(pk)·레일(rail)·블레이드(bl). 각 줄의 첫째 = 처음 색(지금까지의 모습). 값이 처음 색이면 차림에 적지 않아 예전 차림과 같음(레일 5색 핀의 rail만 늘 적음).
     그림은 처음 색 그대로 두고 layers.json tint가 정한 색 글자를 고른 색으로 바꿔 끼움(새로고침하지 않은 옛 화면에는 처음 색으로 보임).
     아이스핀은 상품 하나: 풋포켓 블랙 = 값 ice_black(그림도 그 폴더), 나머지 = ice_white + pk. 기본핀 블레이드는 fin/basic/ 아래 폴더 이름 */
  const RAIL8={mint:'#40d6c6',white:'#f4f6f8',black:'#1c1e28',gold:'#f0b93a',blue:'#179dda',pink:'#ed5099',red:'#e0423f',orange:'#f58a3c'},RAIL7=(({black,...o})=>o)(RAIL8),R5=Object.keys(RAIL),
    PKC={white:'#f1f2f1',black:'#1a1d26',blue:'#2b78dc',red:'#be2f2d',purple:'#8e5ccd'},
    BLC={black:'#262935',gray:'#8f97a3',blue:'#2b78dc',gold:'#eab22f',white:'#ecece8',pink:'#ef84ad',purple:'#8e5ccd',mint:'#54bea8',orange:'#e87a27',ink:'linear-gradient(#fff3f9,#ee5fa8 45%,#a955d8 70%,#2b46b8) border-box',mermaid:'linear-gradient(#2a4fc4,#2f7fdc 40%,#35bfd0 70%,#6fe6c4) border-box',drop:'radial-gradient(circle at 35% 38%,#eafcff 0 14%,transparent 15%),radial-gradient(circle at 66% 64%,#bff3ff 0 18%,transparent 19%),linear-gradient(#8be6ea,#3fb4e4 50%,#1c4fb0) border-box',galaxy:'radial-gradient(circle at 34% 34%,#fff 0 7%,transparent 8%),radial-gradient(circle at 68% 58%,#ffe9a8 0 6%,transparent 7%),linear-gradient(#28307c,#a05bdb 45%,#f791cf 60%,#5b45bd) border-box'},
    FINC={basic:{bl:['ink','mermaid','drop','galaxy'],pk:['white','black']},bi2:{bl:['black','gray','blue','gold','white','pink','purple','mint','orange'],rail:Object.keys(RAIL8),pk:['black','white','blue','red','purple']},ice_white:{rail:R5,pk:['white','black','blue','red']},ice_black:{rail:R5,pk:['white','black','blue','red'],d:'black'},
      aurora_cool:{rail:R5,pk:['white','black','purple']},aurora_warm:{rail:R5,pk:['white','black','purple']},night_carbon:{rail:['black','white'],pk:['black','white']},mono1:{rail:Object.keys(RAIL7),pk:['black','white']}},
    /* 지금 보이는 색 {bl,rail,pk}. 고를 수 없는 옛 색(나이트 카본 레일 핑크·블루·레드 등)은 처음 색으로 */
    finSt=g=>{const C=FINC[g&&g.fin],o={};if(!C)return o;for(const k of ['bl','rail','pk'])if(C[k])o[k]=C[k].includes(g[k])?g[k]:k==='pk'&&C.d||C[k][0];return o},
    finHex=(f,k,c)=>k==='rail'?railOf(f)[c]:k==='pk'?PKC[c]:BLC[c];
  /* 핀마다 다른 레일 색 (2026-12-21 머메이드핀: 사용자 사진의 5색) */const RAILX={mermaid:{orange:'#fa865c',mint:'#3fcdb9',blue:'#68b6ef',purple:'#a98ae8',pink:'#f48aaa'},bi2:RAIL8,mono1:RAIL7},railOf=f=>RAILX[f]||RAIL;/* 기본 레일 색이 흰색이 아닌 핀 *//* 레일 색 바꾸는 핀: 아이스핀·오로라(기본 흰색), 나이트 카본(기본 검정, layers.json rail.default) */
  const SHOE={flipflop:['black','lavender','lemon','mint','pink','sky'],clog:['black','lavender','lemon','mint','pink','sky']};
  /* 체인지로브·하드케이스 (2026-12-22 사용자): 받은 SVG를 빈 가장자리만 잘라 webp로. 값 = 몸 그림 왼쪽 위에서 뺀 자리 [x,y,(1이면 몸 뒤)]. 원본 원본보관/장비_5종/아이템_1222/
     로브는 슈트 위에 덧입음(gear.robe:'a') — 벨트·시계·앞쪽 핀 끈은 가려짐. 케이스(gear.hcase:색)는 오른손에 들고, 앉으면 몸 옆 바닥에 측면으로, 인사·OK·브이·하트와 보트(window.hkNoCase)에서는 안 보임 */
  const HCASE=['black','silver','blue','desert_tan','yellow','orange'],ROBE=['a','rd','nv','ol','bb','tl','sk','pl','or']/* 2026-12-23 체인지로브 9색 (a = 차콜) */,RP={heart:[-2,-13],ok:[-5,-6],sitB_cross:[-5,-10],sitB_squat:[-3,-13],sitF_cross:[-2,-10],sitF_squat:[-7,-13],standB:[-6,-13],standF:[-6,-13],standS:[51,-17],vee:[-6,-6],walkB_0:[-7,-13],walkB_1:[-6,-13],walkB_2:[-1,-13],walkB_3:[0,-13],walkF_0:[-2,-13],walkF_1:[-2,-13],walkF_2:[-2,-13],walkF_3:[-2,-13],walkS_0:[-20,-14],walkS_1:[15,-14],walkS_2:[-20,-14],walkS_3:[15,-14],wave_0:[-5,-6],wave_1:[-5,-6]},
    CP={standB:[-260,-271],standF:[1,-271],standS:[12,-282],walkB_0:[-249,-125,1],walkB_1:[-265,-264],walkB_2:[-235,-244],walkB_3:[-263,-237],walkF_0:[1,-238],walkF_1:[1,-253],walkF_2:[-22,-70],walkF_3:[-19,-119],walkS_0:[63,-196],walkS_1:[-80,-283],walkS_2:[68,-195],walkS_3:[-80,-283]},nk=k=>k.replace('_suit','');
  /* 메쉬백팩 V03 (2026-12-23 사용자): 등에 메는 가방 6색 gear.bag, 로브 위에도 보임. 그림 bag/<색>/<동작>.webp(+옆모습 몸 뒤 _b), 자리 BP = 로브와 같은 512×600 판에서 잰 값 */
  /* 메쉬 슬링백 V03 (2026-12-25 사용자): 가슴에 메는 가방 5색 gear.bag = 's_색' (백팩과 둘 중 하나). 그림 bag/s_<색>/<동작>.webp, 왼쪽 보기는 뒤집지 않고 따로 그린 _b. SP = 목 자리에서 잰 그림 왼쪽 위 */
  const SLING=['s_lm','s_mt','s_sk','s_lv','s_pk'],SP={standF:[-81,31],standB:[-71,23],standS:[-32,28],standS_b:[-125,68],heart:[-81,31],vee:[-81,31],ok:[-81,31],wave_0:[-81,31],wave_1:[-81,31],walkF_0:[-80,32],walkF_1:[-81,31],walkF_2:[-82,30],walkF_3:[-81,31],walkB_0:[-69,23],walkB_1:[-71,23],walkB_2:[-73,24],walkB_3:[-71,23],walkS_0:[-29,28],walkS_1:[-32,28],walkS_2:[-27,28],walkS_3:[-32,28],walkS_0_b:[-127,70],walkS_1_b:[-125,68],walkS_2_b:[-131,67],walkS_3_b:[-125,68],sitF_squat:[-81,31],sitB_squat:[-71,23],sitF_cross:[-81,31],sitB_cross:[-71,23]};
  const BAG=['bk','lv','sk','lm','mt','pk',...SLING],BP={standF:[-69,-22],standS:[63,-23],standB:[-52,12],walkF_0:[-83,-25],walkF_1:[-74,-24],walkF_2:[-55,-24],walkF_3:[-57,-24],walkS_0:[-73,-24],walkS_1:[-21,-24],walkS_2:[-74,-22],walkS_3:[-21,-23],walkB_0:[-66,11],walkB_1:[-56,11],walkB_2:[-21,12],walkB_3:[-54,12],sitF_squat:[-73,-24],sitF_cross:[-80,-21],sitB_squat:[-56,12],sitB_cross:[-73,13],heart:[-43,-24],vee:[-83,-48],ok:[-82,-34],wave_0:[-121,-54],wave_1:[-80,-49]};
  const HEX=/^#[0-9a-f]{6}$/i,FINJ={};
  const FLIPFIN=['mono1','mermaid'];/* 2026-12-21 사용자: 위아래 방향을 바꿀 수 있는 핀. 기본 = 발 넣는 곳이 위, fdir:'up' = 블레이드가 위 (layers.json up: 그림 이름) */
  const side=k=>/^(standS|walkS)_/.test(k);
  // 다이브컴퓨터 파일: 옆 왼쪽 보기 = standL·walkL_i (뒤집은 몸 좌표), 옆 오른쪽 보기 = walkR_0·walkR_2만, 나머지는 프레임 이름 그대로
  const dcName=(k,face)=>{if(!side(k))return k;const i=k.match(/_(\d)$/);if(face==='L')return i?'walkL_suit_'+i[1]:'standL_suit';return i&&(i[1]==='0'||i[1]==='2')?'walkR_suit_'+i[1]:null};
  function fix(w){const g=w.gear&&typeof w.gear==='object'?w.gear:{},o={};
    if(MASK.includes(g.mask)){o.mask=g.mask;if(MASK2.includes(g.mask)&&g.mup==='up')o.mup='up'}if(DC.includes(g.dc))o.dc=g.dc;if(FIN.includes(g.fin)){o.fin=g.fin;if(FLIPFIN.includes(g.fin)&&g.fdir==='up')o.fdir='up';if(RAILFIN.includes(g.fin))o.rail=Object.prototype.hasOwnProperty.call(railOf(g.fin),g.rail)?g.rail:(RAILDEF[g.fin]||'white');/* 나이트 카본의 옛 레일 색은 예전 사진에 남아 있어 그대로 그림. 내 차림은 gearMine이 블랙으로 */
      const C=FINC[g.fin];if(C){const s=finSt(g);if(/^ice_/.test(g.fin)){o.fin=s.pk==='black'?'ice_black':'ice_white';if(s.pk==='blue'||s.pk==='red')o.pk=s.pk}else for(const k of ['pk','bl','rail'])if(s[k]&&s[k]!==C[k][0]&&!(k==='rail'&&o.rail))o[k]=s[k]}}
    if(NCLIP.includes(g.nclip)){o.nclip=g.nclip;if(g.nmode==='neck')o.nmode=g.nmode}/* 2026-12-23 '코에만'(clip) 없앰 → 예전 값은 코 + 목끈 */
    if(o.mask&&o.nclip&&o.nmode!=='neck')delete o.mask;/* 코에 건 노즈클립과 마스크는 함께 못 씀 (목에만 걸면 괜찮음) */
    if(ROBE.includes(g.robe))o.robe=g.robe;if(BAG.includes(g.bag))o.bag=g.bag;if(HCASE.includes(g.hcase))o.hcase=g.hcase;
    if(typeof g.shoe==='string'){const [k,c]=g.shoe.split('_');if(SHOE[k]&&SHOE[k].includes(c))o.shoe=g.shoe}
    if(g.belt&&typeof g.belt==='object'){const b=g.belt;o.belt={band:HEX.test(b.band)?b.band:BELT_DEF.band,buckle:HEX.test(b.buckle)?b.buckle:BELT_DEF.buckle,ws:(Array.isArray(b.ws)?b.ws:[]).filter(c=>HEX.test(c)).slice(0,5)}}
    w.gear=o;return w}
  const key=w=>{const g=w.gear||{},b=g.belt;return[g.robe,g.bag,g.hcase,g.nclip,g.nmode,g.mask,g.mup,g.dc,g.fin,g.rail,g.pk,g.bl,g.fdir,g.shoe,b&&[b.band,b.buckle,b.ws.join(',')].join(';')].map(v=>v||'').join('/')};
  const svgImg=t=>IMG(URL.createObjectURL(new Blob([t],{type:'image/svg+xml'})));
  const opt=p=>p.catch(()=>null);/* 장비 그림 하나가 안 와도 캐릭터는 그림 */
  const FTXT={};/* 레일 색 바꾸는 핀: svg 글자를 받아 표시색(layers.json rail.token)을 고른 색으로 바꿔 그림 */
  const finMap=(lj,g)=>{const m={},T=lj.tint||{},s=finSt(g);if(lj.rail){const P2=railOf(g.fin);m[lj.rail.token]=P2[g.rail]||P2[RAILDEF[g.fin]]||RAIL.white}for(const k in T)if(s[k])Object.assign(m,T[k].colors[s[k]]);return m};
  const finImg=(url,lj,g)=>{const m=finMap(lj,g),K=Object.keys(m);if(!K.length)return hkLoad(url);const rx=new RegExp(K.join('|'),'g');return(FTXT[url]||(FTXT[url]=AGAIN(()=>fetch(url).then(r=>{if(!r.ok)throw r.status;return r.text()})))).then(t=>svgImg(t.replace(rx,h=>m[h]))).catch(e=>{delete FTXT[url];throw e})};/* 한 번에 바꿔 끼움: 바꾼 색이 다시 바뀌지 않게 */
  const finDir=g=>`${P}fin/${g.fin}/`+(g.fin==='basic'?finSt(g).bl+'/':''),finLay=g=>{const u=`${P}fin/${g.fin}/layers.json${V}`;return FINJ[u]||(FINJ[u]=AGAIN(()=>fetch(u).then(r=>{if(!r.ok)throw r.status;return r.json()})).catch(e=>{delete FINJ[u];throw e}))};
  /* 스토어·꾸미기 칸 그림: 뒤에 멘 모습 하나 */
  const finPic=g=>finLay(g).then(lj=>finImg(finDir(g)+'back_over.svg'+V,lj,g));
  // 불러오기: 그 차림에 필요한 그림을 모두 받아 둠 (hkCell은 바로 그려야 해서)
  function load(w,KEYS){const g=w.gear||{},o={},jobs=[];
    if(g.mask){o.mask={};for(const d of ['front','back','left','right'])jobs.push(opt(hkLoad(`${P}mask/${g.mask}/${MASK2.includes(g.mask)?(g.mup==='up'?'raised/':'worn/'):''}${d}.png${V}`)).then(im=>o.mask[d]=im))}
    if(g.nclip){const md=g.nmode||'worn',b=`${P}nclip/${g.nclip}/${md}/`;o.nclip={};for(const d of ['front','back','left','right']){if(md!=='clip')jobs.push(opt(hkLoad(`${b}${d}-under.png${V}`)).then(im=>o.nclip[d+'U']=im));if(md!=='neck'&&d!=='back')jobs.push(opt(hkLoad(`${b}${d}.png${V}`)).then(im=>o.nclip[d]=im))}}
    if(g.dc){o.dc={};for(const k of KEYS)for(const f of side(k)?['L','R']:['']){const n=dcName(k,f);if(n)jobs.push(opt(hkLoad(`${P}dc/${g.dc}/${n}.svg${V}`)).then(im=>o.dc[k+f]=im))}}
    if(g.robe){o.robe={};o.sk=w.sk;for(const k of KEYS)jobs.push(opt(hkLoad(`${P}robe/${g.robe}/${nk(k)}.webp${V}`)).then(im=>o.robe[k]=im))}
    if(g.bag){o.bag={sl:SLING.includes(g.bag)};for(const k of KEYS){const n=nk(k);if(!BP[n])continue;jobs.push(opt(hkLoad(`${P}bag/${g.bag}/${n}.webp${V}`)).then(im=>o.bag[k]=im));if(side(k))jobs.push(opt(hkLoad(`${P}bag/${g.bag}/${n}_b.webp${V}`)).then(im=>o.bag[k+'_b']=im))}}
    if(g.hcase){o.hcase={};for(const k of KEYS)if(CP[nk(k)])jobs.push(opt(hkLoad(`${P}hcase/${g.hcase}/${nk(k)}.webp${V}`)).then(im=>o.hcase[k]=im))}
    if(g.shoe){const [s,c]=g.shoe.split('_');o.shoe={};for(const k of KEYS)jobs.push(opt(hkLoad(`${P}shoe/${s}/${c}/${k}.png${V}`)).then(im=>o.shoe[k]=im))}
    if(g.belt){const b=g.belt;o.belt={};for(const k of KEYS)for(const f of side(k)?['L','R']:['']){const t=beltSVG(k,b.ws,{band:b.band,buckle:b.buckle},f||'R');if(t)jobs.push(opt(svgImg(t)).then(im=>o.belt[k+f]=im))}}
    if(g.fin){const base=finDir(g);jobs.push(finLay(g).then(lj=>{
      o.fin={lj,im:{}};const names=[...new Set(Object.values(lj.directions).flat())],sub=[];
      for(const n of names){const fn=(g.fdir==='up'&&lj.up&&lj.up[n])||n;sub.push(opt(finImg(base+fn+'.svg'+V,lj,g)).then(im=>o.fin.im[n]=im));
        const fr=lj.frames?lj.frames[n]||[]:/^(left|right)_over$/.test(n)?KEYS.filter(k=>/^walkS_/.test(k)):[];/* 프레임별 끈 파일 (layers.json frames: 정면 팔 가림·옆 걷기) */
        for(const k of fr)if(KEYS.includes(k))sub.push(opt(finImg(`${base}${n}__${k}.svg${V}`,lj,g)).then(im=>{if(im)o.fin.im[n+'__'+k]=im}))}
      return Promise.all(sub)}).catch(()=>{o.fin=null}))}
    return Promise.all(jobs).then(()=>o)}
  // 몸과 같은 자리·같은 뒤집기로 그림 (몸 그림 크기의 장비)
  const asBody=(x,im,m,flip)=>{if(!im)return;if(flip){x.save();x.scale(-1,1);x.drawImage(im,-m.neck[0],-m.neck[1]);x.restore()}else x.drawImage(im,-m.neck[0],-m.neck[1])};
  // 핀: 512×960 판, 서기 그림을 목 자리에 맞춰 모든 동작에 그림 (등에 메는 장비). 왼쪽 보기 판은 뒤집은 몸 기준
  function fin(x,o,F,stage){const f=o.gear&&o.gear.fin;if(!f)return;const d=F.view==='side'?(F.face==='L'?'left':'right'):F.view,sk={front:'standF_suit',back:'standB_suit'}[F.view]||'standS_suit',ms=HKMETA[sk],[ox,oy]=f.lj.body_origin[d];
    for(const n of f.lj.directions[d]||[]){if(!n.endsWith(stage))continue;const im=f.im[n+'__'+F.k]||f.im[n];if(!im)continue;
      x.drawImage(im,F.face==='L'?-(ox+ms.w-ms.neck[0]):-ms.neck[0]-ox,-ms.neck[1]-oy)}}
  const put=(x,im,m,q,flip)=>{if(!im)return;x.save();if(flip)x.scale(-1,1);x.drawImage(im,-m.neck[0]-q[0],-m.neck[1]-q[1]);x.restore()};
  // 앉았을 때 케이스: 오른손 쪽 바닥에 좁은 옆면이 보이게 (서기 그림을 그대로 세움)
  const caseSit=(x,g,F,m)=>{const bk=F.view==='back',im=g.hcase[bk?'standB_suit':'standF_suit'],X=F.k.includes('cross')?218:204;if(im)x.drawImage(im,(bk?X:-X)-32,m.foot-m.neck[1]-151)};
  // stage: 'behind' = 헤어 뒤보다 먼저, 'over' = 몸 바로 위, 'top' = 헤어 앞 다음 (hd = 헤어와 같은 자리에 그리는 함수)
  function draw(x,o,F,m,stage,hd){const g=o.gear;if(!g)return;const L=F.face==='L',s=F.view==='side'?F.face||'R':'',c=!window.hkNoCase&&g.hcase,q=CP[nk(F.k)];
    if(stage==='behind'){fin(x,o,F,'behind');if(c&&q&&q[2])put(x,c[F.k],m,q,L);if(g.bag&&!g.bag.sl&&g.bag[F.k+'_b'])put(x,g.bag[F.k+'_b'],m,BP[nk(F.k)],L)}
    else if(stage==='over'){if(g.shoe)asBody(x,g.shoe[F.k],m,L);if(g.nclip&&hd&&!g.robe){const im=g.nclip[(F.view==='side'?(F.face==='R'?'right':'left'):F.view)+'U'];if(im)hd(im)}/* 노즈클립 목끈: 머리와 같은 자리 (몸 위, 머리 아래) */if(g.belt&&!g.robe){asBody(x,g.belt[F.k+s],m,L);if(g.onBelt)g.onBelt(x,F.k,m,L)/* 한복 노리개 (index.html jsBuild) */}
      if(g.dc&&!g.robe){const im=g.dc[F.k+s];if(im){if(L)x.drawImage(im,-(m.w-m.neck[0]),-m.neck[1]);else x.drawImage(im,-m.neck[0],-m.neck[1])}}/* 왼쪽 보기 시계는 뒤집은 몸 좌표로 그려 둔 그림 */
      if(g.robe&&g.robe[F.k]){const r=g.rc=g.rc||{};put(x,r[F.k]=r[F.k]||window.hkSkin(g.robe[F.k],g.sk),m,RP[nk(F.k)],L)}/* 로브 그림의 손은 내 피부색으로 */
      const sl=()=>{const b=L&&side(F.k)?'_b':'',im=g.bag[F.k+b],p=SP[nk(F.k)+b];if(im&&p)x.drawImage(im,p[0],p[1])};if(g.bag&&g.bag.sl){if(F.view==='back')sl()}else if(g.bag&&g.bag[F.k])put(x,g.bag[F.k],m,BP[nk(F.k)],L);/* 가방은 로브 위 */
      if(c){if(q&&!q[2])put(x,c[F.k],m,q,L);else if(/^sit/.test(F.k))caseSit(x,g,F,m)}
      if(!g.robe||F.view!=='front')fin(x,o,F,'over');if(g.bag&&g.bag.sl&&F.view!=='back')sl()/* 2026-12-25 사용자: 슬링백은 핀 끈·케이스보다 맨 위 (뒷모습은 끈뿐이라 등에 멘 핀 아래) */}/* 2026-12-23 사용자: 핀이 케이스(가방)보다 바깥 — 케이스 다음에 핀 */
    else if(stage==='top'&&hd){const d=F.view==='side'?(F.face==='R'?'right':'left'):F.view;if(g.mask&&g.mask[d])hd(g.mask[d]);if(g.nclip&&g.nclip[d])hd(g.nclip[d])}}
  return{fix,key,load,draw,BAG,SLING,NCLIP,NMODE,HCASE,MASK,MASK2,DC,FIN,SHOE,RAIL,RAILFIN,RAILDEF,railOf,V,FLIPFIN,FINC,finSt,finHex,finPic}})();
