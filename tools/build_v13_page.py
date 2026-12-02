"""index.html → v13.html (새 맵 WHALES Resort V1.3 시험판)
index.html 은 그대로 두고, 맵에 묶인 부분만 바꿔 새 파일을 만든다. index.html 을 고친 뒤에도 다시 돌리면 된다.
먼저 tools/build_v13.py 로 m13/ (맵 조각·걷기 칸)을 만든다.
사용: python3 -I tools/build_v13_page.py
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
rep("'walk.json?v=1126w'", "'m13/walk.json?v=8'")
rep("'objects.json?v=1126f'", "'m13/objects.json?v=1'")
rep("[ground,atlas]=await Promise.all([IMG('ground.jpg?v=1126i'),IMG('atlas.png?v=1125m')]);",
    "atlas=await IMG('atlas.png?v=1125m');W.animal=W.grid;CH.draw_scale=.69;/* 새 맵 규격: 캐릭터 키 64px (92*.69) */ground=await G13(W.proj);")
# 가림 물체(m13/occ): 화면에 처음 보일 때 그림을 불러옴
rep("O.objects=O.objects.filter(o=>![102,107,19].includes(o.i));", "for(const o of O.objects)img[o.src]=new Image();")
rep("const objs=O.objects.map((o,i)=>({...o,idx:i,w:o.src?img[o.src].width/(img[o.src].hd||1):O.atlas[o.i][2],h:o.src?img[o.src].height/(img[o.src].hd||1):O.atlas[o.i][3]}));",
    "const objs=O.objects.map((o,i)=>({...o,idx:i}));")
rep("const vis=objs.filter(o=>o.x<x1&&o.x+o.w>x0&&o.y<y1&&o.y+o.h>y0);",
    "const vis=objs.filter(o=>o.x<x1&&o.x+o.w>x0&&o.y<y1&&o.y+o.h>y0);for(const o of vis){const m=img[o.src];if(!m.src)m.src=o.src+'?v=1'}")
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
    const key=r+'_'+c;let im=g.t[key];if(!im){im=g.t[key]=new Image();im.src='m13/tiles/'+key+'.webp?v=4'}
    const tx=c*T,ty=r*T,tw=Math.min(T,g.width-tx),th=Math.min(T,g.height-ty),dx=(tx-x0)*s,dy=(ty-y0)*s;
    if(im.complete&&im.naturalWidth)cx.drawImage(im,dx,dy,tw*s+.5,th*s+.5);else cx.drawImage(g.ov,tx*k,ty*k,tw*k,th*k,dx,dy,tw*s+.5,th*s+.5)}}
function inPoly13(p,x,y){let c=false;for(let i=0,j=p.length-1;i<p.length;j=i++){const [xi,yi]=p[i],[xj,yj]=p[j];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c}return c}
const TIM13={};function drawTrash13(k,sx,sy){const m=W.trash.kinds[k];if(!m)return;let im=TIM13[k];if(!im){im=TIM13[k]=new Image();im.src='m13/trash/'+k+'.webp?v=1'}
  const s=cam.s,[w,h,ax,ay]=m;cx.fillStyle='rgba(41,64,45,.17)';cx.beginPath();cx.ellipse(sx,sy,w*.4*s,w*.15*s,0,0,6.28);cx.fill();
  if(im.complete&&im.naturalWidth)cx.drawImage(im,sx-ax*s,sy-ay*s,w*s,h*s)}

/* 조약돌 (V1.3): 눌러서 하나씩 들기 → 해변 안 원하는 곳을 누르면 걸어가 내려놓기. 해변 밖으로 나가면 마지막 해변 자리에 내려놓음.
   옮긴 자리는 이 기기에 저장(wr_peb13). 서버 작업 때 모두가 같은 자리를 보도록 옮김 */
let PEB13=null,PEBC=null,PEBLAST=null;const PIM13={};
function peb13Init(){if(PEB13)return;const sv=jget('wr_peb13',{});PEB13=W.pebbles.map(([id,a,x,y,r])=>{const q=sv[id];return{id,a,x:q?q[0]:x,y:q?q[1]:y,r:r*Math.PI/180}})}
function peb13Save(){const o={};for(const q of W.pebbles)o[q[0]]=q;const sv={};for(const p of PEB13){const q=o[p.id];if(Math.abs(q[2]-p.x)>.01||Math.abs(q[3]-p.y)>.01)sv[p.id]=[+p.x.toFixed(2),+p.y.toFixed(2)]}store('wr_peb13',JSON.stringify(sv))}
function pebImg(a){let im=PIM13[a];if(!im){im=PIM13[a]=new Image();im.src='m13/peb/'+a+'.webp?v=1'}return im}
function drawPebbles13(){peb13Init();const s=cam.s,x0=cam.x-20,y0=cam.y-20,x1=cam.x+vw/s+20,y1=cam.y+vh/s+20;
  for(const p of PEB13){if(p===PEBC)continue;const [mx,my]=W2S(p.x,p.y);if(mx<x0||mx>x1||my<y0||my>y1)continue;const im=pebImg(p.a);if(!im.complete||!im.naturalWidth)continue;
    cx.save();cx.translate((mx-cam.x)*s,(my-cam.y)*s);cx.rotate(p.r);cx.drawImage(im,-5*s,-5*s,10*s,10*s);cx.restore()}}
function drawCarry13(){if(!PEBC)return;const im=pebImg(PEBC.a);if(!im.complete||!im.naturalWidth)return;const [mx,my]=W2S(P.x,P.y),s=cam.s,k=CH.draw_scale/.5;
  cx.drawImage(im,(mx-cam.x)*s-9*s,(my-cam.y)*s-20*k*s-9*s,18*s,18*s)}/* 두 손 높이(배 앞) */
function peb13Drop(x,y,msg){if(!PEBC)return;PEBC.x=x+.5;PEBC.y=y+.5;PEBC=null;peb13Save();toast(msg||'조약돌을 내려놓았어요')}
function peb13Tick(){if(!PEBC)return;if(inPoly13(W.trash.poly,P.x,P.y)&&canWalk(P.x,P.y))PEBLAST=[P.x,P.y];
  else{const [x,y]=PEBLAST||[PEBC.x-.5,PEBC.y-.5];peb13Drop(x,y,'조약돌은 해변에서만 옮길 수 있어요\n마지막 해변 자리에 내려놓았어요')}}
/* 길 끝 'NEW 맵' 차단대 2m 앞에 오면 준비중 안내 (멀어졌다 다시 오면 또 안내) */
let EXIT13=null;function exit13Tick(){let near=null;for(const e of W.exitSpots)if(e.kind==='new'&&Math.hypot(e.x-P.x,e.y-P.y)<3.5){near=e;break}
  if(near&&near!==EXIT13)toast('NEW 맵은 준비중입니다');EXIT13=near}
function peb13Tap(ex,ey,wx,wy){peb13Init();const tx=cam.x+ex/cam.s,ty=cam.y+ey/cam.s;
  if(!PEBC){let best=null,bd=Math.max(18,16*cam.s)/cam.s;for(const p of PEB13){const [mx,my]=W2S(p.x,p.y),d=Math.hypot(mx-tx,my-ty);if(d<bd){bd=d;best=p}}
    if(!best)return false;const take=()=>{PEBC=best;PEBLAST=[P.x,P.y];toast('조약돌을 들었어요\n해변 안 원하는 곳을 누르면 내려놓아요')};
    if(Math.hypot(best.x-P.x,best.y-P.y)<1.6){P.path=[];take();return true}
    const pa=astar(P.x,P.y,best.x,best.y);if(!pa||!pa.length)return false;P.path=pa;P.sit=null;P.emo=null;P.onArrive=take;tapMark={x:best.x,y:best.y,t:.8};return true}
  if(!inPoly13(W.trash.poly,wx,wy)||!canWalk(wx,wy))return false;
  const drop=()=>peb13Drop(P.x,P.y);if(Math.hypot(wx-P.x,wy-P.y)<.6){drop();return true}
  const pa=astar(P.x,P.y,wx,wy);if(!pa||!pa.length)return false;P.path=pa;P.sit=null;P.emo=null;P.onArrive=drop;tapMark={x:wx,y:wy,t:.8};return true}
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
rep("function drawProp(k,sx,sy,sc){", "function drawProp(k,sx,sy,sc){if(k.startsWith('v13_')){drawTrash13(k.slice(4),sx,sy);return}")
rep("if(Math.hypot(t.x-P.x,t.y-P.y)<1.1){t.got=true;", "if(Math.hypot(t.x-P.x,t.y-P.y)<1.6){t.got=true;")
# 주운 기록은 새 맵 따로 (같은 사이트의 지금 게임과 섞이지 않게)
rep("jget('wr_trash_'+today(),[])", "jget('wr_trash13_'+today(),[])")
rep("store('wr_trash_'+today(),", "store('wr_trash13_'+today(),")

# 9) 큰 쓰레기: 새 해변 왼쪽·오른쪽 끝 후보 자리(W.bigTrash)에서 무작위. 진행 기록은 새 맵 따로.
#    새 맵은 캐릭터가 커서(×1.38) 그림 크기·다가가는 거리·줍는 자리도 같은 비율로
rex(r"function btSpot\(side\)\{.*?return side\?\[96,24\]:\[12,25\]\}",
    "function btSpot(side){const L=W.bigTrash[side?1:0];const q=L[Math.floor(Math.random()*L.length)];return [q[0],q[1]]}")
rep("jget('wr_bt2',null)", "jget('wr_bt13',null)")
rep("store('wr_bt2',", "store('wr_bt13',")
rep("let near=null,bd=2.4;for(const t of BT)", "let near=null,bd=3.3;for(const t of BT)")
rep("const fx=near.x+.9,fy=near.y+.9;", "const fx=near.x+1.25,fy=near.y+1.25;")
rep("t.helpers.push({x:t.x+1.6,y:t.y+.3,", "t.helpers.push({x:t.x+2.2,y:t.y+.4,")
rep("const s=cam.s,w=125*s,h=91*s;cx.drawImage(im,", "const s=cam.s,w=125*s*CH.draw_scale/.5,h=91*s*CH.draw_scale/.5;cx.drawImage(im,")

# 10) 조약돌 연결: 그리기(땅 바로 위), 들고 있는 돌(캐릭터 가슴 앞), 매 프레임 해변 검사, 누르기
rep("drawGround13();drawRopes(now);", "drawGround13();drawPebbles13();drawRopes(now);")
rep("checkTrash();btTick(dt,moving);", "checkTrash();peb13Tick();exit13Tick();btTick(dt,moving);")
rep("for(const [k,t,sx,sy] of over){", "drawCarry13();for(const [k,t,sx,sy] of over){")
rep("let [wx,wy]=S2W(cam.x+e.clientX/cam.s,cam.y+e.clientY/cam.s);", "let [wx,wy]=S2W(cam.x+e.clientX/cam.s,cam.y+e.clientY/cam.s);if(peb13Tap(e.clientX,e.clientY,wx,wy)){drag=null;return}")
# 요가 매트 누르기 범위도 새 데크로
rep("if(wx>42.5&&wx<66.25&&wy>48.5&&wy<63){", "if(wx>W.yoga[0]-1&&wx<W.yoga[1]&&wy>W.yoga[2]-1&&wy<W.yoga[3]){")

# 11) 옛 맵 자리에 묶인 것은 잠시 끔 (새 자리로 옮길 때 하나씩 다시 켬):
#    NPC, 장식, 쓰레기, 큰 쓰레기, 수영하는 사람, 동물, 거북, 레인 줄, 썬베드 버디
rep("function spawnTurtle(){", "function spawnTurtle(){return;")
rep("function spawnPet(kind,sk){", "function spawnPet(kind,sk){return;")
rep("function drawRopes(now){", "function drawRopes(now){return;")
rep("function drawBuddy(){", "function drawBuddy(){return;")
rep("requestAnimationFrame(frame);\nsetTimeout(", "DECO.length=0;SW2.length=0;for(let i=A.length-1;i>=0;i--)if(A[i].kind!=='gull')A.splice(i,1);\nrequestAnimationFrame(frame);\nsetTimeout(")

rep("<title>", "<title>[V1.3 시험판] ", 1) if s.count("<title>") == 1 else None
open(os.path.join(ROOT, 'v13.html'), 'w', encoding='utf-8').write(s)
print('v13.html', len(s))
