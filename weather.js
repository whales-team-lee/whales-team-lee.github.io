/* 시간·날씨 (2026-12-27 대표 결정): 맵 그림은 그대로 두고 위에 빛·비·눈을 얹음. 시간은 실제 한국 시간(서울 해 높이), 날씨는 서울 실제 날씨.
   index.html이 부르는 곳: ground(바닥 그린 뒤) · obj(건물·나무 하나 그린 뒤) · post(다 그린 뒤, 이름표·말풍선 앞) · init(맵 준비 끝)
   날씨 자료: tools/sea/fetch.py → data 브랜치 sea/seoul.json {t:'2026-12-27 22:17', wx:'sun|cloud|rain|snow'}. 못 받거나 3시간 넘게 지나면 맑음
   건물·맵을 바꾸면 자리 표(LIT 창은 tools/build_lit.py · G 빛 · ROOF 지붕 · BB 전광판 · POOL · SH 물가 선)도 고칠 것. 클럽스트리트 건물은 club_NN 이름이면 저절로 켜짐
   고르는 창에서 '낮'을 누르면 늘 낮·맑음(wr_wx=0), '지금'을 누르면 다시 켜짐 */
window.WX=(()=>{
let E,cx,cam,P,W2S,CLUB,vw=0,vh=0,dpr=1,last=0,D=1;
const S={h:45,rise:false,wx:'sun',R:0,N:0,C:0,W:0,on:true};   /* R 비 · N 눈 · C 흐림 · W 쌓인 눈 (0~1). 시험: S.test=[해 높이, 오전인지], S.wt='rain' */
const cl=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)),mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t),rgb=(c,a=1)=>`rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a})`;
/* ---- 서울 해 높이(도). ms → [높이, 오전인지] ---- */
function sun(ms){const r=Math.PI/180,d=ms/864e5-10957.5,g=(357.529+.98560028*d)*r,L=(280.459+.98564736*d+1.915*Math.sin(g)+.02*Math.sin(2*g))*r,e=23.439*r,ra=Math.atan2(Math.cos(e)*Math.sin(L),Math.cos(L)),de=Math.asin(Math.sin(e)*Math.sin(L)),H=((280.46061837+360.98564737*d+126.978)*r-ra),la=37.5665*r;return[Math.asin(Math.sin(la)*Math.sin(de)+Math.cos(la)*Math.cos(de)*Math.cos(H))/r,Math.sin(H)<0]}
const now=()=>Date.now()+(E&&E.off?E.off():0),nowMin=()=>((now()+324e5)%864e5)/6e4;
/* ---- 해 높이마다 화면에 곱하는 색 ---- */
const KEY=[[-12,[96,112,178],[96,112,178]],[-6,[142,146,196],[150,152,200]],[-1.5,[224,212,216],[228,220,230]],[3,[255,243,230],[255,248,244]],[9,[255,251,245],[255,253,250]],[16,[255,255,255],[255,255,255]]];
function amb(h,am){const k=am?2:1;if(h<=KEY[0][0])return KEY[0][k];for(let i=1;i<KEY.length;i++)if(h<KEY[i][0])return mix(KEY[i-1][k],KEY[i][k],(h-KEY[i-1][0])/(KEY[i][0]-KEY[i-1][0]));return[255,255,255]}
/* ---- 밤에 켜지는 창 그림: 유리와 열린 문 안쪽만 있어 앞의 화분·문짝·난간을 덮지 않음. tools/build_lit.py가 만들고 아래 자리[x,y,너비,높이](건물 왼쪽 위에서 잰 것)도 찍어 줌 ---- */
const WARM=[255,206,128],COOL=[120,214,255],WHITE=[255,244,220];
const LIT={'placed-classroom':[121,170,470,237],'placed-shop_gear':[34,146,550,394],'placed-arcade':[104,207,454,312],'placed-groupbuy':[91,37,512,393],'placed-aquavilla':[41,181,685,397],'placed-information_kiosk':[41,113,221,96],'burger-container':[181,166,24,45],'coffee-container':[179,166,26,45]},LP={};
/* 밤에 그 건물이 처음 보일 때 한 번만 받음. 못 받으면 1분 뒤 다시 */
function pane(k){const v=LP[k];if(v===undefined||v<0&&T>-v){LP[k]=null;IMG('m13/lit/'+k+'.webp?v=1').then(i=>LP[k]=i).catch(()=>LP[k]=-T-6e4)}return v&&v.width?v:null}
/* 둘레로 번지는 빛 [x,y,반지름,색,세기] */
const G={
'placed-classroom':[[455,330,250,WARM,.85],[156,370,150,WARM,.8],[155,262,80,WHITE,.7]],
'placed-shop_gear':[[280,270,210,WARM,.7],[150,470,190,WARM,.95],[144,381,90,WHITE,.8],[430,470,150,WHITE,.6]],
'placed-arcade':[[222,265,230,COOL,.95],[281,114,150,[255,170,210],.85],[235,500,210,WARM,.9],[470,390,190,WARM,.7]],
'placed-groupbuy':[[199,267,150,WHITE,.8],[205,420,210,WARM,.95],[440,420,200,WARM,.7]],
'placed-aquavilla':[[525,270,190,WARM,.8],[230,500,230,WARM,.9],[593,490,220,COOL,.75],[278,257,90,COOL,.7]],
'placed-information_kiosk':[[210,170,150,WARM,.95],[75,170,90,WARM,.7]],
'burger-container':[[110,190,170,WARM,1],[156,69,80,WHITE,.8]],'coffee-container':[[110,190,170,WARM,1],[156,69,80,WHITE,.8]],
'restaurant-roof':[[215,240,170,WARM,.9],[420,250,170,WARM,.9],[360,160,200,WARM,.8],[330,340,190,WARM,.9]],
'yoga-roof':[[200,230,200,WARM,.8],[370,280,220,WARM,.85],[540,230,200,WARM,.8]],
'buddy-roof':[[140,190,150,WARM,.85],[310,130,150,WARM,.85],[250,220,160,WARM,.8]]};
const BB={billboard_01:[4,7,271,139,267,324,4,193],billboard_02:[4,7,271,139,267,285,4,155],billboard_08:[4,7,271,139,267,285,4,155],billboard_09:[4,139,271,7,271,193,4,324]};
const ROOF={'burger-container':[[17,57,117,1,316,101,216,153],[95,16,221,76,220,111,95,49]],'coffee-container':[[17,57,117,1,316,101,216,153],[95,16,221,76,220,111,95,49]],'placed-classroom':[[8,180,352,8,490,14,628,150,287,320,150,190]],'placed-shop_gear':[[140,110,343,8,606,138,404,243]],'placed-groupbuy':[[60,171,396,7,524,7,656,140,321,306,189,174],[304,186,349,157,389,199,344,221],[461,106,504,80,543,123,500,144]],'placed-aquavilla':[[140,134,399,4,657,134,399,260]],'placed-information_kiosk':[[4,79,150,10,293,81,151,153]]};
const POOL=[[1180,3952,1388,3840,1648,3968,1432,4084],[1692,4108,1980,3952,2848,4348,2528,4528]];
const SH=[[0,1160],[680,1540],[1320,1760],[1920,2080],[2400,2360],[2800,2560],[3400,2860],[4104,3240]],shore=x=>{for(let i=1;i<SH.length;i++)if(x<=SH[i][0]){const a=SH[i-1],b=SH[i];return a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0])}return 3240};
const X=x=>(x-cam.x)*cam.s,Y=y=>(y-cam.y)*cam.s;
const poly=(g,q,ox,oy,k,fx,fy)=>{g.moveTo(fx(q[0]+ox)*k,fy(q[1]+oy)*k);for(let i=2;i<q.length;i+=2)g.lineTo(fx(q[i]+ox)*k,fy(q[i+1]+oy)*k);g.closePath()};
/* 번지는 빛 그림은 색마다 한 번만 만듦 */
const GL={};function glow(c){const k=c.join();if(GL[k])return GL[k];const v=document.createElement('canvas');v.width=v.height=128;const g=v.getContext('2d'),r=g.createRadialGradient(64,64,0,64,64,64);r.addColorStop(0,rgb(c));r.addColorStop(.3,rgb(c,.62));r.addColorStop(.65,rgb(c,.2));r.addColorStop(1,rgb(c,0));g.fillStyle=r;g.fillRect(0,0,128,128);return GL[k]=v}
const night=()=>cl((3-S.h)/9),lit=()=>Math.max(night(),S.R*.42,S.N*.3);
/* ---- 쌓인 눈: 맵 축소 그림에서 물을 뺀 곳 ---- */
let mask=null;function snowMask(){if(mask)return mask;const o=E.ground().ov,w=o.naturalWidth||o.width,h=o.naturalHeight||o.height;if(!w)return null;const v=document.createElement('canvas');v.width=w;v.height=h;const g=v.getContext('2d',{willReadFrequently:true});g.drawImage(o,0,0);const d=g.getImageData(0,0,w,h),a=d.data,f=E.ground().width/w;
 for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i+=4){const r=a[i],gg=a[i+1],b=a[i+2],sea=!CLUB&&y*f<shore(x*f)+26,water=b>r+38&&b>gg-6,l=(r+gg+b)/3;a[i]=246;a[i+1]=250;a[i+2]=255;a[i+3]=sea||water||a[i+3]<9?0:36+cl((l-78)/76)*(114+cl(l/255)*72)}   /* 어두운 나뭇잎·테두리는 덜 덮어 뿌옇게 보이지 않게 */
 g.putImageData(d,0,0);const q=document.createElement('canvas');q.width=w;q.height=h;q.getContext('2d').drawImage(v,0,0);v.width=v.height=0;return mask=q}
