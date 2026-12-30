// 생물을 살아 있게 그리는 엔진. 한 장의 WebGL 판에 모두 그린 뒤 생물마다의 작은 캔버스로 옮김.
// WebGL2가 없거나 그리는 중에 끊기거나 실패하면 곧바로 지금 그림(img)으로 돌아감.
import {KINDS,N,type Kind,type V} from './aquaMoves'
export {KINDS}
const PAD=1.24,T=Math.PI*2                // 움직일 여유
const CAP=[60,60,30,12,0]                 // 느린 단계마다 판 하나(한 화면의 수조 모두)에서 움직이는 수. 나머지는 지금 그림
const AREA=4096*4096                      // 아이폰 캔버스 넓이 한도
export class Alive{
 ph=Math.random()*T;seed=Math.random()*T;t=Math.random()*50;amp=1;go=0;want=0;on=true;acc=0
 own=.88+Math.random()*.24                // 마리마다 조금씩 다른 박자
 next=[1+Math.random()*4,2+Math.random()*5];at=[-9,-9]
 ax=0;ay=0;px=0;kind:Kind;el=document.createElement('canvas');cx!:CanvasRenderingContext2D;born=true
 /** back: 지금 그림으로 되돌릴 때 부름 */
 constructor(public id:string,public size:number,public back:()=>void){this.kind=KINDS[id]}
 nod=(i:number)=>{const p=(this.t-this.at[i])/.9;return p<0||p>1?0:Math.sin(p*Math.PI)*(.75+.25*Math.cos(p*T*2))}
 step(dt:number){this.t+=dt;this.go+=(this.want-this.go)*(1-Math.exp(-dt*3.2));const k=this.kind
  this.ph+=T*dt*this.own*(k.rest+(k.swim-k.rest)*this.go);this.amp=k.calm+(1-k.calm)*this.go
  for(let i=0;i<2;i++)if(this.t>this.next[i]){this.at[i]=this.t;this.next[i]=this.t+3+Math.random()*6}}
}
const VS=`#version 300 es
in vec2 p;in vec2 uv;in float sh;uniform vec4 box;out vec2 v;out float s;void main(){v=uv;s=sh;gl_Position=vec4(box.xy+p*box.zw,0.,1.);}`
const FS=`#version 300 es
precision mediump float;in highp vec2 v;in float s;uniform sampler2D im,lb;uniform float part,cover;out vec4 o;
void main(){if(part>=0.){float l=floor(texture(lb,v).r*255.+.5);bool b=l>99.;if(part<.5?(l>.5&&!b):abs(l-(b?100.:0.)-part)>.5)discard;}
vec4 c=texture(im,v,-.4);if(part<-1.5&&part>-2.5)c*=texture(lb,v).r;o=cover>0.?vec4(.039,.298,.478,1.)*.2*c.a:vec4(c.rgb*s,c.a);}`
type Mesh={id:number,x:V,y:V,out:V,run:((a:Alive,o:V)=>void)[],vb:WebGLBuffer,n:number,vao:WebGLVertexArrayObject}
type Res={q:number,del:()=>void,im:WebGLTexture,lb:WebGLTexture|null,un:WebGLTexture|null,m:Mesh[]}
export class Stage{
 list:Alive[]=[];ok=false;cv=document.createElement('canvas');gl:WebGL2RenderingContext|null
 cost=0;gap=16;level=0;turn=0;private n=0;private lim=4096;private fresh=false;private chk=0;private pr:WebGLProgram|null=null;private bad:Record<string,{n:number,at:number}>={};private fb:WebGLFramebuffer|null=null
 private u:Record<string,WebGLUniformLocation|null>={};private res:Record<string,Res>={}
 constructor(public dpr=Math.min(2,devicePixelRatio||1)){
  const gl=this.gl=this.cv.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:false,depth:false,powerPreference:'low-power'});if(!gl)return
  this.cv.addEventListener('webglcontextlost',()=>this.off());try{this.init(gl)}catch{}if(!this.ok)this.off()}
 private init(gl:WebGL2RenderingContext){
  this.lim=Math.min(4096,gl.getParameter(gl.MAX_TEXTURE_SIZE),gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),...gl.getParameter(gl.MAX_VIEWPORT_DIMS))
  const pr=this.pr=gl.createProgram()!;for(const[t,s]of[[gl.VERTEX_SHADER,VS],[gl.FRAGMENT_SHADER,FS]]as const){const h=gl.createShader(t)!;gl.shaderSource(h,s);gl.compileShader(h);gl.attachShader(pr,h);gl.deleteShader(h)}
  gl.bindAttribLocation(pr,0,'p');gl.bindAttribLocation(pr,1,'uv');gl.bindAttribLocation(pr,2,'sh');gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return
  gl.useProgram(pr);for(const k of['box','part','cover','im','lb'])this.u[k]=gl.getUniformLocation(pr,k)
  gl.uniform1i(this.u.im,0);gl.uniform1i(this.u.lb,1);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);this.ok=true}
 /** 모두 지금 그림으로 돌리고 판을 돌려줌. 다시 켜지 않음 */
 off(){this.ok=false;this.clear();this.free();const gl=this.gl;if(gl&&!gl.isContextLost()){gl.deleteProgram(this.pr);gl.deleteFramebuffer(this.fb);gl.getExtension('WEBGL_lose_context')?.loseContext()}}
 /** 이 생물들만 지금 그림으로 */
 drop(L:Alive[]){this.list=this.list.filter(a=>!L.includes(a));for(const a of L)try{a.back()}catch{}}
 /** 모두 지금 그림으로 (판은 남김) */
 clear(){this.drop(this.list)}
 /** 자리가 찼는지. 한 화면의 수조를 모두 합쳐 셈 */
 full(){const m=CAP[this.level]??0;if(this.list.length>=m)this.sweep();return this.list.length>=m}
 /** 화면에서 빠진 것을 뺌 */
 sweep(){this.list=this.list.filter(a=>a.el.isConnected||(a.el.width=0,false))}
 /** 안 쓰는 종의 그림이 많이 쌓이면 오래된 것부터 버림 */
 trim(max=40){this.sweep();const use=new Set(this.list.map(a=>a.id)),L=Object.keys(this.res).filter(k=>!use.has(k));for(const k of L.slice(0,Math.max(0,Object.keys(this.res).length-max))){this.res[k].del();delete this.res[k]}}
 free(){for(const k in this.res)this.res[k].del();this.res={};this.cv.width=this.cv.height=0}
 private load(id:string,img:HTMLImageElement,px:number):Res{const gl=this.gl!,K=KINDS[id],tx:WebGLTexture[]=[],bf:WebGLBuffer[]=[],va:WebGLVertexArrayObject[]=[],cs:HTMLCanvasElement[]=[],del=()=>{tx.forEach(t=>gl.deleteTexture(t));bf.forEach(b=>gl.deleteBuffer(b));va.forEach(v=>gl.deleteVertexArray(v))},buf=()=>{const b=gl.createBuffer()!;bf.push(b);return b},tex=(f:number)=>{const t=gl.createTexture()!;tx.push(t);gl.bindTexture(gl.TEXTURE_2D,t);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,f);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,f===gl.NEAREST?f:gl.LINEAR);return t}
  try{
  const cx=(n:number)=>{const c=document.createElement('canvas');cs.push(c);c.width=c.height=n;const x=c.getContext('2d',{willReadFrequently:true})!;x.imageSmoothingQuality='high';x.drawImage(img,0,0,n,n);return x}
  const d=cx(N).getImageData(0,0,N,N).data,q=Math.min(N,Math.max(64,Math.ceil(px/64)*64)) // 화면에 나오는 크기만큼만 올려 메모리를 아낌
  // 휴대폰이 오류 없이 빈 그림을 돌려주는 때가 있음: 있어야 할 만큼 있는지 보고, 올라간 것도 작게 줄여 읽어 견줌
  const sum=(a:ArrayLike<number>,st:number,o=0)=>{let n=0;for(let i=o;i<a.length;i+=st)n+=a[i];return n/(a.length/st)/255},need=(ok:boolean)=>{if(!ok)throw new Error('blank')}
  const same=(t:WebGLTexture,M:number,ch:number,want:number)=>{const l=Math.floor(Math.log2(M/16)),w=M>>l,p=new Uint8Array(w*w*4);this.fb??=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,this.fb);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,l);gl.readPixels(0,0,w,w,gl.RGBA,gl.UNSIGNED_BYTE,p);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,null,0);gl.bindFramebuffer(gl.FRAMEBUFFER,null);need(Math.abs(sum(p,4,ch)-want)<want*.12)}
  const all=sum(d,4,3);need(all>.02)
  gl.activeTexture(gl.TEXTURE0);const im=tex(gl.LINEAR_MIPMAP_LINEAR);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,q===N?img:cx(q).canvas);gl.generateMipmap(gl.TEXTURE_2D);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);same(im,q,3,all)
  let lb:WebGLTexture|null=null;const lab=(M:number,b:Uint8Array,f:number)=>{lb=tex(f);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);gl.texImage2D(gl.TEXTURE_2D,0,gl.R8,M,M,0,gl.RED,gl.UNSIGNED_BYTE,b)}
  if(K.cut)lab(N,K.cut(i=>d[i*4+3]),gl.NEAREST)
  if(K.label){const b=new Uint8Array(N*N);for(let y=0;y<N;y++)for(let x=0;x<N;x++)b[y*N+x]=K.label(x+.5,y+.5);lab(N,b,K.soft?gl.LINEAR:gl.NEAREST)}
  let un:WebGLTexture|null=null,ud=d;const load=(c:HTMLCanvasElement|HTMLImageElement)=>{const t=tex(gl.LINEAR_MIPMAP_LINEAR);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.generateMipmap(gl.TEXTURE_2D);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);return t}
  if(K.layers){const u=cx(N),k=document.createElement('canvas').getContext('2d',{willReadFrequently:true})!;cs.push(k.canvas);k.canvas.width=k.canvas.height=N;const path=(c:CanvasRenderingContext2D,p:number[][])=>{c.beginPath();p.forEach(([a,b],i)=>i?c.lineTo(a,b):c.moveTo(a,b))}
   k.fillStyle=k.strokeStyle='#fff';k.lineJoin='round'
   for(const l of K.layers){path(k,l.e);k.closePath();k.fill();if(l.back){k.lineWidth=1.6;k.stroke()}u.globalCompositeOperation='destination-out';path(u,l.e);u.closePath();u.fill();if(!l.back){u.lineWidth=5;u.lineJoin='round';u.stroke()}if(l.wipe){path(u,l.wipe);u.fill()}u.globalCompositeOperation='destination-over'
    if(l.line){path(u,l.line);u.strokeStyle=l.lc??'#050505';u.lineWidth=l.lw??9;u.lineJoin=u.lineCap='round';u.stroke()}for(const[c,p]of[...l.fill??[]].reverse()){path(u,p);u.fillStyle=c;u.fill()}}
   const M=k.getImageData(0,0,N,N).data,b=new Uint8Array(N*N);for(let i=0;i<b.length;i++)b[i]=M[i*4+3];lab(N,b,gl.LINEAR);gl.generateMipmap(gl.TEXTURE_2D);ud=u.getImageData(0,0,N,N).data
   // 도려낼 모양의 넓이만큼 마스크가 있고, 그 자리에 원본이 있고, 나머지 몸도 남아 있는지
   const area=K.layers.reduce((n,l)=>n+Math.abs(l.e.reduce((s,[x,y],i)=>{const[a,b]=l.e[(i+1)%l.e.length];return s+x*b-a*y},0))/2,0)/(N*N),mask=sum(b,1);let arm=0;for(let i=0;i<b.length;i++)if(b[i]>127)arm+=d[i*4+3]
   const body=sum(ud,4,3);need(mask>area*.8&&arm/255/b.length>area*.8&&body>(all-mask)*.8);same(lb!,N,0,mask)
   if(q===N)un=load(u.canvas);else{const c=document.createElement('canvas');cs.push(c);c.width=c.height=q;const x=c.getContext('2d')!;x.imageSmoothingQuality='high';x.drawImage(u.canvas,0,0,q,q);un=load(c)}same(un,q,3,body)}
  // 빈 칸은 그리지 않음: 가볍고, 많이 휠 때 접힌 빈 칸에서 점이 나오지 않음
  const full=(x0:number,y0:number,x1:number,y1:number)=>{for(let b=Math.max(0,Math.floor(y0));b<Math.min(N,y1+1);b++)for(let a=Math.max(0,Math.floor(x0));a<Math.min(N,x1+1);a++)if(e[(b*N+a)*4+3]>10)return true;return false};let e=d
  const m=K.parts.map((part,k)=>{const{box:[x0,y0,x1,y1]=[0,0,N,N],nx=32,ny=32}=part,id=new Map<number,number>(),X:number[]=[],Y:number[]=[],ix:number[]=[];e=part.id===-3?ud:d
   const at=(q:number,j:number)=>{const c=j*(nx+1)+q;let i=id.get(c);if(i===undefined){i=X.length;id.set(c,i);X.push(x0+(x1-x0)*q/nx);Y.push(y0+(y1-y0)*j/ny)}return i}
   for(let j=0;j<ny;j++)for(let q=0;q<nx;q++)if(full(x0+(x1-x0)*q/nx,y0+(y1-y0)*j/ny,x0+(x1-x0)*(q+1)/nx,y0+(y1-y0)*(j+1)/ny)){const a=at(q,j),b=at(q+1,j),c=at(q,j+1),e=at(q+1,j+1);ix.push(a,b,c,b,e,c)}
   const x=new Float32Array(X),y=new Float32Array(Y),out=new Float32Array(X.length*3),uv=new Float32Array(X.length*2);for(let i=0;i<X.length;i++){uv[i*2]=x[i]/N;uv[i*2+1]=y[i]/N}
   const vao=gl.createVertexArray()!;va.push(vao);gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf());gl.bufferData(gl.ARRAY_BUFFER,uv,gl.STATIC_DRAW);gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,2,gl.FLOAT,false,0,0)
   const vb=buf();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,out.byteLength,gl.DYNAMIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,12,0);gl.enableVertexAttribArray(2);gl.vertexAttribPointer(2,1,gl.FLOAT,false,12,8)
   gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buf());gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(ix),gl.STATIC_DRAW);gl.bindVertexArray(null);need(ix.length>0)
   return{id:part.id,x,y,out,run:K.make(k).map(o=>o(x,y)),vb,n:ix.length,vao}})
  if(gl.getError())throw new Error('gl') // 조용히 실패한 것(메모리 모자람 등)
  return{q,del,im,lb,un,m}
  }catch(e){gl.bindVertexArray(null);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.bindFramebuffer(gl.FRAMEBUFFER,null);del();throw e}finally{for(const c of cs)c.width=c.height=0}}
 /** 준비에 한 번 실패한 종: 잠시 뒤 다시 해 봄. 또 실패하면 그 종은 지금 그림으로 둠 */
 again(id:string){return this.ok&&this.bad[id]?.n===1&&!this.res[id]}
 private may(id:string){const b=this.bad[id];return !b||b.n<2&&performance.now()-b.at>400}
 /** 살아 움직이게 할 수 있으면 캔버스를 단 Alive, 아니면 null(지금 그림 그대로) */
 add(id:string,img:HTMLImageElement,size:number,back:()=>void){
  if(!this.ok||!KINDS[id]||!img.naturalWidth||this.full())return null
  const a=new Alive(id,size,back),c=a.el,k=size*PAD;a.px=Math.ceil(k*this.dpr);const x=c.getContext('2d');if(!x)return null;a.cx=x
  // 더 크게 다시 올릴 때는 새것이 다 된 뒤에 옛것을 버림. 실패하면 옛것을 그대로 씀
  const r=this.res[id];if((!r||r.q<Math.min(N,size*this.dpr))&&this.may(id))try{const w=this.load(id,img,size*this.dpr);r?.del();this.res[id]=w}catch{this.bad[id]={n:(this.bad[id]?.n??0)+1,at:performance.now()}}
  if(!this.res[id])return null
  this.fresh=true;c.width=c.height=a.px;c.style.width=c.style.height=k+'px';c.style.margin=(size-k)/2+'px';this.list.push(a);return a}
 /** 판에 자리를 잡음. 기기 한도를 넘어 못 넣은 것은 지금 그림으로 */
 private pack(on:Alive[]){const L=[...on].sort((a,b)=>b.px-a.px),W=Math.min(this.lim,Math.max(L[0]?.px||1,Math.ceil(Math.sqrt(L.reduce((n,a)=>n+a.px*a.px,0))*1.15)));let x=0,y=0,h=0;const top=Math.min(this.lim,Math.floor(AREA/W)),out:Alive[]=[];for(const a of L){if(x+a.px>W){x=0;y+=h;h=0}if(a.px>W||y+a.px>top){out.push(a);continue}a.ax=x;a.ay=y;x+=a.px;h=Math.max(h,a.px)}
  // 판은 커지기만 함: 느린 기기에서 반씩 번갈아 그릴 때 매 장 새로 만들지 않게
  const c=this.cv,gl=this.gl!;let w=Math.max(c.width,W),t=Math.max(c.height,y+h,1);if(w*t>AREA){w=W;t=Math.max(y+h,1)}if(c.width!==w||c.height!==t){c.width=w;c.height=t;this.fresh=true;if(gl.drawingBufferWidth!==w||gl.drawingBufferHeight!==t)throw new Error('size')}
  if(out.length)this.drop(out);return out}
 /** 커진 판을 줄임: 수조를 비우거나 마릿수를 줄일 때 */
 small(){this.cv.width=this.cv.height=1}
 /** 느린 기기: 1 번갈아 그리기 → 2 30마리 → 3 12마리 → 4 모두 지금 그림. 아이폰 저전력 모드(초당 30장)는 느린 것으로 보지 않음 */
 private slow(raw:number){if(raw<.5)this.gap+=(raw*1000-this.gap)*.03;if(++this.n<100)return;if(this.gap>42||this.cost>9){this.level++;this.n=0;this.gap=16;this.cost=0
   if(this.level>3)return this.off();this.list.sort((a,b)=>+b.on-+a.on);this.drop(this.list.slice(CAP[this.level]));this.small()}}
 /** 한 번 그림. raw: 지난 그림부터 실제로 걸린 시간(초) */
 frame(raw:number){if(!this.ok)return;try{this.draw(raw)}catch{this.off()}} // 어디서 실패하든 빈 생물이 남지 않게
 private draw(raw:number){const gl=this.gl!;if(this.list.some(a=>!a.el.isConnected))this.sweep();if(!this.list.some(a=>a.on))return // 보이는 것이 없을 때는 느린지도 재지 않음
  if(gl.isContextLost())return this.off();this.slow(raw);if(!this.ok)return
  const t0=performance.now(),dt=Math.min(.05,raw),half=this.level>0;this.turn^=1
  let on=this.list.filter((a,i)=>{if(!a.on)return false;a.acc+=dt;return !half||a.born||(i&1)===this.turn});if(!on.length)return
  const no=this.pack(on);if(no.length)on=on.filter(a=>!no.includes(a))
  const W=this.cv.width,H=this.cv.height;gl.viewport(0,0,W,H);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)
  for(const a of on){a.step(a.acc);a.acc=0;const r=this.res[a.id]
   gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,r.im);if(r.lb){gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,r.lb)}
   for(const m of r.m){const o=m.out;for(let i=0,j=0;i<m.x.length;i++,j+=3){o[j]=m.x[i];o[j+1]=m.y[i];o[j+2]=1}for(const f of m.run)f(a,o);gl.bindBuffer(gl.ARRAY_BUFFER,m.vb);gl.bufferSubData(gl.ARRAY_BUFFER,0,o)}
   const s=a.px/PAD/N,o=a.px*(1-1/PAD)/2
   for(const c of[1,0]){gl.uniform1f(this.u.cover,c);gl.uniform4f(this.u.box,(a.ax+o)*2/W-1,1-(a.ay+o+c*3*this.dpr)*2/H,s*2/W,-s*2/H)
    for(const m of r.m){if(r.un){gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,m.id===-3?r.un:r.im)}gl.uniform1f(this.u.part,m.id);gl.bindVertexArray(m.vao);gl.drawElements(gl.TRIANGLES,m.n,gl.UNSIGNED_SHORT,0)}}gl.bindVertexArray(null)}
  if(gl.isContextLost())return this.off() // 끊긴 빈 판을 옮기지 않음
  // 조용한 오류: 새로 넣거나 판이 바뀐 장, 그리고 평소에는 1초에 한 번 (물어볼 때마다 그래픽을 기다려야 해서 매 장은 안 함)
  if(this.fresh||(this.chk+=raw)>=1){this.fresh=false;this.chk=0;if(gl.getError())return this.off()}
  for(const a of on){const c=a.cx;a.born=false;c.clearRect(0,0,a.px,a.px);c.drawImage(this.cv,a.ax,a.ay,a.px,a.px,0,0,a.px,a.px)}
  this.cost+=(performance.now()-t0-this.cost)*.05}
}
