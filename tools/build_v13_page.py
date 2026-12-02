"""[기록용 · 2026-12-02 이후 실행 금지] 옛 index.html → v13.html (새 맵 WHALES Resort V1.3 시험판)
2026-12-02 새 맵이 첫 화면(index.html)으로 교체되어, 이제 index.html 을 직접 고친다. 이 파일은 어떤 부분을 바꿨는지 보여주는 기록으로만 남긴다.
index.html 은 그대로 두고, 맵에 묶인 부분만 바꿔 새 파일을 만든다. index.html 을 고친 뒤에도 다시 돌리면 된다.
먼저 tools/build_v13.py 로 m13/ (맵 조각·걷기 칸)을 만든다.
사용: python3 -I tools/build_v13_page.py
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.environ.get('V13_PAGE_FORCE') != '1':
    raise SystemExit('기록용 도구입니다: 2026-12-02부터 index.html 이 새 맵입니다. index.html 을 직접 고치세요.')
s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()


def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n >= 1, '찾지 못함: ' + old[:80]
    if count == 1:
        assert n == 1, f'{n}곳에 있음: ' + old[:80]
    s = s.replace(old, new)


def rex(pat, new):
    global s
    s2, n = re.subn(pat, lambda m: new, s, count=1, flags=re.S)
    assert n == 1, '찾지 못함: ' + pat[:80]
    s = s2


# 1) 데이터: 새 걷기 칸, 옛 오브젝트(건물·소품 그림)는 쓰지 않음
rep("'walk.json?v=1126w'", "'m13/walk.json?v=10'")
rep("'objects.json?v=1126f'", "'m13/objects.json?v=3'")
rep("[ground,atlas]=await Promise.all([IMG('ground.jpg?v=1126i'),IMG('atlas.png?v=1125m')]);",
    "atlas=await IMG('atlas.png?v=1125m');W.animal=W.grid;CH.draw_scale=.69;/* 새 맵 규격: 캐릭터 키 64px (92*.69) */ground=await G13(W.proj);")
# 가림 물체(m13/occ): 화면에 처음 보일 때 그림을 불러옴
rep("O.objects=O.objects.filter(o=>![102,107,19].includes(o.i));", "for(const o of O.objects)img[o.src]=new Image();")
rep("const objs=O.objects.map((o,i)=>({...o,idx:i,w:o.src?img[o.src].width/(img[o.src].hd||1):O.atlas[o.i][2],h:o.src?img[o.src].height/(img[o.src].hd||1):O.atlas[o.i][3]}));",
    "const objs=O.objects.map((o,i)=>({...o,idx:i}));")
rep("const vis=objs.filter(o=>o.x<x1&&o.x+o.w>x0&&o.y<y1&&o.y+o.h>y0);",
    "const vis=objs.filter(o=>o.x<x1&&o.x+o.w>x0&&o.y<y1&&o.y+o.h>y0);for(const o of vis){const m=img[o.src];if(!m.src)m.src=o.src+'?v=3'}")
# 요가장 앞기둥·앞난간: 캐릭터가 데크 앞쪽 밖에 있을 때만 캐릭터가 앞
rep("function objBehind(o,x,y){const [x0,x1,y0,y1]=o.box,inside=x>x0&&x<x1&&y>y0&&y<y1;",
    "function objBehind(o,x,y){const [x0,x1,y0,y1]=o.box,inside=x>x0&&x<x1&&y>y0&&y<y1;if(o.k==='front')return x>=x1||y>=y1;")
rep("const yIn=P.x>43.75&&P.x<66.25&&P.y>50&&P.y<63;", "const yIn=P.x>W.yoga[0]&&P.x<W.yoga[1]&&P.y>W.yoga[2]&&P.y<W.yoga[3];")

# 2) 맵 그림: 1024px 조각을 화면에 보이는 것만 불러서 그림 (안 불러진 곳은 작은 전체 그림으로)
G13 = r"""
/* ===== 새 맵 V1.3: 맵 그림 조각 (tools/build_v13_page.py) ===== */
async function G13(p){const ov=await IMG('m13/overview.webp?v=1');return{width:p.W,height:p.H,ov,T:p.tile,tc:p.tcols,tr:p.trows,t:{}}}
function drawGround13(){const g=ground,T=g.T,s=cam.s,x0=cam.x,y0=cam.y,x1=x0+vw/s,y1=y0+vh/s,k=g.ov.width/g.width;
  for(let r=Math.max(0,Math.floor(y0/T));r<=Math.min(g.tr-1,Math.floor(y1/T));r++)for(let c=Math.max(0,Math.floor(x0/T));c<=Math.min(g.tc-1,Math.floor(x1/T));c++){
    const key=r+'_'+c;let im=g.t[key];if(!im){im=g.t[key]=new Image();im.src='m13/tiles/'+key+'.webp?v=6'}
    const tx=c*T,ty=r*T,tw=Math.min(T,g.width-tx),th=Math.min(T,g.height-ty),dx=(tx-x0)*s,dy=(ty-y0)*s;
    if(im.complete&&im.naturalWidth)cx.drawImage(im,dx,dy,tw*s+.5,th*s+.5);else cx.drawImage(g.ov,tx*k,ty*k,tw*k,th*k,dx,dy,tw*s+.5,th*s+.5)}}