/* 물건마다 쌓인 눈을 한 번만 만듦: 잎 뭉치·잎 줄기·화분 꽃마다 윗면에만 얹고 검은 테두리는 남김.
   leaf 잎을 볼지 · flower 꽃도 볼지 · cap 하늘에 닿은 윗면 두께 */
function* snowCap(im,w,h,{leaf,flower,cap}){
 const K=1,W=Math.ceil(w*K),H=Math.ceil(h*K),v=document.createElement('canvas');v.width=W;v.height=H;const g=v.getContext('2d',{willReadFrequently:true});g.imageSmoothingQuality='high';g.drawImage(im,0,0,W,H);
 const I=g.getImageData(0,0,W,H),a=I.data,O=g.createImageData(W,H),o=O.data,N=W*H,c=new Uint8Array(N),L=new Uint8Array(N);/* 0 빈 곳 · 1 테두리 · 2 잎·꽃 · 3 그 밖 */
 for(let i=0,p=0;i<N;i++,p+=4){if(!(i&32767))yield;const r=a[p],G=a[p+1],b=a[p+2];if(a[p+3]<110)continue;const l=L[i]=r*.3+G*.59+b*.11;c[i]=l<44?1:(leaf&&G>r+6&&G>b+22)||(flower&&r>150&&r>G+60)?2:3}
 const nz=(x,s)=>.5+.27*Math.sin(x*.21+s)+.23*Math.sin(x*.093+s*2.3),big=w>250,LM=Math.max(4,Math.min(big?7:15,h*.07))*K,TM=cap*K;
 const put=(x,y,d)=>{for(let j=0;j<d;j++){const p=((y+j)*W+x)*4,sh=j/d>.72;o[p]=sh?212:250;o[p+1]=sh?228:253;o[p+2]=sh?245:255;o[p+3]=j===d-1?150:255}};
 for(let x=0;x<W;x++){if(!(x&31))yield;let y=0,air=true,edge=0;
  while(y<H){const k=c[y*W+x];if(k===0){air=true;edge=0;y++;continue}if(k===1){edge++;y++;continue}
   let e=y,n=0;while(e<H&&c[e*W+x]>1){if(c[e*W+x]===2)n++;e++}
   const run=e-y,isL=n>run*.55;let d=0;
   if(isL&&run>2)d=Math.min(LM*(.55+.75*nz(x,y*.02)),run*(air?.62:.5));else if(air&&run>2)d=Math.min(TM*(.6+.6*nz(x,1)),run*.45);
   d=Math.round(d);put(x,y,d);
   /* 큰 잎 뭉치 안: 어두운 곳에서 밝은 곳으로 바뀌는 자리가 아래 뭉치의 윗면 */
   if(isL&&!big&&run>26*K)for(let q=y+d+Math.round(7*K);q<e-6*K;q++){const u=L[q*W+x]-L[(q-3)*W+x];if(u>20&&c[(q-3)*W+x]===2){const m=Math.round(Math.min(LM*.72*(.45+.8*nz(x,q*.03)),(e-q)*.4));put(x,q-1,m);q+=m+Math.round(9*K)}}
   if(air&&d>1&&edge)for(let j=1;j<=Math.min(edge,2);j++){const p=((y-j)*W+x)*4;o[p]=236;o[p+1]=243;o[p+2]=252;o[p+3]=j===1?230:120}
   air=false;edge=0;y=e}}
 /* 옆으로 이어지지 않은 가는 줄은 지움 */
 for(let y=0;y<H;y++){if(!(y&63))yield;for(let x=0;x<W;){if(!o[(y*W+x)*4+3]){x++;continue}let e=x;while(e<W&&o[(y*W+e)*4+3])e++;if(e-x<6)for(let i=x;i<e;i++)o[(y*W+i)*4+3]=0;x=e}}
 g.putImageData(O,0,0);const q=document.createElement('canvas');q.width=W;q.height=H;q.getContext('2d').drawImage(v,0,0);v.width=v.height=0;return q}   /* 읽기용 그림은 버리고 그리기용으로 옮겨 둠 */
