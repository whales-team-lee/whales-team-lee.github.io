/* 장비 그리기 (2026-12-21, 카본핀·아이스핀 추가; 확정 아이템 5종: 마스크 V03·다이브컴퓨터 V05·웨이트벨트 V05·모노핀/바이핀·신발 V06)
   index.html의 hkBuild(불러오기)·hkCell(그리기)·hkKey(캐시 키)·hkFix(값 고치기)에서 부른다. belt.js(beltSVG)를 먼저 불러야 한다.
   착용 값 w.gear = {mask:'black'|'white', dc:'black'|'white', fin:'mono1'|'bi2'|'carbon'|'ice_white'|'ice_black'|'aurora_cool'|'aurora_warm'|'night_carbon'|'mermaid' (머메이드핀 2026-12-21, 레일 색은 핀마다 railOf; 모노핀 V01은 2026-12-21 위아래를 뒤집어 발 넣는 곳이 위; 모노핀 V02는 2026-12-21 뺌, 엑스윙은 이름·X 무늬를 바꿔 나이트 카본), rail:'white'|'pink'|'blue'|'red'|'black'(RAILFIN만), shoe:'flipflop_pink' 등,
                     belt:{band:'#262632', buckle:'#9daab8', ws:['#f4f6f8',…]}}  — 없는 칸은 안 입은 것
   그리는 순서: 핀 뒤 → 헤어 뒤 → 몸 → 신발 → 웨이트벨트 → 다이브컴퓨터 → 핀 위(끈) → 두상·귀 → 헤어 앞 → 마스크
   운영전고칠것: 보유 확인(G.own) 없이 값만 맞으면 그림 — 스토어·꾸미기를 넣을 때 canWear로 거를 것 */