function inPoly13(p,x,y){let c=false;for(let i=0,j=p.length-1;i<p.length;j=i++){const [xi,yi]=p[i],[xj,yj]=p[j];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c}return c}
/* 시간이 걸리는 쓰레기: [초, 진주, 이름] — 옆에 서 있으면 진행 (2026-12-02 사용자 요청: 타이어 5분·검은 봉지 1분·플라스틱 상자 30초·양동이 10초, 진주는 Claude가 정함) */
const TT13={discarded_tire:[300,5,'폐타이어'],black_plastic_bag:[60,3,'검은 봉지'],plastic_crate:[30,2,'플라스틱 상자'],discarded_bucket:[10,1,'양동이']};
/* 반짝임: 쓰레기를 주운 순간·조약돌을 든 순간 테두리가 빛남. 시간이 걸리는 쓰레기는 치우는 동안 깜빡깜빡 */
const FX13=[];const blink13=()=>Math.floor(performance.now()/320)%2===0;
function glow13(f,on,s){if(!on){f();return}cx.save();cx.shadowColor='rgba(255,238,110,1)';cx.shadowBlur=10*s;f();f();cx.restore();f()}
function drawFX13(){const n=performance.now(),s=cam.s;for(let i=FX13.length-1;i>=0;i--){const e=FX13[i],a=1-(n-e.t0)/650;if(a<=0){FX13.splice(i,1);continue}const [mx,my]=W2S(e.x,e.y),sx=(mx-cam.x)*s,sy=(my-cam.y)*s;
  cx.save();cx.globalAlpha=a;if(e.k){const m=W.trash.kinds[e.k],im=TIM13[e.k];if(m&&im&&im.complete){const [w,h,ax,ay]=m;glow13(()=>cx.drawImage(im,sx-ax*s,sy-ay*s-(1-a)*10*s,w*s,h*s),true,s)}}
  cx.strokeStyle='rgba(255,240,140,'+a+')';cx.lineWidth=2*s;for(let j=0;j<6;j++){const g=j*1.047+(1-a)*.6,r1=(8+(1-a)*14)*s,r2=r1+5*s;cx.beginPath();cx.moveTo(sx+Math.cos(g)*r1,sy-8*s+Math.sin(g)*r1*.6);cx.lineTo(sx+Math.cos(g)*r2,sy-8*s+Math.sin(g)*r2*.6);cx.stroke()}cx.restore()}}
const TIM13={};function drawTrash13(k,sx,sy,o){const m=W.trash.kinds[k];if(!m)return;
let im=TIM13[k];if(!im){im=TIM13[k]=new Image();im.src='m13/trash/'+k+'.webp?v=1'}
  const s=cam.s,[w,h,ax,ay]=m;cx.fillStyle='rgba(41,64,45,.17)';cx.beginPath();cx.ellipse(sx,sy,w*.4*s,w*.15*s,0,0,6.28);cx.fill();
  const on=o&&o.p>0&&!o.left&&Math.hypot(o.x-P.x,o.y-P.y)<1.6&&blink13();if(im.complete&&im.naturalWidth)glow13(()=>cx.drawImage(im,sx-ax*s,sy-ay*s,w*s,h*s),on,s)}