const capOpt=e=>({leaf:!/^club_\d\d(-roof)?$|container|billboard|banner|parasol/.test(e),flower:/^(placed-(aquavilla|shop_gear|classroom)|nature|landscape|add-)|pot|flower/.test(e),cap:/^club_\d\d(-roof)?$/.test(e)?14:/^(nature|landscape)/.test(e)?12:/^placed|roof|container|billboard/.test(e)?9:6});
/* 큰 건물 하나를 다 만들면 느린 휴대폰이 멈칫하므로, 화면마다 0.004초어치씩 나눠 만듦(capRun). 안 보이는 것은 오래된 순서로 비움 */
const CAP=new Map(),JOB=[];let capMax=0;
function cap(o,im){const v=CAP.get(o.src);if(!v){CAP.set(o.src,{at:T});JOB.push([o.src,snowCap(im,o.w,o.h,capOpt(o.el))]);return null}v.at=T;return v.width?v:null}
function capRun(){const t0=performance.now();while(JOB.length&&performance.now()-t0<4){const t1=performance.now(),[k,g]=JOB[0],r=CAP.has(k)?g.next():{done:true};if(r.done){JOB.shift();if(r.value){r.value.at=T;CAP.set(k,r.value)}}capMax=Math.max(capMax,performance.now()-t1)}}
function capFree(all){for(const[k,v]of CAP)if(all||T-v.at>4000){if(v.width)v.width=v.height=0;CAP.delete(k)}if(all){JOB.length=0;if(mask)mask.width=mask.height=0;mask=null}}
/* 화면 전체에 얹는 흐린 그림은 가벼운 방법으로 늘림(느린 휴대폰에서 가장 무거운 두 곳) */
const soft=()=>{cx.imageSmoothingQuality='low'},sharp=()=>{cx.imageSmoothingQuality='high'};
/* ---- 땅 바로 위: 눈, 파도 ---- */
function ground(){if(!E||!S.on)return;step();const s=cam.s;
 if(S.W>.01){const m=snowMask();if(m){const gw=E.ground().width,k=m.width/gw;cx.globalAlpha=S.W*.9;soft();cx.drawImage(m,cam.x*k,cam.y*k,vw/s*k,vh/s*k,0,0,vw,vh);sharp();cx.globalAlpha=1}}
 if(!CLUB){const pw=.35+S.C*.25+S.R*.65+S.N*.2,t=T/1000;cx.lineCap='round';for(let n=0;n<4;n++){const ph=(t*.11+n/4)%1,off=-150*(1-ph)*pw*1.6+14,al=Math.sin(ph*Math.PI)*(.25+pw*.4);cx.strokeStyle=`rgba(255,255,255,${al})`;cx.lineWidth=(3+pw*5)*s*(1-ph*.4);cx.beginPath();let on=false;for(let x=Math.floor(cam.x/40)*40;x<cam.x+vw/s+60;x+=40){const y=shore(x)+off+(Math.sin(x/90+t*.7+n*2)*13+Math.sin(x/37-t*.5+n)*5)*(.6+pw*.5);const a=X(x),b=Y(y);if(b<-60||b>vh+60){on=false;continue}on?cx.lineTo(a,b):cx.moveTo(a,b);on=true}cx.stroke()}}
 if(!CLUB)sea(night());
}
/* ---- 물건 하나를 그린 바로 뒤: 지붕 눈, 켜진 창 ---- */
function obj(o,a,b,im){if(!E||!S.on)return;const s=cam.s;
 if(S.W>.01&&im&&im.naturalWidth&&!/glass|stool|boat|restaurant-roof|yoga-roof/.test(o.el)){cx.globalAlpha=S.W*.95;const R=ROOF[o.el];if(R){cx.globalAlpha=S.W*.86;cx.fillStyle='#F4F8FE';cx.beginPath();for(const q of R)poly(cx,q,o.x,o.y,1,X,Y);cx.fill('evenodd')}const c=cap(o,im);if(c)cx.drawImage(c,a,b,o.w*s,o.h*s);cx.globalAlpha=1}
 const n=lit();const L=n>.02&&LIT[o.el],m=L&&pane(o.el);if(m){cx.globalAlpha=.78*n;cx.drawImage(m,a+L[0]*s,b+L[1]*s,L[2]*s,L[3]*s);cx.globalAlpha=1}
}
/* ---- 다 그린 뒤, 이름표 전 ---- */
let lb,lg,fla=0,T=0,ms=0,fps=.016,few=1,sunAt=-1e9,sunV=[45,false],freeAt=0,LT=null,LN=-1;const drops=[],flakes=[],spl=[];
const TG={sun:[0,0,0],cloud:[0,0,1],rain:[1,0,.8],snow:[0,1,.8]};
function step(){[vw,vh,dpr]=E.vs();T=performance.now();const raw=(T-last)/1000||0,dt=Math.min(.1,raw);last=T;D=dt;if(JOB.length)capRun();
 if(raw<.5)fps+=(raw-fps)*.03;                                        /* 느린 휴대폰(초당 35장 아래)에서는 비·눈을 줄임 */
 few=cl(few+(fps>.0286?-dt*.15:fps<.02?dt*.05:0),.35,1);
 if(T-sunAt>1000||S.test||S.play){sunAt=T;sunV=S.play?DAY:S.test||sun(now())}const[h,am]=sunV;S.rise=am;S.h+=(h-S.h)*Math.min(1,dt*2.4);if(Math.abs(h-S.h)<.02)S.h=h;
 const w=S.play?'sun':S.wt||(fresh()?S.wx:'sun'),q=TG[w]||TG.sun,go=(k,v)=>{S[k]+=(v-S[k])*Math.min(1,dt*1.2);if(Math.abs(v-S[k])<.004)S[k]=v};S.cur=w;go('R',q[0]);go('N',q[1]);go('C',q[2]);
 const W0=S.W;S.W=cl(S.W+(q[1]?dt/90:S.play?-dt/1.5:-dt/600));                        /* 눈은 1분 반에 걸쳐 쌓이고, 그치면 10분에 걸쳐 녹음 */
 if(W0>0&&!S.W)capFree(true);else if(CAP.size>70&&T-freeAt>1000){freeAt=T;capFree(false)}}
