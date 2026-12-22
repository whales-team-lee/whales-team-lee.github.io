/* 중앙광장: 원형 바다 바닥(항상) + 크리스마스 트리(2026-12-31 밤까지) — 2026-12-22
   자리 (299, 334) 게임 좌표, 바닥 지름 16m, 트리 높이 10m·폭 5.2m. 규격은 docs/맵그림_제작규칙.md (2:1, 1m = 32·16·40px)
   index.html에서 부르는 곳: init(맵 자료 읽은 뒤) · floor(바닥 그린 뒤) · fx(트리 앞뒤 빛) · tick(매 프레임) · noTrash(쓰레기 자리) */
window.PLAZA=(()=>{
  const X=299,Y=334,CX=2052+(X-Y)*16,CY=4+(X+Y)*8,V='?v=1222';
  const END=Date.UTC(2026,11,31,15,0,0);/* 한국 시각 2027-01-01 00:00 = 12월 31일 밤 자정 */
  const TW=736,TH=1418,TK=461.3/TH,T={x:CX-369.5*TK,y:CY+58.3-461.3,w:TW*TK,h:461.3},R=4.3;
  const on=()=>Date.now()<END;let keep=null,fl=null,G=null;
  const IM=s=>{const i=new Image();i.src=s;return i},ok=i=>i&&i.complete&&i.naturalWidth;
  function init(W,O){const u='m13/plaza/floor.webp'+V;/* 2026-12-22: 실패하면 다시 받음(index.html IMG, V55 규칙) */if(window.IMG)window.IMG(u).then(i=>fl=i).catch(()=>{});else fl=IM(u);if(!on())return;G=W;
    /* 밑동만 막음: 원래 칸을 기억해 두었다가 끝나면 되돌림 */
    keep=[];const [ox,oy]=W.origin,c=W.cell;for(let r=0;r<W.rows;r++){const y=oy+(r+.5)*c;if(Math.abs(y-Y)>R)continue;let s=W.grid[r],n='';for(let k=0;k<W.cols;k++){const x=ox+(k+.5)*c;n+=Math.hypot(x-X,y-Y)<R?'7':s[k]}keep.push([r,s]);W.grid[r]=n}
    const b=[X-R,X+R,Y-R,Y+R],m=X*2+Y*2,L=O.objects;let i=L.findIndex(o=>o.box[0]+o.box[1]+o.box[2]+o.box[3]>m);if(i<0)i=L.length;
    L.splice(i,0,{el:'plaza-tree',k:'tree',...T,box:b,src:'m13/plaza/tree.webp',i:99999})}
  function floor(cx,cam){const s=cam.s,x=(CX-cam.x)*s,y=(CY-cam.y)*s;if(x<-420*s||y<-230*s||x>innerWidth+420*s||y>innerHeight+230*s)return;
    if(ok(fl))cx.drawImage(fl,x-380*s,y-195*s,760*s,390*s);
    if(keep){cx.fillStyle='rgba(70,60,45,.235)';cx.beginPath();cx.moveTo(x-18.6*s,y+55.5*s);cx.lineTo(x+83.7*s,y-23.2*s);cx.lineTo(x+139.5*s,y+53.9*s);cx.lineTo(x+128.3*s,y+61.4*s);cx.fill()}}
  const mapFloor=(g,k)=>{if(ok(fl))g.drawImage(fl,(CX-380)*k,(CY-195)*k,760*k,390*k)};
  /* 시간이 되면 새로고침 없이 트리만 사라짐 */
  function tick(objs){if(!keep||on())return;for(const [r,s] of keep)G.grid[r]=s;keep=null;const i=objs.findIndex(o=>o.el==='plaza-tree');if(i>=0)objs.splice(i,1)}
  /* 트리 그림에 가려 안 보이는 자리에는 길·광장 쓰레기를 두지 않음 */
  const noTrash=(x,y)=>{if(!keep)return false;const px=2052+(x-y)*16,py=4+(x+y)*8;return Math.abs(px-CX)<T.w/2+22&&py>T.y&&py<CY+75};
  /* 별 반짝임·전구: x,y = 트리 그림 왼쪽 위(화면), w = 화면 폭, t = 초 */
  const SP=[[-62,-62,34,0],[70,-52,42,.8],[96,34,28,1.6],[-92,30,30,1.2],[4,-22,40,2],[34,84,24,.4]],YL='255,214,90',CO='255,150,130',TE='130,235,230',
    BU=[[331,211,YL],[372,234,TE],[408,217,CO],[424,331,YL],[284,774,YL],[455,772,CO],[255,938,YL],[200,1112,CO],[252,1141,TE],[432,1126,YL]],CY2=2.4;
  function star(cx,X0,Y0,r,al,rot,k){cx.save();cx.translate(X0,Y0);cx.rotate(rot);cx.globalAlpha=al;cx.beginPath();cx.moveTo(r,0);for(let i=1;i<=4;i++){const a=i*Math.PI/2;cx.quadraticCurveTo(0,0,r*Math.cos(a),r*Math.sin(a))}cx.closePath();cx.lineJoin='round';cx.strokeStyle='#E79A1E';cx.lineWidth=5*k;cx.stroke();cx.fillStyle='#FFFDF0';cx.fill();cx.restore()}
  function fx(cx,x,y,w,t,back){const k=w/TW,sx=x+371*k,sy=y+96*k,wv=Math.sin(t/CY2*2*Math.PI);cx.save();
    if(back){const a=.5+.5*wv,r=(150+26*a)*k,g=cx.createRadialGradient(sx,sy,30*k,sx,sy,r);g.addColorStop(0,`rgba(255,226,120,${.75+.2*a})`);g.addColorStop(.55,`rgba(255,226,120,${.3+.18*a})`);g.addColorStop(1,'rgba(255,226,120,0)');cx.fillStyle=g;cx.beginPath();cx.arc(sx,sy,r,0,6.3);cx.fill();
      cx.translate(sx,sy);cx.fillStyle=`rgba(255,240,170,${.25+.45*a})`;for(let i=0;i<10;i++){const q=(i%2?128:148)*k*(.86+.2*a);cx.save();cx.rotate(i*Math.PI/5+Math.PI/10-Math.PI/2);cx.beginPath();cx.moveTo(70*k,-7*k);cx.lineTo(q,0);cx.lineTo(70*k,7*k);cx.fill();cx.restore()}cx.restore();return}
    for(const [dx,dy,r,o] of SP){const q=((t+o)/CY2)%1;if(q>.42)continue;const s=Math.sin(q/.42*Math.PI);star(cx,sx+dx*k,sy+dy*k,r*k*s,Math.min(1,s*1.6),(1-s)*.5,k)}
    BU.forEach(([bx,by,c],i)=>{const a=.5+.5*(i%2?-wv:wv),X0=x+bx*k,Y0=y+by*k,g=cx.createRadialGradient(X0,Y0,6*k,X0,Y0,30*k);g.addColorStop(0,`rgba(${c},${.75*a})`);g.addColorStop(1,`rgba(${c},0)`);cx.fillStyle=g;cx.beginPath();cx.arc(X0,Y0,30*k,0,6.3);cx.fill()});cx.restore()}
  return{init,floor,mapFloor,tick,noTrash,fx,on}})();