/* 조약돌 (V1.3): 눌러서 하나씩 들기 → 해변 안 원하는 곳을 누르면 걸어가 내려놓기. 해변 밖으로 나가면 마지막 해변 자리에 내려놓음.
   옮긴 자리는 이 기기에 저장(wr_peb13). 서버 작업 때 모두가 같은 자리를 보도록 옮김 */
let PEB13=null,PEBC=null,PEBLAST=null;const PIM13={};
function peb13Init(){if(PEB13)return;const sv=jget('wr_peb13',{});PEB13=W.pebbles.map(([id,a,x,y,r])=>{const q=sv[id];return{id,a,x:q?q[0]:x,y:q?q[1]:y,r:r*Math.PI/180}})}
function peb13Save(){const o={};for(const q of W.pebbles)o[q[0]]=q;const sv={};for(const p of PEB13){const q=o[p.id];if(Math.abs(q[2]-p.x)>.01||Math.abs(q[3]-p.y)>.01)sv[p.id]=[+p.x.toFixed(2),+p.y.toFixed(2)]}store('wr_peb13',JSON.stringify(sv))}
function pebImg(a){let im=PIM13[a];if(!im){im=PIM13[a]=new Image();im.src='m13/peb/'+a+'.webp?v=2'}return im}
function drawPebbles13(){peb13Init();const s=cam.s,x0=cam.x-20,y0=cam.y-20,x1=cam.x+vw/s+20,y1=cam.y+vh/s+20;
  for(const p of PEB13){if(p===PEBC)continue;const [mx,my]=W2S(p.x,p.y);if(mx<x0||mx>x1||my<y0||my>y1)continue;const im=pebImg(p.a);if(!im.complete||!im.naturalWidth)continue;
    const z=p.a.startsWith('shell')?6.5:5;cx.save();cx.translate((mx-cam.x)*s,(my-cam.y)*s);cx.rotate(p.r);cx.drawImage(im,-z*s,-z*s,2*z*s,2*z*s);cx.restore()}}
const pebName=p=>p&&p.a.startsWith('shell')?'조개껍질':'조약돌';
function drawCarry13(){if(!PEBC)return;const im=pebImg(PEBC.a);if(!im.complete||!im.naturalWidth)return;const [mx,my]=W2S(P.x,P.y),s=cam.s,k=CH.draw_scale/.5;
  const r=P.dir==='left'?-1:1,z=PEBC.a.startsWith('shell')?8:7,fl=performance.now()-(PEBC.t0||0)<700;glow13(()=>cx.drawImage(im,(mx-cam.x)*s+r*11*k*s-z*s,(my-cam.y)*s-13*k*s-z*s,2*z*s,2*z*s),fl,s)}/* 한 손에 (보는 쪽 손), 든 순간 0.7초 반짝 */
/* 시간이 걸리는 쓰레기 치우는 중: 캐릭터 발 아래에 진행 막대와 남은 시간. 반짝임 효과도 여기서 그림 */
function drawTire13(){drawFX13();const t=TRASH.find(q=>!q.got&&q.p>0&&!q.left&&Math.hypot(q.x-P.x,q.y-P.y)<1.6);if(!t)return;const TT=TT13[t.k.slice(4)];const [mx,my]=W2S(P.x,P.y),s=cam.s,k=CH.draw_scale/.5,sx=(mx-cam.x)*s,sy=(my-cam.y)*s+22*s,bw=60*s;/* 발 아래 (머리 위는 안내 말풍선 자리) */
  cx.fillStyle='rgba(20,30,40,.78)';cx.beginPath();cx.roundRect(sx-bw/2-3*s,sy-3*s,bw+6*s,11*s,5*s);cx.fill();cx.fillStyle='#5FD38D';cx.beginPath();cx.roundRect(sx-bw/2,sy,Math.max(2*s,bw*t.p/TT[0]),5*s,2.5*s);cx.fill();
  const left=Math.max(0,Math.ceil(TT[0]-t.p));cx.font=`bold ${Math.round(11*Math.max(.9,s))}px sans-serif`;cx.textAlign='center';cx.fillStyle='#fff';cx.strokeStyle='rgba(0,0,0,.6)';cx.lineWidth=3;const tx=`${Math.floor(left/60)}:${String(left%60).padStart(2,'0')}`;/* 남은 시간만 (큰 쓰레기와 같게) */cx.strokeText(tx,sx,sy+20*s);cx.fillText(tx,sx,sy+20*s)}