/* 빛이 나는 물건만 한 번 추려 둠(물건 수가 바뀌면 다시) */
const lights=objs=>LN===objs.length?LT:(LN=objs.length,LT=objs.filter(o=>/^(streetlamp|statue)|campfire|_lamp$|_light\d$/.test(o.el)||G[o.el]||BB[o.el]||CLUB&&/^club_\d\d$/.test(o.el)));
function post(objs){if(!E||!S.on)return;const t0=performance.now(),s=cam.s,n=lit(),nt=night();
 let a=amb(S.h,S.rise);const dy=1-nt*.75;a=mix(a,[a[0]*.80,a[1]*.84,a[2]*.89],S.C*dy);a=mix(a,[a[0]*.78,a[1]*.83,a[2]*.92],S.R*dy);if(S.W)a=mix(a,[a[0]*1.06,a[1]*1.07,a[2]*1.09].map(v=>Math.min(255,v)),S.W*nt);
 if(a[0]<253||a[1]<253||a[2]<253){const k=.25,w=Math.ceil(vw*k),h=Math.ceil(vh*k);if(!lb){lb=document.createElement('canvas');lg=lb.getContext('2d')}if(lb.width!==w||lb.height!==h){lb.width=w;lb.height=h}
  lg.globalCompositeOperation='source-over';lg.globalAlpha=1;lg.fillStyle=rgb(a);lg.fillRect(0,0,w,h);
  const du=cl(1-Math.abs(S.h-1)/9)*(1-S.C*.8);if(!CLUB&&du>.02&&cam.y<3300){lg.globalCompositeOperation='multiply';const c=S.rise?[255,246,247]:[255,238,240];lg.fillStyle=rgb(mix([255,255,255],c,du));for(let e=0;e<4;e++){lg.beginPath();lg.moveTo(0,0);for(let x=0;x<=vw;x+=24)lg.lineTo(x*k,Y(shore(cam.x+x/s)-e*70)*k);lg.lineTo(w,0);lg.fill()}}
  if(n>.02){lg.globalCompositeOperation='lighter';const L=(x,y,r,c,p)=>{const sx=X(x)*k,sy=Y(y)*k,q=r*s*k;if(sx<-q||sy<-q||sx>w+q||sy>h+q)return;lg.globalAlpha=cl(p*n);lg.drawImage(glow(c===WARM?[186,126,34]:c),sx-q,sy-q*.72,q*2,q*1.44)};
   for(const o of lights(objs)){if(o.x>cam.x+vw/s+260||o.x+o.w<cam.x-260||o.y>cam.y+vh/s+260||o.y+o.h<cam.y-260)continue;
    if(/^streetlamp/.test(o.el)){L(o.x+17,o.y+118,210,WARM,.95);L(o.x+17,o.y+16,85,WHITE,.8);continue}
    if(G[o.el])for(const q of G[o.el])L(o.x+q[0],o.y+q[1],q[2],q[3],q[4]);
    if(BB[o.el])L(o.x+138,o.y+165,250,WHITE,.8);
    if(CLUB&&/^club_\d\d$/.test(o.el)){L(o.x+o.w*.3,o.y+o.h*.72,o.w*.5,WARM,.95);L(o.x+o.w*.72,o.y+o.h*.72,o.w*.5,WARM,.9);L(o.x+o.w*.5,o.y+o.h*.98,o.w*.62,WARM,.7);if(o.el==='club_04')L(o.x+o.w*.7,o.y+o.h*.4,o.w*.34,WARM,.9)}   /* club_04 = 2층 창까지 켜진 검은 건물 */
    if(/_lamp$/.test(o.el)){L(o.x+o.w/2,o.y+o.h-10,170,WARM,.9);L(o.x+o.w/2,o.y+18,75,WHITE,.8)}if(/_light\d$/.test(o.el))L(o.x+o.w/2,o.y+o.h-12,75,WARM,.9);if(/campfire/.test(o.el))L(o.x+45,o.y+40,240,[255,150,70],1);if(/^statue/.test(o.el))L(o.x+o.w/2,o.y+o.h*.6,170,WHITE,.8)}
   if(!CLUB)for(const q of POOL){L((q[0]+q[4])/2,(q[1]+q[5])/2,(q[4]-q[0])*.62,[90,190,235],.8)}
   const[px,py]=E.me();if(T<fla)L(px,py-30,300,[255,250,238],.85*nt);else L(px,py-20,105,[150,160,190],.55*nt);
   for(const[x,y]of E.tri())L(x,y-26,62,[190,190,190],.8*nt);lg.globalAlpha=1}
  soft();cx.globalCompositeOperation='multiply';cx.drawImage(lb,0,0,vw,vh);sharp();cx.globalCompositeOperation='source-over'}
 /* 전구와 창의 번짐 */
 if(n>.02){cx.globalCompositeOperation='lighter';const g=(x,y,r,c,p)=>{const sx=X(x),sy=Y(y),q=r*s;if(sx<-q||sy<-q||sx>vw+q||sy>vh+q)return;cx.globalAlpha=cl(p*n);cx.drawImage(glow(c),sx-q,sy-q,q*2,q*2)};
  for(const o of lights(objs)){if(/^streetlamp/.test(o.el)){g(o.x+17,o.y+14,30,WARM,.95);g(o.x+17,o.y+120,130,[255,170,80],.2)}else if(G[o.el]&&o.x<cam.x+vw/s+200&&o.x+o.w>cam.x-200)for(const q of G[o.el])g(o.x+q[0],o.y+q[1],q[2]*.75,q[3],.13);if(CLUB&&/_lamp$/.test(o.el))g(o.x+o.w/2,o.y+18,28,WARM,.9);if(CLUB&&/_light\d$/.test(o.el))g(o.x+o.w/2,o.y+12,16,WARM,.9);if(CLUB&&/campfire/.test(o.el))g(o.x+45,o.y+30,70,[255,140,60],.5+.12*Math.sin(T/90))}
  cx.globalAlpha=1;cx.globalCompositeOperation='source-over'}
 if(SL){cx.globalCompositeOperation='lighter';cx.drawImage(sv,0,0,vw*SL.k,SL.h*SL.k,0,0,vw,SL.h);cx.globalCompositeOperation='source-over';SL=null}
 /* 구름 그림자 */
 if(S.C>.02&&nt<.9){for(let i=0;i<5;i++){const w=E.ground().width,x=((i*977+T*.022)%(w+1600))-800,y=i*1310%E.ground().height;for(const[u,v,r]of[[0,0,520],[330,90,420],[-300,120,380]]){const q=r*s,sx=X(x+u),sy=Y(y+v);if(sx<-q||sy<-q||sx>vw+q||sy>vh+q)continue;cx.globalAlpha=.20*S.C*(1-nt);cx.drawImage(glow([30,46,70]),sx-q,sy-q*.6,q*2,q*1.2)}}cx.globalAlpha=1}
 rain();snow();
 ms+=(performance.now()-t0-ms)*.05}