const GEAR=(()=>{
  const P='char2/gear/',V='?v=1221g';
  const MASK=['black','white'],DC=['black','white'],FIN=['mono1','bi2','carbon','ice_white','ice_black','aurora_cool','aurora_warm','night_carbon','mermaid'];
  const RAIL={white:'#ffffff',pink:'#ed5099',blue:'#179dda',red:'#f14c51',black:'#232330'},RAILFIN=['ice_white','ice_black','aurora_cool','aurora_warm','night_carbon','mermaid'];const RAILDEF={night_carbon:'black',mermaid:'orange'};
  /* 핀마다 다른 레일 색 (2026-12-21 머메이드핀: 사용자 사진의 5색) */const RAILX={mermaid:{orange:'#fa865c',mint:'#3fcdb9',blue:'#68b6ef',purple:'#a98ae8',pink:'#f48aaa'}},railOf=f=>RAILX[f]||RAIL;/* 기본 레일 색이 흰색이 아닌 핀 *//* 레일 색 바꾸는 핀: 아이스핀·오로라(기본 흰색), 나이트 카본(기본 검정, layers.json rail.default) */
  const SHOE={flipflop:['black','lavender','lemon','mint','pink','sky'],clog:['black','lavender','lemon','mint','pink','sky']};
  const HEX=/^#[0-9a-f]{6}$/i,FINJ={};
  const FLIPFIN=['mono1','mermaid'];/* 2026-12-21 사용자: 위아래 방향을 바꿀 수 있는 핀. 기본 = 발 넣는 곳이 위, fdir:'up' = 날이 위 (layers.json up: 그림 이름) */
  const side=k=>/^(standS|walkS)_/.test(k);
  // 다이브컴퓨터 파일: 옆 왼쪽 보기 = standL·walkL_i (뒤집은 몸 좌표), 옆 오른쪽 보기 = walkR_0·walkR_2만, 나머지는 프레임 이름 그대로
  const dcName=(k,face)=>{if(!side(k))return k;const i=k.match(/_(\d)$/);if(face==='L')return i?'walkL_suit_'+i[1]:'standL_suit';return i&&(i[1]==='0'||i[1]==='2')?'walkR_suit_'+i[1]:null};
  function fix(w){const g=w.gear&&typeof w.gear==='object'?w.gear:{},o={};
    if(MASK.includes(g.mask))o.mask=g.mask;if(DC.includes(g.dc))o.dc=g.dc;if(FIN.includes(g.fin)){o.fin=g.fin;if(FLIPFIN.includes(g.fin)&&g.fdir==='up')o.fdir='up';if(RAILFIN.includes(g.fin))o.rail=railOf(g.fin)[g.rail]?g.rail:(RAILDEF[g.fin]||'white')}
    if(typeof g.shoe==='string'){const [k,c]=g.shoe.split('_');if(SHOE[k]&&SHOE[k].includes(c))o.shoe=g.shoe}
    if(g.belt&&typeof g.belt==='object'){const b=g.belt;o.belt={band:HEX.test(b.band)?b.band:BELT_DEF.band,buckle:HEX.test(b.buckle)?b.buckle:BELT_DEF.buckle,ws:(Array.isArray(b.ws)?b.ws:[]).filter(c=>HEX.test(c)).slice(0,5)}}
    w.gear=o;return w}
  const key=w=>{const g=w.gear||{},b=g.belt;return[g.mask,g.dc,g.fin,g.rail,g.fdir,g.shoe,b&&[b.band,b.buckle,b.ws.join(',')].join(';')].map(v=>v||'').join('/')};
  const svgImg=t=>IMG(URL.createObjectURL(new Blob([t],{type:'image/svg+xml'})));
  const opt=p=>p.catch(()=>null);/* 장비 그림 하나가 안 와도 캐릭터는 그림 */
  const FTXT={};/* 레일 색 바꾸는 핀: svg 글자를 받아 표시색(layers.json rail.token)을 고른 색으로 바꿔 그림 */
  const finImg=(url,lj,rail,fin)=>{if(!lj.rail)return hkLoad(url);const P2=railOf(fin),c=P2[rail]||P2[RAILDEF[fin]]||RAIL.white;return(FTXT[url]||(FTXT[url]=AGAIN(()=>fetch(url).then(r=>{if(!r.ok)throw r.status;return r.text()})))).then(t=>svgImg(t.split(lj.rail.token).join(c))).catch(e=>{delete FTXT[url];throw e})};
  // 불러오기: 그 차림에 필요한 그림을 모두 받아 둠 (hkCell은 바로 그려야 해서)
  function load(w,KEYS){const g=w.gear||{},o={},jobs=[];
    if(g.mask){o.mask={};for(const d of ['front','back','left','right'])jobs.push(opt(hkLoad(`${P}mask/${g.mask}/${d}.png${V}`)).then(im=>o.mask[d]=im))}
    if(g.dc){o.dc={};for(const k of KEYS)for(const f of side(k)?['L','R']:['']){const n=dcName(k,f);if(n)jobs.push(opt(hkLoad(`${P}dc/${g.dc}/${n}.svg${V}`)).then(im=>o.dc[k+f]=im))}}
    if(g.shoe){const [s,c]=g.shoe.split('_');o.shoe={};for(const k of KEYS)jobs.push(opt(hkLoad(`${P}shoe/${s}/${c}/${k}.png${V}`)).then(im=>o.shoe[k]=im))}
    if(g.belt){const b=g.belt;o.belt={};for(const k of KEYS)for(const f of side(k)?['L','R']:['']){const t=beltSVG(k,b.ws,{band:b.band,buckle:b.buckle},f||'R');if(t)jobs.push(opt(svgImg(t)).then(im=>o.belt[k+f]=im))}}
    if(g.fin){const base=`${P}fin/${g.fin}/`;jobs.push((FINJ[g.fin]||(FINJ[g.fin]=AGAIN(()=>fetch(base+'layers.json'+V).then(r=>{if(!r.ok)throw r.status;return r.json()})))).then(lj=>{
      o.fin={lj,im:{}};const names=[...new Set(Object.values(lj.directions).flat())],sub=[];
      for(const n of names){const fn=(g.fdir==='up'&&lj.up&&lj.up[n])||n;sub.push(opt(finImg(base+fn+'.svg'+V,lj,g.rail,g.fin)).then(im=>o.fin.im[n]=im));
        const fr=lj.frames?lj.frames[n]||[]:/^(left|right)_over$/.test(n)?KEYS.filter(k=>/^walkS_/.test(k)):[];/* 프레임별 끈 파일 (layers.json frames: 정면 팔 가림·옆 걷기) */
        for(const k of fr)if(KEYS.includes(k))sub.push(opt(finImg(`${base}${n}__${k}.svg${V}`,lj,g.rail,g.fin)).then(im=>{if(im)o.fin.im[n+'__'+k]=im}))}
      return Promise.all(sub)}).catch(()=>{delete FINJ[g.fin];o.fin=null}))}
    return Promise.all(jobs).then(()=>o)}
  // 몸과 같은 자리·같은 뒤집기로 그림 (몸 그림 크기의 장비)
  const asBody=(x,im,m,flip)=>{if(!im)return;if(flip){x.save();x.scale(-1,1);x.drawImage(im,-m.neck[0],-m.neck[1]);x.restore()}else x.drawImage(im,-m.neck[0],-m.neck[1])};
  // 핀: 512×960 판, 서기 그림을 목 자리에 맞춰 모든 동작에 그림 (등에 메는 장비). 왼쪽 보기 판은 뒤집은 몸 기준
  function fin(x,o,F,stage){const f=o.gear&&o.gear.fin;if(!f)return;const d=F.view==='side'?(F.face==='L'?'left':'right'):F.view,sk={front:'standF_suit',back:'standB_suit'}[F.view]||'standS_suit',ms=HKMETA[sk],[ox,oy]=f.lj.body_origin[d];
    for(const n of f.lj.directions[d]||[]){if(!n.endsWith(stage))continue;const im=f.im[n+'__'+F.k]||f.im[n];if(!im)continue;
      x.drawImage(im,F.face==='L'?-(ox+ms.w-ms.neck[0]):-ms.neck[0]-ox,-ms.neck[1]-oy)}}
  // stage: 'behind' = 헤어 뒤보다 먼저, 'over' = 몸 바로 위, 'top' = 헤어 앞 다음 (hd = 헤어와 같은 자리에 그리는 함수)
  function draw(x,o,F,m,stage,hd){const g=o.gear;if(!g)return;const L=F.face==='L',s=F.view==='side'?F.face||'R':'';
    if(stage==='behind')fin(x,o,F,'behind');
    else if(stage==='over'){if(g.shoe)asBody(x,g.shoe[F.k],m,L);if(g.belt)asBody(x,g.belt[F.k+s],m,L);
      if(g.dc){const im=g.dc[F.k+s];if(im){if(L)x.drawImage(im,-(m.w-m.neck[0]),-m.neck[1]);else x.drawImage(im,-m.neck[0],-m.neck[1])}}/* 왼쪽 보기 시계는 뒤집은 몸 좌표로 그려 둔 그림 */
      fin(x,o,F,'over')}
    else if(stage==='top'&&g.mask&&hd){const im=g.mask[F.view==='side'?(F.face==='R'?'right':'left'):F.view];if(im)hd(im)}}
  return{fix,key,load,draw,MASK,DC,FIN,SHOE,RAIL,RAILFIN,RAILDEF,railOf,V,FLIPFIN}})();