function peb13Drop(x,y,msg){if(!PEBC)return;const nm=pebName(PEBC);PEBC.x=x;PEBC.y=y;PEBC=null;peb13Save();toast(msg?nm+msg:nm+'을 내려놓았어요')}
function peb13Tick(){if(!PEBC)return;if(inPoly13(W.trash.poly,P.x,P.y)&&canWalk(P.x,P.y))PEBLAST=[P.x,P.y];
  else{const [x,y]=PEBLAST||[PEBC.x-.5,PEBC.y-.5];peb13Drop(x,y,'은 해변에서만 옮길 수 있어요\n마지막 해변 자리에 내려놓았어요')}}
/* 길 끝 'NEW 맵' 차단대 2m 앞에 오면 준비중 안내 (멀어졌다 다시 오면 또 안내) */
let EXIT13=null;function exit13Tick(){let near=null;for(const e of W.exitSpots)if(e.kind==='new'&&Math.hypot(e.x-P.x,e.y-P.y)<3.5){near=e;break}
  if(near&&near!==EXIT13)toast('NEW 맵은 준비중입니다');EXIT13=near}
function peb13Tap(ex,ey,wx,wy){peb13Init();const tx=cam.x+ex/cam.s,ty=cam.y+ey/cam.s;
  if(!PEBC){let best=null,bd=Math.max(18,16*cam.s)/cam.s;for(const p of PEB13){const [mx,my]=W2S(p.x,p.y),d=Math.hypot(mx-tx,my-ty);if(d<bd){bd=d;best=p}}
    if(!best)return false;const take=()=>{PEBC=best;best.t0=performance.now();PEBLAST=[P.x,P.y];toast(pebName(best)+'을 들었어요\n해변 안 원하는 곳을 누르면 내려놓아요')};
    if(Math.hypot(best.x-P.x,best.y-P.y)<1.6){P.path=[];take();return true}
    const pa=astar(P.x,P.y,best.x,best.y);if(!pa||!pa.length)return false;P.path=pa;P.sit=null;P.emo=null;P.onArrive=take;tapMark={x:best.x,y:best.y,t:.8};return true}
  if(!inPoly13(W.trash.poly,wx,wy)||!canWalk(wx,wy))return false;
  /* 누른 자리에 그대로 내려놓고, 캐릭터는 그 앞(화면 아래쪽 0.5m)에 섬 */
  const drop=()=>peb13Drop(wx,wy);const fx=canWalk(wx+1,wy+1)?wx+1:wx,fy=canWalk(wx+1,wy+1)?wy+1:wy;if(Math.hypot(fx-P.x,fy-P.y)<.6){drop();return true}
  const pa=astar(P.x,P.y,fx,fy);if(!pa||!pa.length)return false;P.path=pa;P.sit=null;P.emo=null;P.onArrive=drop;tapMark={x:wx,y:wy,t:.8};return true}