/* 밤바다: 달빛과 야광 플랑크톤. 해질녘: 물에 번지는 해.
   빛은 땅을 그릴 때 따로 둔 그림(sv)에 먼저 그리고, 그 위로 배·사람·부이·거북을 그리는 동안 같은 모양을 sv에서 지운 뒤(cut), 마지막에 얹음 → 배 위에는 비치지 않음 (2027-01-02 대표) */
let sv,sg,SL=null;
function cutDraw(...a){CanvasRenderingContext2D.prototype.drawImage.apply(cx,a);if(cut.no||cx.globalCompositeOperation!=='source-over')return;const m=cx.getTransform(),k=SL.k/dpr;sg.setTransform(m.a*k,m.b*k,m.c*k,m.d*k,m.e*k,m.f*k);sg.globalAlpha=Math.min(1,cx.globalAlpha/.3);sg.drawImage(...a)}
/* cut(맵x,맵y): 그 자리가 빛에 닿으면 지우기 시작, cutEnd에서 끝. cut(0,0,그리기)는 그 그리기 동안만 */
function cut(x,y,f){const on=SL&&!cx.hasOwnProperty('drawImage')&&(f||Y(y)-90*cam.s<SL.h&&y-90<shore(x));if(on)cx.drawImage=cutDraw;if(f)try{f()}finally{if(on)cutEnd()}}
const cutEnd=()=>{if(SL)delete cx.drawImage;cut.no=false};
const PL=[];for(let i=0;i<620;i++)PL.push([i*4104/620+(i*37%29),-Math.pow((i*61%100)/100,2)*330-4,i*2.4%6.28,.6+(i*17%10)/9]);
function sea(nt){const s=cam.s,t=T/1000,dusk=cl(1-Math.abs(S.h-1)/8)*(1-S.C*.75);SL=null;const pk=cl((nt-.45)*2);if(cam.y>3200||nt<=.05&&dusk<=.03)return;
 const H=Math.min(vh,Math.ceil(Math.max(Y(shore(cam.x)),Y(shore(cam.x+vw/s)))+30*s));if(H<=0)return;const k=Math.min(1,Math.sqrt(6e5/(vw*vh))),w0=Math.ceil(vw*k),h0=Math.ceil(vh*k);if(!sv){sv=document.createElement('canvas');sg=sv.getContext('2d')}if(sv.width!==w0||sv.height!==h0){sv.width=w0;sv.height=h0}
 sg.setTransform(k,0,0,k,0,0);sg.globalAlpha=1;sg.globalCompositeOperation='source-over';sg.clearRect(0,0,vw,H+2);sg.globalCompositeOperation='lighter';let any=0;
 const col=(x,c,p)=>{for(let i=0;i<46;i++){const y=60+i*52,w=(46+Math.sin(i*2.1+t*1.3)*30+i*3.4),yy=y+Math.sin(t+i)*5,xx=x+Math.sin(i*1.7+t*.8)*26;if(yy>shore(xx)-40)break;const sx=X(xx),sy=Y(yy);if(sy<-20||sy>vh+20)continue;if(sx<-w*s||sx>vw+w*s)continue;any=1;sg.globalAlpha=p*(.55+.45*Math.sin(t*1.9+i*2.7));sg.drawImage(glow(c),sx-w*s,sy-15*s,w*2*s,30*s)}};
 if(nt>.05)col(2650,[205,222,255],.38*nt*(1-S.C*.7));if(dusk>.03)col(2350,[255,205,140],.42*dusk);
 if(pk>0)for(const p of PL){const y=shore(p[0])+p[1]+Math.sin(t*.8+p[2])*7,sx=X(p[0]),sy=Y(y);if(sx<-20||sy<-20||sx>vw+20||sy>vh+20)continue;const q=(4+p[3]*5)*s,b=Math.max(0,Math.sin(t*(.7+p[3]*.7)+p[2]*3));if(b<.05)continue;any=1;sg.globalAlpha=pk*b*b*.95;sg.drawImage(glow([70,205,255]),sx-q*2,sy-q,q*4,q*2)}
 sg.globalCompositeOperation='destination-out';if(any)SL={k,h:H}}
const area=()=>cl(vw*vh/330000,.6,2.2);
function rain(){if(S.R<.02){drops.length=spl.length=0;return}const n=150*area()*few|0;while(drops.length<n)drops.push([Math.random()*(vw+120)-20,Math.random()*vh,.6+Math.random()*.7]);drops.length=n;
 cx.strokeStyle=`rgba(222,236,250,${.42*S.R})`;cx.lineWidth=1.15;cx.beginPath();for(const d of drops){d[1]+=d[2]*980*D;d[0]-=d[2]*170*D;if(d[1]>vh+20){d[1]=-20-Math.random()*60;d[0]=Math.random()*(vw+160)}cx.moveTo(d[0],d[1]);cx.lineTo(d[0]+3.4*d[2],d[1]-20*d[2])}cx.stroke();
 for(let i=0;i<(D*170*area()*few*S.R);i++)if(spl.length<140)spl.push([cam.x+Math.random()*vw/cam.s,cam.y+Math.random()*vh/cam.s,0]);
 for(let i=spl.length-1;i>=0;i--){const q=spl[i];q[2]+=D*2.6;if(q[2]>1){spl.splice(i,1);continue}const r=(2+q[2]*8)*cam.s;cx.strokeStyle=`rgba(232,243,255,${(1-q[2])*.5*S.R})`;cx.beginPath();cx.ellipse(X(q[0]),Y(q[1]),r,r*.5,0,0,6.3);cx.stroke()}}