"""
rep("let W,O,CH,AM,PETS,SWIM,NC,PROPS,ground,atlas,img={};", "let W,O,CH,AM,PETS,SWIM,NC,PROPS,ground,atlas,img={};" + G13)
rep("cx.drawImage(ground,cam.x,cam.y,vw/cam.s,vh/cam.s,0,0,vw,vh);", "drawGround13();")
rep("g.drawImage(ground,0,0,ground.width*k,ground.height*k);", "g.drawImage(ground.ov,0,0,ground.width*k,ground.height*k);")

# 3) 투영: 2:1 (K=16, R=0.5). 1칸 = 0.5m
rep("const {OX,OY}=W.proj,K=16,R=0.41;", "const {OX,OY,K,R}=W.proj;")
rep("function drawLadders(now){", "function drawLadders(now){return;")

# 4) 시작 위치·저장 위치 (옛 맵 좌표와 섞이지 않게 따로 저장)
rep("const LOB=W.portals.find(q=>q.id==='lobby'),SPAWN=LOB?{x:LOB.x,y:LOB.y+3.6}:W.spawn;", "const SPAWN=W.spawn;")
rep("jget('wr_pos',null)", "jget('wr_pos13',null)")
rep("store('wr_pos',JSON.stringify(", "store('wr_pos13',JSON.stringify(")

# 5) 입장 스팟: V1.3 입구 좌표, 스팟에 오면 입장 확인 → 화면 전환
rex(r"const TRI=\[\['lobby'.*?grey:\['home'\]\.includes\(id\)\}\)\);",
    "const TRI=W.tri.map(([id,x,y,name,blue])=>({id,x,y,name,blue,grey:id==='home'}));")   # 숙소(개인 홈피) 스팟은 원래처럼 회색
rep("const ROOMS={", "const ROOMS={\n club1:{en:'CLUB',name:'동호회',bg:'#F1ECFF',d:'동호회(길드) 공간은 준비중이에요.',a:[]},\n club2:{en:'CLUB',name:'동호회',bg:'#FFF8DC',d:'동호회(길드) 공간은 준비중이에요.',a:[]},\n food:{en:'FOOD COURT',name:'푸드코트',bg:'#FFF0E3',d:'준비중이에요.',a:[]},")
rep("const PHOTO={x:55.04,y:27.2,r:1.3};", "const PHOTO=W.photo;")

# 6) 요가 매트·의자: 새 자리
rep("const DECKZ=.68;const MATS=[];for(let r=0;r<4;r++)for(let c=0;c<7;c++)MATS.push([43.75+1.5+c*2.95+.95,50+1.8+r*2.6+.35]);",
    "const DECKZ=.645;/* 데크 0.258m = 10.3px */const MATS=W.mats.filter(m=>!m.coach).map(m=>[m.x,m.y]);")
rep("const YOGI=[15,26].map(", "const YOGI=[2,9].map(")   # 요가하는 사람 2명: 새 매트 12개 중 3번째·10번째
rep("const RTABLES=[[67.5,116.2],[73.5,117],[79.5,116.2]];", "const RTABLES=[];")
rex(r"const onDeck=it\.x>44\.2&&it\.x<65\.8&&it\.y>50\.4&&it\.y<63\.0&&!\(it\.o&&it\.o\.sit\);",
    "const onDeck=it.x>W.yoga[0]&&it.x<W.yoga[1]&&it.y>W.yoga[2]&&it.y<W.yoga[3]&&!(it.o&&it.o.sit);")

# 7) NPC: 새 자리 (W.npc, u)
rep("const LOCAL_HOME=[67,19.8];", "const LOCAL_HOME=W.npc.local;")
for nid, key, ox, oy in [('classroom', 'coach', '20.42', '59.98'), ('pool_50', 'judge', '44.2', '86.9'), ('mfg', 'mfg', '85', '38.9'), ('pools', 'pools', '40.6', '101.2')]:
    rep(f"NPCS.push({{id:'{nid}',x:{ox},y:{oy},hx:{ox},hy:{oy},", f"NPCS.push({{id:'{nid}',x:W.npc.{key}[0],y:W.npc.{key}[1],hx:W.npc.{key}[0],hy:W.npc.{key}[1],")
rep("const tx=rnd(62,92),ty=rnd(19.6,23.5);", "const LA=W.npc.localArea,tx=rnd(LA[0],LA[1]),ty=rnd(LA[2],LA[3]);")

# 고정 NPC 그림(최우수강사·프다져지·마필고수·로컬다이버)도 캐릭터 크기 비율에 맞춤, 누르는 범위도 같이
rep("const fw=o.fw||52,fh=96,h=46*cam.s,", "const fw=o.fw||52,fh=96,h=46*CH.draw_scale/.5*cam.s,")
rep("if(Math.abs(clientX-sx)<16*cam.s&&clientY<sy+4*cam.s&&clientY>sy-48*cam.s)return n", "if(Math.abs(clientX-sx)<22*cam.s&&clientY<sy+4*cam.s&&clientY>sy-66*cam.s)return n")

# 8) 해변 쓰레기: 하루 10개 무작위(해변 안, 바다 입장·사진 스팟·마필고수·로컬다이버 물가 제외), 그림은 V1.3 쓰레기
rep("const TRASH_KINDS=['t_net','t_snack','t_beer','t_pet','t_can','t_bag','t_foam'];",
    "const TRASH_KINDS=Object.keys(W.trash.kinds).map(k=>'v13_'+k);")
rex(r"const x=3\+r\(\)\*104,y=20\.5\+r\(\)\*11;if\(!canWalk\(x,y\)\)continue;.*?y<24\.5\)\)continue;",
    "const T=W.trash,B=T.box,x=B[0]+r()*(B[1]-B[0]),y=B[2]+r()*(B[3]-B[2]);if(!canWalk(x,y)||!inPoly13(T.poly,x,y))continue;if(T.avoid.some(a=>Math.hypot(x-a[0],y-a[1])<a[2])||T.avoidRect.some(a=>x>a[0]&&x<a[1]&&y>a[2]&&y<a[3]))continue;")
rep("function drawProp(k,sx,sy,sc){", "function drawProp(k,sx,sy,sc,o){if(k.startsWith('v13_')){drawTrash13(k.slice(4),sx,sy,o);return}")
rep("else if(it.t==='d')drawProp(it.o.k,sx,sy,it.o.s);", "else if(it.t==='d')drawProp(it.o.k,sx,sy,it.o.s,it.o);")
rep("function checkTrash(){for(const t of TRASH){if(t.got)continue;if(Math.hypot(t.x-P.x,t.y-P.y)<1.1){t.got=true;const got=TRASH.filter(q=>q.got).map(q=>q.i);store('wr_trash_'+today(),JSON.stringify(got));G.gem+=1;save();drawStats();P.pickT=.9;toast(`해변 쓰레기를 주웠어요\\n진주 +1 (오늘 ${got.length}/10)`)}}}",
    "function checkTrash(){const now=performance.now()/1000,dt=Math.min(.1,now-(checkTrash.t||now));checkTrash.t=now;for(const t of TRASH){if(t.got)continue;const near=Math.hypot(t.x-P.x,t.y-P.y)<1.6,TT=TT13[t.k.slice(4)];"
    "if(TT){if(!near){if(t.p>0&&!t.left){t.left=1;toast(TT[2]+'에서 멀어지면 멈춰요. 다시 오면 이어서 치워요')}continue}t.left=0;if(!P.path.length&&!P.sit){if(!t.p){t.p=0.01;const m=TT[0]>=60?(TT[0]/60)+'분':TT[0]+'초';toast(TT[2]+'는 '+m+' 동안 치워요. 옆에 있으면 계속 진행돼요')}t.p+=dt;P.dir='up';if(t.p<TT[0])continue}else continue}"
    "else if(!near)continue;t.got=true;FX13.push({k:t.k.slice(4),x:t.x,y:t.y,t0:performance.now()});const got=TRASH.filter(q=>q.got).map(q=>q.i);store('wr_trash13_'+today(),JSON.stringify(got));const gem=TT?TT[1]:1;G.gem+=gem;save();drawStats();P.pickT=.9;toast(TT?`${TT[2]}를 치웠어요\\n진주 +${gem} (오늘 ${got.length}/10)`:`해변 쓰레기를 주웠어요\\n진주 +1 (오늘 ${got.length}/10)`)}}")
# 주운 기록은 새 맵 따로 (같은 사이트의 지금 게임과 섞이지 않게)
rep("jget('wr_trash_'+today(),[])", "jget('wr_trash13_'+today(),[])")

# 9) 큰 쓰레기: 새 해변 왼쪽·오른쪽 끝 후보 자리(W.bigTrash)에서 무작위. 진행 기록은 새 맵 따로.
#    새 맵은 캐릭터가 커서(×1.38) 그림 크기·다가가는 거리·줍는 자리도 같은 비율로
rex(r"function btSpot\(side\)\{.*?return side\?\[96,24\]:\[12,25\]\}",
    "function btSpot(side){const L=W.bigTrash[side?1:0];const q=L[Math.floor(Math.random()*L.length)];return [q[0],q[1]]}")
rep("jget('wr_bt2',null)", "jget('wr_bt13b',null)")   # 13b: 1.5배로 키우며 자리 기준을 바꿔 새로 뽑음
rep("store('wr_bt2',", "store('wr_bt13b',")
rep("let near=null,bd=2.4;for(const t of BT)", "let near=null,bd=4.6;for(const t of BT)")
rep("const fx=near.x+.9,fy=near.y+.9;", "const fx=near.x+1.8,fy=near.y+1.8;")
rep("t.helpers.push({x:t.x+1.6,y:t.y+.3,", "t.helpers.push({x:t.x+3.2,y:t.y+.6,")
rep("const s=cam.s,w=125*s,h=91*s;cx.drawImage(im,", "const s=cam.s,w=125*s*CH.draw_scale/.5*1.5,h=91*s*CH.draw_scale/.5*1.5;cx.drawImage(im,")

# 10) 조약돌 연결: 그리기(땅 바로 위), 들고 있는 돌(캐릭터 가슴 앞), 매 프레임 해변 검사, 누르기
rep("drawGround13();drawRopes(now);", "drawGround13();drawPebbles13();drawRopes(now);")
rep("checkTrash();btTick(dt,moving);", "checkTrash();peb13Tick();exit13Tick();btTick(dt,moving);")
rep("for(const [k,t,sx,sy] of over){", "drawCarry13();drawTire13();for(const [k,t,sx,sy] of over){")
rep("let [wx,wy]=S2W(cam.x+e.clientX/cam.s,cam.y+e.clientY/cam.s);", "let [wx,wy]=S2W(cam.x+e.clientX/cam.s,cam.y+e.clientY/cam.s);if(peb13Tap(e.clientX,e.clientY,wx,wy)){drag=null;return}")
# 요가 매트 누르기 범위도 새 데크로
rep("if(wx>42.5&&wx<66.25&&wy>48.5&&wy<63){", "if(wx>W.yoga[0]-1&&wx<W.yoga[1]&&wy>W.yoga[2]-1&&wy<W.yoga[3]){")

# 11) 수영장 물결 고리: 턱에 겹치지 않게 조금 아래로, 더 연하게
rep("cx.strokeStyle='rgba(255,255,255,.9)';cx.lineWidth=1.6;cx.beginPath();cx.ellipse(sx,wl,16*cam.s,4*cam.s,0,0,6.28);cx.stroke();return top}",
    "cx.strokeStyle='rgba(255,255,255,.45)';cx.lineWidth=1.3;cx.beginPath();cx.ellipse(sx,wl+14*s,18*cam.s,4.5*cam.s,0,0,6.28);cx.stroke();return top}")
# 12) STORE 입장 → 상점 전체 화면 바로 (슈트 갈아입기도 상점 안에서)
rep("if(t.id==='rental')openRental(door);else if(t.id==='shop'&&RB)openShop();", "if(t.id==='rental'&&RB)openShop();else if(t.id==='rental')openRental(door);else if(t.id==='shop'&&RB)openShop();")
# 13) 푸드코트 의자: 누르는 범위 넓게 (새 맵은 칸이 작아서)
rep("let bd=1.0;for(const q of W.beanbags)if(q.stool){const d=Math.hypot(q.x+.25-wx,q.y+.25-wy);", "let bd=1.8;for(const q of W.beanbags)if(q.stool){const d=Math.hypot(q.x-wx,q.y-wy);")

# 14) 개·고양이 3마리씩 (2026-12-02). 땅(걷는 칸) 어디서나, 고양이는 가끔 건물 지붕에 올라가 쉼. 새(갈매기)는 2배
rep("const okLand=(x,y)=>x>1&&x<109&&y>19&&y<139&&LAND.has(cell(W.animal,x,y));", "const okLand=(x,y)=>cell(W.grid,x,y)===0;")
rex(r"function spawnPet\(kind,sk\)\{for\(let i=0;i<500;i\+\+\)\{const x=rnd\(18,96\),y=rnd\(44,136\);",
    "function spawnPet(kind,sk){for(let i=0;i<2000;i++){const x=rnd(W.origin[0],W.origin[0]+W.cols*W.cell),y=rnd(W.origin[1],W.origin[1]+W.rows*W.cell);")
rep("spawnPet('dog',PETS.dog[0]);spawnPet('dog',PETS.dog[1]);spawnPet('cat',PETS.cat[0]);spawnPet('cat',PETS.cat[1]);",
    "spawnPet('dog',PETS.dog[0]);spawnPet('dog',PETS.dog[1]);spawnPet('dog',PETS.dog[0]);spawnPet('cat',PETS.cat[0]);spawnPet('cat',PETS.cat[1]);spawnPet('cat',PETS.cat[0]);")
rep("const m=PETS.sheets[o.sk],im=img[o.sk],s=(o.kind==='dog'?.24:.22)*.7*cam.s;", "const m=PETS.sheets[o.sk],im=img[o.sk],s=(o.kind==='dog'?.24:.22)*.7*cam.s*CH.draw_scale/.5;")
rep("function stepPet(o,dt){o.t-=dt;if(o.mode!=='walk'){if(o.t<=0){o.mode='walk';o.t=rnd(2,6);o.a=rnd(0,6.28)}return}",
    "function stepPet(o,dt){o.t-=dt;if(o.roof){if(o.t<=0){o.x=o.roof[3];o.y=o.roof[4];o.roof=null;o.mode='walk';o.t=rnd(3,6);o.a=rnd(0,6.28)}return}"
    "if(o.kind==='cat'&&o.go){const dx=o.go[3]-o.x,dy=o.go[4]-o.y,d=Math.hypot(dx,dy);if(d<1.2){o.roof=o.go;o.go=null;o.t=rnd(12,30);return}o.a=Math.atan2(dy,dx)}"
    "if(o.mode!=='walk'){if(o.t<=0){o.mode='walk';o.t=rnd(2,6);o.a=rnd(0,6.28);if(o.kind==='cat'&&Math.random()<.35){let b=null,bd=40;for(const r of W.roofs){const d=Math.hypot(r[3]-o.x,r[4]-o.y);if(d<bd){bd=d;b=r}}o.go=b}}return}")
rep("if(okLand(nx,ny)){o.x=nx;o.y=ny}else o.a=rnd(0,6.28);\n  if(o.t<=0){if(Math.random()<.4)", "if(okLand(nx,ny)){o.x=nx;o.y=ny}else{o.a=rnd(0,6.28);o.go=null}\n  if(o.t<=0){if(Math.random()<.4)")
rep("...A.filter(o=>o.kind!=='gull').map(o=>({t:'a',o,x:o.x,y:o.y}))", "...A.filter(o=>o.kind!=='gull'&&!o.roof).map(o=>({t:'a',o,x:o.x,y:o.y}))")
rep("drawCarry13();drawTire13();for(const [k,t,sx,sy] of over){", "drawCarry13();drawTire13();for(const o of A)if(o.roof){const [mx,my]=W2S(o.roof[0],o.roof[1],o.roof[2]);o.mode='idle';drawPet(o,(mx-cam.x)*cam.s,(my-cam.y)*cam.s)}for(const [k,t,sx,sy] of over){")
rep("for(let i=0;i<4;i++)spawnBird(false);", "for(let i=0;i<8;i++)spawnBird(false);")
rep("if(A.filter(o=>o.kind==='gull').length<5)spawnBird();nextBird=rnd(1.5,3.5)}", "if(A.filter(o=>o.kind==='gull').length<10)spawnBird();nextBird=rnd(.75,1.75)}")
# 15) 유리 지붕(요가장·레스토랑): 그 건물 안에 들어가면 반투명
rep("if(o.k==='roof'&&inYoga)cx.globalAlpha=.35;", "if(o.k==='roof'&&P.x>o.box[0]&&P.x<o.box[1]&&P.y>o.box[2]&&P.y<o.box[3])cx.globalAlpha=.35;")
# 16) 앉기 버튼: 요가장 데크 범위를 새 맵으로
rep("const deck=P.x>44.2&&P.x<65.8&&P.y>50.4&&P.y<63.0;", "const deck=P.x>W.yoga[0]&&P.x<W.yoga[1]&&P.y>W.yoga[2]&&P.y<W.yoga[3];")

# 17) 옛 맵 자리에 묶인 것은 잠시 끔 (새 자리로 옮길 때 하나씩 다시 켬):
#    NPC, 장식, 쓰레기, 큰 쓰레기, 수영하는 사람, 동물, 거북, 레인 줄, 썬베드 버디
rep("function spawnTurtle(){", "function spawnTurtle(){return;")
rep("function drawRopes(now){", "function drawRopes(now){return;")
rep("function drawBuddy(){", "function drawBuddy(){return;")
rep("requestAnimationFrame(frame);\nsetTimeout(", "DECO.length=0;SW2.length=0;for(let i=A.length-1;i>=0;i--)if(A[i].kind==='turtle')A.splice(i,1);\nrequestAnimationFrame(frame);\nsetTimeout(")

rep("<title>", "<title>[V1.3 시험판] ", 1) if s.count("<title>") == 1 else None
open(os.path.join(ROOT, 'v13.html'), 'w', encoding='utf-8').write(s)
print('v13.html', len(s))