let fl=null;function snow(){if(S.N<.02){flakes.length=0;fl=null;return}const n=130*area()*few|0;while(flakes.length<n)flakes.push([Math.random()*vw,Math.random()*vh,.5+Math.random()*1.1,Math.random()*6.3]);flakes.length=n;const dx=fl?(cam.x-fl[0])*cam.s:0,dy=fl?(cam.y-fl[1])*cam.s:0;fl=[cam.x,cam.y];cx.fillStyle='#fff';
 for(const f of flakes){f[3]+=D;f[1]+=(34+f[2]*46)*D-dy*.8;f[0]+=(Math.sin(f[3]*1.2)*16-9)*D-dx*.8;f[0]=((f[0]%(vw+20))+vw+20)%(vw+20);f[1]=((f[1]%(vh+20))+vh+20)%(vh+20);cx.globalAlpha=(.55+f[2]*.28)*S.N;cx.beginPath();cx.arc(f[0]-10,f[1]-10,1+f[2]*1.5,0,6.3);cx.fill()}cx.globalAlpha=1}
/* ---- 소리: 파일 없이 만듦. 리조트의 소리 단추를 따르고(E.snd), 필요할 때만 소리 장치를 켰다가 조용해지면 끔 ---- */
let A=null,off=0;
function audio(c){const b=c.createBuffer(1,c.sampleRate*4,c.sampleRate),d=b.getChannelData(0),src=[],gain=v=>{const g=c.createGain();g.gain.value=v;return g},osc=(f,ty)=>{const o=c.createOscillator();o.frequency.value=f;if(ty)o.type=ty;src.push(o);return o};for(let i=0;i<d.length;i++)d[i]=Math.random()*2-1;
 const noise=(ty,f,q)=>{const s=c.createBufferSource(),k=c.createBiquadFilter(),g=gain(0);s.buffer=b;s.loop=true;k.type=ty;k.frequency.value=f;k.Q.value=q;s.connect(k);k.connect(g);g.connect(c.destination);src.push(s);return g};
 const rain=noise('highpass',1500,.3),wind=noise('lowpass',420,.5),bug=gain(0),m=gain(.5),m2=gain(.5),a=gain(.5),a2=gain(.5);   /* 풀벌레: 4300Hz를 떨리게, 끊어 울게 */
 osc(17).connect(a);a.connect(m.gain);osc(.8,'square').connect(a2);a2.connect(m2.gain);osc(4300).connect(m);m.connect(m2);m2.connect(bug);bug.connect(c.destination);src.forEach(s=>s.start());
 return{c,g:[rain,wind,bug],stop(){src.forEach(s=>{try{s.stop()}catch(e){}});this.g.forEach(g=>g.disconnect())}}}
setInterval(()=>{if(!E)return;const on=S.on&&!document.hidden&&E.snd(),v=on?[.075*S.R,.05*S.R+.06*S.N+.03*S.C,S.R<.05&&S.N<.05&&S.W<.05&&bugs()?.012*night():0]:[0,0,0],any=v.some(x=>x>.0005),c=E.ac();
 if(!any){if(A){A.g.forEach(g=>g.gain.setTargetAtTime(0,A.c.currentTime,.3));if(++off>8){A.stop();A=null}}return}off=0;if(!c||c.state!=='running')return;if(!A)A=audio(c);v.forEach((x,i)=>A.g[i].gain.setTargetAtTime(x,c.currentTime,.5))},400);
/* 풀벌레는 5~10월에만 */
const bugs=()=>{const m=new Date(now()+324e5).getUTCMonth()+1;return m>4&&m<11};
/* ---- 서울 날씨 받기: 들어올 때와 30분마다. 다른 맵으로 옮기며 새로 고쳐도 바로 보이게 이 탭에만 적어 둠 ---- */
const URL_='https://raw.githubusercontent.com/whales-team-lee/whales-team-lee.github.io/data/sea/seoul.json';let D0=null,got=-1e12,busy=false;
const at=d=>Date.parse(d.t.replace(' ','T')+':00+09:00'),fresh=()=>!!D0&&now()-at(D0)<108e5;
function take(d){if(!d||!TG[d.wx]||!(at(d)>0))return false;D0=d;S.wx=d.wx;return true}
async function pull(){if(busy||document.hidden||!S.on||Date.now()-got<18e5)return;busy=true;try{const r=await fetch(URL_+'?t='+Math.floor(Date.now()/6e5),{signal:AbortSignal.timeout?AbortSignal.timeout(8000):undefined});if(!r.ok)throw 0;const d=await r.json();if(!take(d))throw 0;got=Date.now();try{sessionStorage.setItem('wx',JSON.stringify(d))}catch(e){}}catch(e){got=Date.now()-15e5}busy=false}   /* 못 받으면 5분 뒤 다시 */
setInterval(()=>{if(E)pull()},3e4);document.addEventListener('visibilitychange',()=>{if(E)pull()});
/* 지금 상태로 바로 맞춤(들어올 때·켤 때) */
function snap(){if(S.play)return;[S.h,S.rise]=sunV=S.test||sun(now());const q=TG[S.cur=S.wt||(fresh()?S.wx:'sun')];S.R=q[0];S.N=q[1];S.C=q[2];S.W=q[1]?1:0;if(!S.W)capFree(true)}
/* 날씨 단추의 고르는 창: 내 화면에만. t 시간('' 지금 · 'day' 늘 밝은 낮 · 0~1440 그날 서울의 그 시각, 분) · w 날씨('' 실제). 맵을 옮길 때만 이어지고 다시 들어오면 지금·실제.
   시간만 바꾸면(슬라이더를 미는 동안) 해 높이만 바로 바꿈: 비·눈과 쌓인 눈은 그대로 둠 */
const PK={t:'',w:''};
function pick(t,w){const v=t===''||t==null?NaN:+t,w0=PK.w;PK.t=t==='day'?t:v>=0&&v<=1440?v:'';PK.w=TG[w]?w:'';S.test=PK.t==='day'?DAY:PK.t===''?null:sun(Math.floor((now()+324e5)/864e5)*864e5-324e5+PK.t*6e4);S.wt=PK.w||null;if(!S.on||S.play)return;if(PK.w===w0&&S.test)[S.h,S.rise]=sunV=S.test;else snap()}
/* 밤에 사진을 찍을 때 1초 동안 둘레를 밝힘(얼굴이 어둡지 않게) */
const flash=()=>{fla=performance.now()+1200};
/* 숨은 것을 찾는 놀이 중에는 누구나 같게 낮·맑음으로. 끝나면 쌓였던 눈까지 그대로 돌아옴 */
const DAY=[45,false];let keepW=0;function play(on){if(!!S.play===!!on)return;S.play=!!on;if(on)keepW=S.W;else{S.W=keepW;sunAt=-1e9}}
function set(on){S.on=on;if(on){snap();pull()}else capFree(true)}
return{init(o){E=o;({cx,cam,P,W2S,CLUB}=o);S.on=o.on;try{take(JSON.parse(sessionStorage.getItem('wx')||'null'))}catch(e){}try{const p=JSON.parse(sessionStorage.getItem('wxp')||'null');sessionStorage.removeItem('wxp');if(p)pick(p.t,p.w)}catch(e){}snap();pull()},pick,PK,ground,obj,post,cut,cutEnd,set,flash,play,S,sun,min:nowMin,get wx(){return fresh()?S.wx:null},stat:()=>({ms,fps,few,cap:CAP.size,mb:[...CAP.values()].reduce((a,v)=>a+(v.width||0)*(v.height||0)*4/1e6,0),big:capMax,job:JOB.length})}})();
