// deno-lint-ignore-file
// @ts-nocheck 자동으로 만든 파일 (tools/tm-match/make.py)
// 트리플매치 1:1 대전 서버 (2026-12-26) — Supabase Edge Function 'tm-match'. index.ts는 make.py가 만든 파일이니 직접 고치지 말 것
// 배포: Supabase → Edge Functions → Deploy a new function → Via Editor → 이름 tm-match → index.ts 내용을 그대로 붙여 넣기 → Deploy
//       → 그 함수의 Details에서 'Verify JWT with legacy secret'을 끔 (로그인 확인은 join에서 직접 함). 먼저 docs/supabase_tm.sql 을 실행할 것
// 키는 코드에 없음: SUPABASE_URL · SUPABASE_SERVICE_ROLE_KEY(또는 SUPABASE_SECRET_KEYS)는 Supabase가 자동으로 넣어 주는 값.
// 트리플매치 1:1 대전 규칙 (2026-12-26). 게임(tmBattle.ts)과 대전 서버(tools/tm-match/index.ts, tools/tm-match/make.py가 이 파일을 넣어 만듦)가 똑같이 씀 — 한쪽만 바꾸지 말 것
// 방식: 두 사람이 똑같은 판을 각자 풀고, 휴대폰은 누른 순서를 2.5초마다 모아 보냄. 서버가 같은 규칙으로 다시 해 보고 점수를 정함
// 대표님이 정할 것(지금은 임시값): AWAY 끊긴 뒤 지는 시간, LIMIT 시간, LOCK 쟁반이 찼을 때 벌칙, STAGES 판 크기, 승패 규칙(finish)
const E=(()=>{
// 트리플매치 판 만들기: 웨일스퍼즐 V08.6 규칙·배치·난이도 그대로 (2026-12-26)
/** 타일 종류 자리 68개(원본 퍼즐과 같은 수). 실제 생물은 tmSpecies.ts 가 단계마다 붙임 */
const kinds=Array.from({length:68},(_,i)=>'k'+i);
function rng(seed){return ()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}}
function shuffle(a,r=Math.random){a=[...a];for(let i=a.length-1;i>0;i--){let j=Math.floor(r()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
// Half-grid pitch includes a 2% same-layer gutter. Match the rendered rectangles exactly.
function covers(u,t){return u.z>t.z&&Math.abs(u.x-t.x)*0.51<1&&Math.abs(u.y-t.y)*0.5661<1.11}
function blocked(t,tiles){return tiles.some(u=>covers(u,t))}
function order(tiles,r=Math.random){let a=[...tiles],out=[];while(a.length){let avail=a.filter(t=>!blocked(t,a));if(!avail.length)throw Error('invalid board');let t=avail[Math.floor(r()*avail.length)];out.push(t);a=a.filter(u=>u.id!==t.id)}return out}
function balancedGroups(pool,groups,weave,r){const out=[],counts=Object.fromEntries(pool.map(k=>[k,0]));while(out.length<groups){const recent=out.slice(-Math.max(1,Math.min(weave-1,pool.length-1)));let choices=pool.filter(k=>!recent.includes(k));if(!choices.length)choices=pool;const min=Math.min(...choices.map(k=>counts[k]));choices=choices.filter(k=>counts[k]===min);const k=choices[Math.floor(r()*choices.length)];counts[k]++;out.push(k)}return out}
function buildClassic(stage,testTiles=false){let r=rng(stage*92821+17), easy=stage<=10, difficulty=easy?Math.min(2,Math.floor((stage-1)/4)):((stage%5===1||stage%5===3)?1:stage%5===0?3:2), width=easy?Math.min(6,3+Math.floor((stage-1)/3)):6+difficulty, height=easy?3+Math.floor((stage-1)/4):4+Math.min(3,difficulty),layers=easy?(stage===1?1:2):2+(difficulty===3?2:1), tiles=[];
for(let z=0;z<layers;z++){let offset=z%2;for(let y=0;y<height-(offset?1:0);y++)for(let x=0;x<width-(offset?1:0);x++){let xx=2*x+offset+(9-width), yy=2*y+offset+(7-height);if(xx>16||yy>12)continue;if(stage>2&&z===0&&((stage%3===0&&x===0&&y===0)||(stage%3===1&&x===width-1&&y===0)))continue;if(z>0&&r()<.23)continue;tiles.push({id:tiles.length,x:xx,y:yy,z,k:''})}}
while(tiles.length%3)tiles.pop();let o=order(tiles,r), pool=kinds.length>12&&!easy?shuffle(kinds.slice(0,Math.min(kinds.length,12+Math.max(1,stage-10))),r).slice(0,Math.min(18,10+Math.floor((stage-10)/3))):kinds.slice(0,easy?Math.min(8,3+Math.floor(stage/2)):6+difficulty*2);if(testTiles&&kinds.length>12){pool=shuffle(kinds,r).slice(0,Math.min(8,Math.floor(o.length/3)));if(!pool.some(k=>kinds.indexOf(k)>=12))pool[0]=kinds[12]}const groupKinds=balancedGroups(pool,o.length/3,1,r);for(let i=0;i<o.length;i+=3){let k=groupKinds[i/3];o.slice(i,i+3).forEach(t=>t.k=k)}return {tiles,solution:o.map(t=>t.id),type:stage<=10?'normal':stage%13===0?'time':stage%17===0?'discovery':stage%19===0?'pearl':'normal'} }

const SHAPES=['diamond','ring','cross','butterfly','hourglass','stairs','islands','wave'];
function shapeMask(shape,x,y,w,h){
 const u=Math.abs(x-(w-1)/2)/((w-1)/2),v=Math.abs(y-(h-1)/2)/((h-1)/2),sx=(x-(w-1)/2)/((w-1)/2),sy=(y-(h-1)/2)/((h-1)/2);
 switch(shape){
 case 'diamond':return u+v<=1.15;
 case 'ring':return !(u<.46&&v<.48)&&u+v<=1.75;
 case 'cross':return u<=.38||v<=.34;
 case 'butterfly':return (u>=.24&&v<=.94-.46*u)||u<=.24&&v<=.36;
 case 'hourglass':return u<=.28+.75*v;
 case 'stairs':return Math.abs(sx-sy)<=.85;
 case 'islands':return (u>=.25&&v<=.84)||(u<=.25&&v<=.17);
 case 'wave':return Math.abs(sy-.46*Math.sin(sx*Math.PI))<=.53;
 default:return true
 }
}
function difficultyFor(stage){
 if(stage<=3)return 0;
 const rhythm=[1,1,0,2,1,2,0,2,1,3,0];
 return Math.min(stage<=10?1:stage<=20?2:3,rhythm[(stage-1)%rhythm.length]);
}
function stageSpec(stage){
 const shape=SHAPES[(stage-4+SHAPES.length)%SHAPES.length],early=stage<=10;
 const band=early?0:stage<=20?1:stage<=40?2:3;
 const level=difficultyFor(stage);
 return {shape,band,rhythm:level,level,w:early?7:9,h:early?5:7,
  layers:[2,early?2:3,3,4][level],
  target:[[24,33,39,45],[42,60,84,105],[51,72,99,126],[60,84,111,147]][band][level],
  weave:[1,2,3,3][level]}
}
function attackSpec(stage){const n=Math.max(1,Math.floor(stage/10)),level=Math.min(3,n),w=n===1?7:9,h=n<=2?5:7;return {shape:'classic',band:Math.min(3,n-1),rhythm:level,level,w,h,layers:Math.min(4,n+1),target:[42,63,84,105,120,135,147][Math.min(6,n-1)],weave:Math.min(3,n+1)}}
function buildLegacy(stage,testTiles=false,allTiles=false,attack=false){
 if(stage<=3){const b=buildClassic(stage,testTiles);b.shape='classic';b.weave=1;b.difficulty=0;return b}
 const spec=attack?attackSpec(stage):stageSpec(stage),r=rng(stage*92821+1703),tiles=[],{w,h,shape}=spec,ox=9-w,oy=7-h;
 let base=[];
 for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(shapeMask(shape,x,y,w,h))base.push({x:2*x+ox,y:2*y+oy,z:0,k:''});
 const add=t=>tiles.push({...t,id:tiles.length});
 base.forEach(add);
 for(let z=1;z<spec.layers&&tiles.length<spec.target;z++){
  const offset=z*.5,prior=tiles.filter(t=>t.z===z-1),candidates=[];
  for(let y=0;y<h-1;y++)for(let x=0;x<w-1;x++){
   const xx=2*x+ox+offset,yy=2*y+oy+offset;
   const support=prior.filter(t=>Math.abs(t.x-xx)<2&&Math.abs(t.y-yy)<2).length;
   if(support<1)continue;
   const nx=x+offset*.5,ny=y+offset*.5;
   if(!shapeMask(shape,nx,ny,w,h))continue;
   // Vary top layers: central clusters, split clusters, or scattered cover.
   const u=Math.abs(nx-(w-1)/2),v=Math.abs(ny-(h-1)/2);
   const bias=spec.rhythm===0?-(u+v)*.16:spec.rhythm===1?u*.15-v*.07:0;
   candidates.push({x:xx,y:yy,z,k:'',rank:r()+bias});
  }
  candidates.sort((a,b)=>b.rank-a.rank);
  const remaining=spec.target-tiles.length,remainingLayers=spec.layers-z;
  const take=Math.min(candidates.length,Math.max(3,Math.ceil(remaining/remainingLayers)));
  candidates.slice(0,take).forEach(({rank,...t})=>add(t));
 }
 // Remove at most two topmost tiles, preserving every tile's support.
 while(tiles.length%3){let top=tiles.reduce((a,t)=>t.z>a.z?t:a,tiles[0]);tiles.splice(tiles.indexOf(top),1)}
 tiles.forEach((t,i)=>t.id=i);
 const o=order(tiles,r),available=testTiles?kinds:kinds.length>12?kinds.slice(0,Math.min(kinds.length,12+Math.max(0,stage-10))):kinds;
 const desired=stage<=10?Math.min(8,4+Math.floor(stage/3)+spec.level):Math.min(18,6+spec.band*2+[0,2,4,6][spec.level]);
 const pool=shuffle(available,r).slice(0,Math.min(allTiles?available.length:desired,Math.floor(o.length/3))),groups=Math.floor(o.length/3),seq=[];if(testTiles&&kinds.length>12&&!pool.some(k=>kinds.indexOf(k)>=12))pool[0]=kinds[12];
 // Use each selected icon at least once, then fill the remaining triples.
 const groupKinds=balancedGroups(pool,groups,spec.weave,r);
 for(let i=0;i<groups;){const n=Math.min(spec.weave,groups-i),batch=groupKinds.slice(i,i+n);for(let j=0;j<3;j++)seq.push(...(spec.level===3&&j>0?shuffle(batch,r):batch));i+=n}
 o.forEach((t,i)=>t.k=seq[i]);
 return {tiles,solution:o.map(t=>t.id),shape,weave:spec.weave,difficulty:spec.level,type:stage<=10?'normal':stage%13===0?'time':stage%17===0?'discovery':stage%19===0?'pearl':'normal'}
}



// V08.6: 32 geometric layout profiles, with deterministic orientation and tier shifts.
const V086_SHAPES=['diagonal','parallel','zigzag','stairs','wave','double-wave','diamond','ring','cross','butterfly','hourglass','islands','triangle','inverted-triangle','chevron','double-chevron','heart','crescent','arch','spiral','checker','fork','comb','ladder','bridge','bow','kite','trident','fish','fan','petals','scattered'];
function v086Profile(stage){
 const i=stage-4,cycle=Math.floor(i/32),kind=V086_SHAPES[((i%32)*13+cycle*7)%32];
 return {kind,turn:(cycle+Math.floor(i/8))%4,mirror:(Math.floor(i/4)+cycle)%2,shift:((i*7+cycle*3)%8),seed:stage};
}
function v086Score(p,x,y,w,h,z=0){
 let a=2*x/(w-1)-1,b=2*y/(h-1)-1;if(p.mirror)a=-a;
 for(let j=0;j<p.turn;j++)[a,b]=[-b,a];
 const u=Math.abs(a),v=Math.abs(b),d=Math.hypot(a,b),theta=Math.atan2(b,a);let q;
 switch(p.kind){
 case 'diagonal':q=1-Math.abs(a-b);break;
 case 'parallel':q=1-Math.min(Math.abs(a-b-.65),Math.abs(a-b+.65));break;
 case 'zigzag':q=1-Math.abs(b-(2/Math.PI)*Math.asin(Math.sin(a*Math.PI*1.5))*.65);break;
 case 'stairs':q=1-Math.abs(b-Math.round(a*2)/2);break;
 case 'wave':q=1-Math.abs(b-.64*Math.sin(a*Math.PI));break;
 case 'double-wave':q=1-Math.min(Math.abs(b-.55*Math.sin(a*Math.PI)-.45),Math.abs(b-.55*Math.sin(a*Math.PI)+.45));break;
 case 'diamond':q=1-u-v;break;
 case 'ring':q=1-Math.abs(d-.77)*2;break;
 case 'cross':q=1-Math.min(u,v)*2;break;
 case 'butterfly':q=1-Math.min(Math.abs(b-a),Math.abs(b+a))-.25*(1-u);break;
 case 'hourglass':q=.35+.75*v-u;break;
 case 'islands':q=1-Math.min(Math.hypot(a-.65,b-.55),Math.hypot(a+.65,b+.55),Math.hypot(a-.65,b+.55),Math.hypot(a+.65,b-.55));break;
 case 'triangle':q=.6-.6*b-u;break;
 case 'inverted-triangle':q=.6+.6*b-u;break;
 case 'chevron':q=1-Math.abs(b-.85*u+.4);break;
 case 'double-chevron':q=1-Math.min(Math.abs(b-.7*u+.75),Math.abs(b-.7*u-.2));break;
 case 'heart':q=1-Math.min(Math.hypot(a-.42,b+.3),Math.hypot(a+.42,b+.3),Math.abs(a)+Math.abs(b-.35)*.8);break;
 case 'crescent':q=1-Math.abs(Math.hypot(a+.26,b)-.83)-.35*a;break;
 case 'arch':q=1-Math.abs(d-.76)-Math.max(0,b)*.8;break;
 case 'spiral':q=1-Math.abs(Math.sin(theta-d*5))*0.85-.12*d;break;
 case 'checker':q=.5+.5*Math.cos(a*Math.PI*2)*Math.cos(b*Math.PI*2);break;
 case 'fork':q=1-Math.min(u,Math.abs(u-.65)+Math.max(0,b))-.15*v;break;
 case 'comb':q=1-Math.min(Math.abs(b-.65),Math.abs(Math.sin(a*Math.PI*2))*.65);break;
 case 'ladder':q=1-Math.min(Math.abs(u-.65),Math.abs(Math.sin(b*Math.PI*2))*.7);break;
 case 'bridge':q=1-Math.min(Math.abs(v-.6),u+.15);break;
 case 'bow':q=1-Math.abs(v-.7*u)-.12*u;break;
 case 'kite':q=1-u*.9-Math.abs(b+.2)*.8;break;
 case 'trident':q=1-Math.min(u,Math.abs(u-.65)+Math.max(0,b+.2),Math.abs(b-.65));break;
 case 'fish':q=1-Math.min(Math.hypot((a+.25)*.8,b*1.3),Math.abs(v-(a-.35)*.9)+Math.max(0,.35-a));break;
 case 'fan':q=1-Math.min(Math.abs(a),Math.abs(a-b*.8),Math.abs(a+b*.8))-.28*Math.max(0,-b);break;
 case 'petals':q=1-Math.abs(d-(.55+.25*Math.cos(theta*4)));break;
 default:q=.5+.45*Math.sin(a*12+b*7+p.seed)*Math.cos(b*9-a*5);
 }
 // Slight tier-specific bias: supports layered contours rather than identical stacked squares.
 return q+.065*z*(a*Math.cos(p.shift*Math.PI/4)+b*Math.sin(p.shift*Math.PI/4));
}
function v086Offset(p,z){const dirs=[[1,1],[-1,1],[1,-1],[-1,-1],[1,0],[-1,0],[0,1],[0,-1]];const [dx,dy]=dirs[p.shift];return [dx*z*.5,dy*z*.5]}

const SALTS='0000100110qkgd242eca47397hqa72b6c1104175i4c318cg2gi02377pxs9eyh3ufx52arpmmk7bienod48yh9nftahd2204dol6m8yzkj1j98j9aqcwnuf74jm41css2fn5l51ao67fa210madd886asyg9qct21j3m9bjbc20oo6vd1r321av2y1tjxhkur48ts747xk9bglr4d07ce7g0q5s34x34xz109394t9x5sq9ueb4jl0dwrhu45a18ok2jv1ff30b27ak0nfe69ik1rq12m4c6929kx6h8j4709cj6tjee474nxfj1fai2edez361b1889ci5w006776cd37f2249s0seh3yeewv8cx77hl6pxk1d8k4ai69zc5m568u84v34pv9642r9vrnm405qzny2khg52eqxk21ck12i10f3jhm401s1w2r531046785b6b08qhcy3g75471ptr52i5e3jfs8ged1a4d75l80b8q4x47115ewj1d44c11qq75c9d6yc1iia2ai6hk3ja4t729eiosgir5b9s2824jb54o3dahii2farcv8xncor20yvidb1beksrvv02y05vvssb0c4j4f8yyfxe0hnpq91efk90sd213a8rg8qk4634i05373y4bqs5guet030jg8jf4yt9n9if0vqot2ofga2qi2ieq6tlx5ds8ids8713f09bcbjr5b15aw1oj7frm0ebwae7bt613b8cfv25ga5kpxn08k03r38axa7x525tfh6vcvfga162bypvk7xa57l158f9dk1a88nge3ezkug97a5qlf2lm8fjwcb0ohjnbul06k8icx52ticuoq0q6xg2ubm7xep9t3mjjq4k44q4h751n355ce0633qo1pmx1tk7hk5ept54ijs3rh4057i0a97let92uf2i6xzl816ld8csa278vdtd0s82afowhn20bo9ws8c463ei9fc1k2d1i5id76w';function SALT(s,attack){if(attack||s<=3)return 0;return parseInt(SALTS[s-1]||'0',36)||0}
function stageSpecNew(stage,attack=false){
 const r=rng(stage*71237+981+SALT(stage,attack)*104729),large=!attack&&stage>20&&stage%20===5;
 const band=stage<=10?0:stage<=100?1:stage<=300?2:3;
 const level=large?Math.floor(r()*2):difficultyFor(stage);
 const q=r(),range=large?[63,90]:attack?[24,Math.min(60,30+6*band)]:q<.421?[18,30]:q<.79?[33,42]:[45,60];
 const target=range[0]+3*Math.floor(r()*((range[1]-range[0])/3+1));
 return {large,level,target,band,shape:SHAPES[(stage-4)%SHAPES.length],layers:large?2:level===0?2:level===1?3:4,weave:large?1:Math.min(3,level+1)};
}
function buildV085Fallback(stage,testTiles=false,allTiles=false,attack=false){
 if(allTiles||stage<=3)return buildLegacy(stage,testTiles,allTiles,attack);
 const spec=stageSpecNew(stage,attack),r=rng(stage*92821+1703+SALT(stage,attack)*7919),tiles=[],rocks=[];
 const w=spec.large?9:spec.target<=30?5:7,h=spec.large?7:spec.target<=30?4:5,ox=9-w,oy=7-h;
 const positions=[];for(let y=0;y<h;y++)for(let x=0;x<w;x++)positions.push({x:2*x+ox,y:2*y+oy,z:0,k:'',rank:(shapeMask(spec.shape,x,y,w,h)?2:0)+r()});
 positions.sort((a,b)=>b.rank-a.rank);
 // V08.6: no rock obstacles.
 const baseN=Math.min(positions.length,Math.max(Math.ceil(spec.target/spec.layers),Math.ceil(spec.target*(spec.large?.65:spec.level<=1?.55:.38))));
 const add=({rank,...p})=>tiles.push({...p,id:tiles.length});
 positions.slice(0,baseN).forEach(add);
 // Each successive layer shifts both axes by a quarter tile; identical coordinates are impossible across layers.
 const stairCandidates=z=>{const offset=z*.5,prev=tiles.filter(t=>t.z===z-1),out=[];for(let y=0;y<h;y++)for(let x=0;x<w;x++){const p={x:2*x+ox+offset,y:2*y+oy+offset,z,k:''};if(p.x>16||p.y>12)continue;if(!tiles.some(t=>t.z===z&&t.x===p.x&&t.y===p.y)&&prev.some(t=>covers(p,t)))out.push({...p,rank:(shapeMask(spec.shape,x+offset/2,y+offset/2,w,h)?2:0)+r()})}return out.sort((a,b)=>b.rank-a.rank)};
 for(let z=1;z<spec.layers&&tiles.length<spec.target;z++){const n=Math.ceil((spec.target-tiles.length)/(spec.layers-z));stairCandidates(z).slice(0,n).forEach(add)}
 // Expand base first only if support runs short; retain target tile count.
 for(const p of positions){if(tiles.length>=spec.target)break;if(!tiles.some(t=>t.z===0&&t.x===p.x&&t.y===p.y))add(p)}
 for(let z=1;z<spec.layers&&tiles.length<spec.target;z++)stairCandidates(z).slice(0,spec.target-tiles.length).forEach(add);
 if(tiles.length!==spec.target)throw Error('target size');
 const o=order(tiles,r),available=testTiles?kinds:kinds.slice(0,Math.min(kinds.length,12+Math.max(0,stage-10))),groups=o.length/3;
 const desired=stage<=10?Math.max(4,4+spec.level*2+spec.band):spec.large?Math.max(10,Math.ceil(groups*.75)):Math.max(8,Math.ceil(groups*.9));
 const pool=shuffle(available,r).slice(0,Math.min(groups,desired));
 const groupKinds=balancedGroups(pool,groups,spec.weave,r);
 const seq=[];for(let i=0;i<groups;){const n=Math.min(spec.weave,groups-i),batch=groupKinds.slice(i,i+n);for(let j=0;j<3;j++)seq.push(...(spec.level===3&&j>0?shuffle(batch,r):batch));i+=n}
 o.forEach((t,i)=>t.k=seq[i]);
 // V08.6 provisional special rules: fixed mystery species, heart triple, ice after three matches.
 if(!attack&&!spec.large&&stage%10!==0){
  if(stage>=31&&stage%17===0){const target=groupKinds[groupKinds.length-1];let n=0;for(const t of o)if(t.k===target&&n<3){t.k='heart_bonus';n++}}
  if(stage>=51&&stage%3===0){const t=o.find((t,i)=>i>=3&&t.k!=='heart_bonus');if(t)t.special='mystery'}
  if(stage>=101&&stage%4===1){const held={};let mc=0;for(const t of o){if(mc>=3&&!t.special&&t.k!=='heart_bonus'){t.special='ice';t.unlockCount=3;break}held[t.k]=(held[t.k]||0)+1;if(held[t.k]===3){held[t.k]=0;mc++}}}
 }
 const type=stage%10===0?'attack':stage%100===17||stage%100===34||stage%100===47||stage%100===57||stage%100===67||stage%100===77||stage%100===87?'discovery':stage%100===19||stage%100===39||stage%100===59||stage%100===79||stage%100===99?'pearl':'normal';
 return {tiles,rocks,solution:o.map(t=>t.id),shape:spec.shape,weave:spec.weave,difficulty:spec.level,large:spec.large,type};
}
function buildV086Layout(stage,testTiles=false,allTiles=false,attack=false){
 if(allTiles||stage<=3)return buildLegacy(stage,testTiles,allTiles,attack);
 const spec=stageSpecNew(stage,attack),profile=v086Profile(stage),r=rng(stage*92821+1703+SALT(stage,attack)*7919),tiles=[],rocks=[];
 const w=spec.large?9:spec.target<=30?5:7,h=spec.large?7:spec.target<=30?4:5,ox=9-w,oy=7-h;
 const positions=[];for(let y=0;y<h;y++)for(let x=0;x<w;x++)positions.push({x:2*x+ox,y:2*y+oy,z:0,k:'',rank:3*v086Score(profile,x,y,w,h)+r()*.28});
 positions.sort((a,b)=>b.rank-a.rank);
 // V08.6: no rock obstacles.
 const baseN=Math.min(positions.length,Math.max(Math.ceil(spec.target/spec.layers),Math.ceil(spec.target*(spec.large?.65:spec.level<=1?.55:.38))));
 const add=({rank,...p})=>tiles.push({...p,id:tiles.length});
 positions.slice(0,baseN).forEach(add);
 // Each successive layer shifts both axes by a quarter tile; identical coordinates are impossible across layers.
 const stairCandidates=z=>{const [dx,dy]=v086Offset(profile,z),prev=tiles.filter(t=>t.z===z-1),out=[];for(let y=0;y<h;y++)for(let x=0;x<w;x++){const p={x:2*x+ox+dx,y:2*y+oy+dy,z,k:''};if(p.x<0||p.y<0||p.x>16||p.y>12)continue;if(!tiles.some(t=>t.z===z&&t.x===p.x&&t.y===p.y)&&prev.some(t=>covers(p,t)))out.push({...p,rank:3*v086Score(profile,x+dx/2,y+dy/2,w,h,z)+r()*.28})}return out.sort((a,b)=>b.rank-a.rank)};
 for(let z=1;z<spec.layers&&tiles.length<spec.target;z++){const n=Math.ceil((spec.target-tiles.length)/(spec.layers-z));stairCandidates(z).slice(0,n).forEach(add)}
 // Expand base first only if support runs short; retain target tile count.
 for(const p of positions){if(tiles.length>=spec.target)break;if(!tiles.some(t=>t.z===0&&t.x===p.x&&t.y===p.y))add(p)}
 for(let z=1;z<spec.layers&&tiles.length<spec.target;z++)stairCandidates(z).slice(0,spec.target-tiles.length).forEach(add);
 if(tiles.length!==spec.target)throw Error('target size');
 const o=order(tiles,r),available=testTiles?kinds:kinds.slice(0,Math.min(kinds.length,12+Math.max(0,stage-10))),groups=o.length/3;
 const desired=stage<=10?Math.max(4,4+spec.level*2+spec.band):spec.large?Math.max(10,Math.ceil(groups*.75)):Math.max(8,Math.ceil(groups*.9));
 const pool=shuffle(available,r).slice(0,Math.min(groups,desired));
 const groupKinds=balancedGroups(pool,groups,spec.weave,r);
 const seq=[];for(let i=0;i<groups;){const n=Math.min(spec.weave,groups-i),batch=groupKinds.slice(i,i+n);for(let j=0;j<3;j++)seq.push(...(spec.level===3&&j>0?shuffle(batch,r):batch));i+=n}
 o.forEach((t,i)=>t.k=seq[i]);
 // V08.6 provisional special rules: fixed mystery species, heart triple, ice after three matches.
 if(!attack&&!spec.large&&stage%10!==0){
  if(stage>=31&&stage%17===0){const target=groupKinds[groupKinds.length-1];let n=0;for(const t of o)if(t.k===target&&n<3){t.k='heart_bonus';n++}}
  if(stage>=51&&stage%3===0){const t=o.find((t,i)=>i>=3&&t.k!=='heart_bonus');if(t)t.special='mystery'}
  if(stage>=101&&stage%4===1){const held={};let mc=0;for(const t of o){if(mc>=3&&!t.special&&t.k!=='heart_bonus'){t.special='ice';t.unlockCount=3;break}held[t.k]=(held[t.k]||0)+1;if(held[t.k]===3){held[t.k]=0;mc++}}}
 }
 const type=stage%10===0?'attack':stage%100===17||stage%100===34||stage%100===47||stage%100===57||stage%100===67||stage%100===77||stage%100===87?'discovery':stage%100===19||stage%100===39||stage%100===59||stage%100===79||stage%100===99?'pearl':'normal';
 return {tiles,rocks,solution:o.map(t=>t.id),shape:profile.kind,weave:spec.weave,difficulty:spec.level,large:spec.large,type};
}
function build(stage,testTiles=false,allTiles=false,attack=false){
 if(stage<=3||allTiles)return buildV085Fallback(stage,testTiles,allTiles,attack);
 try{return buildV086Layout(stage,testTiles,allTiles,attack)}catch(err){if(err.message!=='target size')throw err;return buildV085Fallback(stage,testTiles,allTiles,attack)}
}
function specialLocked(t,board,matchKinds={},matchCount=0){
 if(t.special==='ice')return t.unlockCount!=null?matchCount<t.unlockCount:!(matchKinds[t.unlockKind]>0);
 if(t.special==='weed')return t.deps.some(id=>board.some(u=>u.id===id));
 if(t.special==='clam')return matchCount%2!==t.parity;
 return false;
}
function legal(t,board,matchKinds={},matchCount=0){return !blocked(t,board)&&!specialLocked(t,board,matchKinds,matchCount)}
function simulate(b){let board=b.tiles.map(t=>({...t})),held={},mc=0,matched={},max=0;for(const id of b.solution){const t=board.find(x=>x.id===id);if(!t||(!kinds.includes(t.k)&&t.k!=='heart_bonus')||!legal(t,board,matched,mc))return {ok:false,id};board=board.filter(x=>x.id!==id);held[t.k]=(held[t.k]||0)+1;max=Math.max(max,Object.values(held).reduce((a,v)=>a+v,0));if(held[t.k]===3){held[t.k]=0;matched[t.k]=(matched[t.k]||0)+1;mc++}if(Object.values(held).reduce((a,v)=>a+v,0)>=7)return {ok:false,id}}return {ok:!board.length&&!Object.values(held).some(Boolean),max,mc}}

function counts(a){let c={};a.forEach(t=>c[t.k]=(c[t.k]||0)+1);return c}
function repair(board,tray,reserve,r=Math.random){let o=order(board,r),c=counts(board), held=counts([...tray,...reserve]), seq=[];for(let k in held){let n=(3-held[k]%3)%3;if((c[k]||0)<n)return false;for(let i=0;i<n;i++)seq.push(k);c[k]-=n}let groups=[];for(let k in c){if(c[k]%3)return false;for(let i=0;i<c[k];i+=3)groups.push(k)}for(let k of shuffle(groups,r))seq.push(k,k,k);if(seq.length!==o.length)return false;o.forEach((t,i)=>t.k=seq[i]);return true}
// Only claim a forced dead-end if no currently reachable match fits the free slots.
// A tile is reachable within n picks when its transitive blockers plus itself fit n.
function immediateMatchPossible(board,tray,reserve){let budget=8000,limited=false;let free=7-tray.length;if(free<=0)return false;let held=counts([...tray,...reserve]);let by={};for(let t of board)(by[t.k]??=[]).push(t);const deps=new Map();function ancestors(t){if(deps.has(t.id))return deps.get(t.id);let s=new Set([t.id]);for(let u of board)if(covers(u,t))for(let id of ancestors(u))s.add(id);deps.set(t.id,s);return s}for(let k in by){let n=3-(held[k]||0)%3;if(n>free)continue;let a=by[k];function visit(i,left,s){if(--budget<0){limited=true;return true}if(s.size>free)return false;if(!left)return true;for(let j=i;j<=a.length-left;j++){if(limited)return true;let u=new Set([...s,...ancestors(a[j])]);if(visit(j+1,left-1,u))return true}return false}if(visit(0,n,new Set()))return true}return false}
const api={profile:v086Profile,score:v086Score,kinds,rng,shuffle,covers,blocked,order,build,repair,counts,immediateMatchPossible,difficultyFor,specialLocked,legal,simulate,stageSpecNew};
return api
})()
export const CD=5000,LIMIT=120000,LOCK=2000,GRACE=1500,SYNC=2500,TRAY=7,PACE=250,LATE=4000,HOLD=5000,AWAY=15000,WAIT=180000
/** 2026-12-27 사용자: 둘 다 '준비'를 누르고(ok) 두 휴대폰이 경기 화면과 판 그림을 다 받은 뒤(ld) 시작 시각을 정함. LEAD = 그 소식이 두 휴대폰에 닿을 여유(3부터 함께 보게), LOAD = 이 안에 못 열면 준비를 풂.
 *  옛 화면(rd 없음)은 준비 버튼이 없으므로 들어오면 준비된 것으로 봄 → 방에 갇히지 않음 */
export const LEAD=2000,LOAD=20000
/** 2026-12-28 2차 감사: START 순간에 이 시간 넘게 소식이 없었으면 START 전에 끊긴 사람. 화면은 카운트다운 중 1.5초마다, START 0.9초 전까지 물으므로 보통은 2.4초 안 */
const GONE=4000
/** 쓰는 판: 얼음·물음표 없음, 54~60장, 자동 풀이 성공률 88% 이상 (tools/triple/sim 참고) */
export const STAGES=[76,86,97,106,107,163,188,232,247,298,311,316,383,398,427,451,455,511,518,524,547,586,608,614,632,635,691,694,724,743,779,823,839,859,863,887,892,896,902,931,944,947,958,974]
export const boardOf=seed=>E.build(STAGES[seed%STAGES.length]).tiles
export const side=()=>({n:0,tray:[],gone:[],triples:0,fulls:0,until:0,done:false})
/** 한 사람이 타일 하나를 누름. 'ok' 담음 · 'match' 3개 모음 · 'full' 쟁반이 차서 모두 판으로 돌아감 · 'wait' 벌칙 중 · 'bad' 못 누름 */
export function tapTile(b,s,id,now,slack=0){
 if(s.done)return 'bad'
 if(now<s.until-slack)return 'wait'
 const off=new Set([...s.tray,...s.gone]),t=b.find(u=>u.id===id)
 if(!t||off.has(id)||b.some(u=>!off.has(u.id)&&E.covers(u,t)))return 'bad'
 s.tray.push(id);s.n++
 const same=s.tray.filter(i=>b.find(u=>u.id===i).k===t.k)
 if(same.length===3){s.tray=s.tray.filter(i=>!same.includes(i));s.gone.push(...same);s.triples++;if(s.gone.length===b.length)s.done=true;return 'match'}
 if(s.tray.length>=TRAY){s.tray=[];s.fulls++;s.until=now+LOCK;return 'full'}
 return 'ok'
}
export function newRoom(code,seed){return {code,seed,players:[],begin:0,end:0,first:'expired'}}
function finish(r,out,now){if(r.done)return;r.done=true;r.doneAt=now;const [a,b]=r.players.map(p=>p.s.triples);r.out=out!==undefined?out:a===b?r.first:a>b?0:1}
// quit = 상대가 나가거나 끊겨서 끝난 경기. 이때 이긴 사람은 한 묶음 이상 맞췄어야 진주를 받음(docs/supabase_tm.sql tm_battle_pay)
function departures(r,now){const on=r.players.map(p=>!p.departed);if(!on[0]||!on[1]){if(!r.done){r.quit=true;r.quitAt=now}finish(r,on[0]?0:on[1]?1:'expired',now)}}
/** START 뒤 처음 온 말에서 딱 한 번(on): START 전에 끊긴 사람이 있는데 물리는 시간대에 아무도 묻지 않아 그냥 지나간 것이면 그때 물림.
 *  한 번 지나가면 다시 물리지 않으므로, START 뒤에 끊거나 나가서 지는 경기를 무르는 길은 없음 */
function opened(r,now){
 if(!r.begin||now<r.begin||r.on||r.done)return
 r.on=1
 if(r.players.every(p=>p.rd&&!p.departed)&&r.players.some(p=>r.begin-Math.max(p.seen,r.begin-CD-LEAD)>GONE)){undo(r,now);r.late=now}
}
export function expire(r,now){
 if(r.done)return
 opened(r,now)
 // 2026-12-28 2차 감사: START 전에는 끊겨도 지지 않음(끊김은 START부터 셈). 새 화면끼리는 시작 시각을 정한 뒤 CD(5초) 동안 소식이 없는 사람이 있으면 시작을 물리고(자리는 그대로) 다시 준비 — 화면이 START 0.9초 전부터는 묻지 않으므로 그 전에 알게
 if(r.begin&&now<r.begin){if(early(r,now)&&r.players.some(p=>now-Math.max(p.seen,r.begin-CD-LEAD)>CD)){undo(r,now);r.late=now}return}
 // 경기 시간이 끝난 뒤에는 끊김을 보지 않고 묶음 수로만 정함(2차 감사): 둘 다 자리를 비웠을 때 먼저 돌아온 사람이 이기지 않게.
 // 시간 안에 15초를 넘겼어도 확인이 종료 뒤면 묶음 수 = 남은 사람이 시간 안에 있었다면 2.5초마다 물으므로 그때 이미 나감 승리로 끝났음
 if(r.begin&&now>=r.end){if(now>=r.end+GRACE)finish(r,undefined,now);return}
 const absent=r.players.filter(p=>!p.departed&&now-Math.max(p.seen,r.begin)>(r.begin?AWAY:WAIT))   // 기다릴 때는 카톡으로 초대하러 나가도 자리를 남겨 둠
 if(absent.length){if(r.begin){for(const p of absent)p.departed=true;departures(r,now)}else drop(r,absent)}
}
const isOk=p=>!p.rd||p.ok,isLd=p=>!p.rd||p.ld,here=(p,now)=>now-p.seen<=6000
// g = 준비 번호: 준비가 풀릴 때마다(드나듦·늦음·시작 물림) 올림. 새 화면은 자기가 본 번호를 붙여 보내므로 앞 판에서 늦게 온 준비·나가기를 가려냄 (2026-12-28 2차 감사)
const unready=r=>{r.go=0;r.g=(r.g||0)+1;for(const p of r.players)p.ok=p.ld=false}
const drop=(r,out)=>{r.players=r.players.filter(p=>!out.includes(p));r.players.forEach((p,i)=>p.team=i);unready(r)}
/** 새 화면끼리면 START 전에 나가도 진 것이 아님: 시작을 물리고 새 판으로 다시 기다림 */
const early=(r,now)=>r.begin&&now<r.begin&&r.players.every(p=>p.rd)
// 나간다는 소식과 엇갈려 START 직후의 누르기가 먼저 저장됐을 수 있으므로 점수·쟁반·누른 수까지 처음부터 (2026-12-28 2차 감사)
const undo=(r,now,out=[])=>{r.begin=r.end=r.on=0;r.first='expired';r.seed=(r.seed*7919+now)%1000000;for(const p of r.players)p.s=side();drop(r,out)}
/** 둘 다 준비 → go(두 휴대폰이 경기 화면을 엶) → 둘 다 다 받음 → 시작 시각. 두 사람이 모두 화면을 보고 있을 때만 */
const ready=(r,now)=>{
 if(r.begin||r.players.length!==2)return
 if(r.go&&now-r.go>LOAD){unready(r);r.late=now}
 if(!r.players.every(p=>isOk(p)&&(r.go||here(p,now))))return
 r.go=r.go||now
 if(r.players.every(p=>isLd(p)&&here(p,now))){r.begin=now+CD+(r.players.some(p=>p.rd)?LEAD:0);r.end=r.begin+LIMIT}
}
// 끝난 방은 남은 사람이 결과를 받을 때까지(길어도 HOLD) 새 판으로 바꾸지 않음: 먼저 바꾸면 상대의 결과·늦은 누르기(LATE)가 사라짐
const held=(r,now)=>r.done&&now-r.doneAt<HOLD&&r.players.some(p=>!p.departed&&!p.saw)
/** 들어가지 못하고 기다려야 하면(held) 방을 그대로 돌려줌 = tok이 방에 없음 → handle이 'wait' */
export function join(r,code,now,uid,tok,seed,rd=false,name=''){
 if(r){expire(r,now);if(held(r,now))return r}
 if(!r||r.done||r.players.every(p=>now-p.seen>600000))r=newRoom(code,seed)
 if(r.begin||r.players.filter(p=>p.uid!==uid).length>=2)throw Error('full')
 r.players=r.players.filter(p=>p.uid!==uid)   // 같은 사람이 다시 들어오면 옛 자리 지움
 unready(r);r.players.push({uid,tok,seen:now,rd,n:name,s:side()});r.players.forEach((p,i)=>p.team=i)
 ready(r,now)
 return r
}
/** 방 안에서 한 번: sync(누른 순서 보내기·상대 보기) · leave. from = 보낸 것의 첫 번호(이미 받은 것은 건너뜀)
 *  came = 이 말이 서버에 닿은 시각 (now는 이미 저장된 말보다 과거가 되지 않게 맞춘 시각, tick) */
export function act(r,tok,q,now,came=now){
 const p=r.players.find(a=>a.tok===tok);if(!p)throw Error('session')
 opened(r,now);p.seen=now;expire(r,now)   // 지금 말을 건 사람은 끊긴 것이 아님 (START 전에 끊겼는지는 그 전에 봄)
 const g=r.g||0,past=q.g!==undefined&&q.g!==g   // past = 앞 판(준비가 풀리기 전)에서 보낸 말이 늦게 옴
 const page=Number.isInteger(q.w)?q.w:0,shut=page<(p.w||0);if(!shut)p.w=page   // w = 화면을 연 번호. shut = 새로 고치기 전 화면에서 늦게 온 말
 // 시간이 끝난 뒤의 나가기: 묶음 수로 정함. 둘 다 나가면 물어볼 사람이 없으므로 그 자리에서 끝냄(결과가 저장됨)
 // shut = 새로 고치기 전 화면에서 늦게 온 나가기: 새 화면이 이어 하고 있음. 정말 떠났으면 끊김으로 짐
 if(q.op==='leave'){if(!r.done&&!shut){if(r.begin&&now>=r.end){p.saw=true;if(r.players.every(a=>a.saw||a.departed))finish(r,undefined,now)}else if(r.begin){if(past)return {}/* 앞 판에서 보낸 나가기: 그 뒤 새 판에서 다시 준비를 눌러 시작했으므로 여기 있는 사람 */;if(early(r,came))undo(r,now,[p]);else{p.departed=true;departures(r,now)}}else drop(r,[p])}return {}}
 if(r.go&&!r.begin&&!shut&&!past)p.ld=q.ld===1   // 그림을 받는 중에 새로 고치면 다시 받는 중으로. 앞 판에서 늦게 온 말은 안 봄
 if(q.op==='ready'&&q.g===g&&!shut&&!r.begin&&!r.go&&r.players.length===2){p.ok=q.on===1;r.late=0}
 ready(r,now);let bad=false
 // 상대가 나간 순간 아직 못 보낸 누르기(SYNC 간격만큼)는 LATE 동안 더 받음: 맞추고도 0묶음이 되지 않게. 승패는 바뀌지 않음
 const late=r.quit&&r.out===p.team&&now<=r.quitAt+LATE&&now<=r.end+GRACE
 if(q.op==='sync'&&!past&&(q.seed===r.seed||q.seed===undefined&&!p.rd)/* 어느 판에서 누른 것인지: 옛 화면만 없어도 됨 */&&r.begin&&now>=r.begin&&(!r.done||late)&&!p.departed&&Array.isArray(q.picks)&&q.picks.length<=120&&Number.isInteger(q.from)&&q.from<=p.s.n){
  const b=boardOf(r.seed),foe=r.players.find(a=>a!==p)
  for(const id of q.picks.slice(p.s.n-q.from)){
   if(p.s.n>=8+(now-r.begin)/PACE)break               // 사람보다 빠름: 나머지는 다음에 받음
   const x=tapTile(b,p.s,id,now,700)
   if(x==='wait')break
   if(x==='bad'){bad=true;break}
   if(x==='match'&&p.s.triples>foe.s.triples)r.first=p.team
   if(p.s.done){finish(r,p.team,now);break}
  }
 }
 if(r.done)p.saw=true   // 결과를 받아 감
 const foe=r.players.find(a=>a!==p),v=a=>a&&{triples:a.s.triples,tray:a.s.tray.length,fulls:a.s.fulls,gone:!!a.departed}
 return {g:r.g||0,seat:p.team,count:r.players.length,started:!!r.begin,seed:r.begin||r.go?r.seed:-1,t:now,at:r.begin||undefined,
  wait:r.begin||r.done?undefined:{go:!!r.go,late:!!r.late,s:r.players.map(a=>({n:a.n||'',ok:!!isOk(a),away:!here(a,now)}))},soft:early(r,now)?1:undefined,elapsed:r.begin?now-r.begin:0,left:r.begin?Math.max(0,r.end-Math.max(now,r.begin)):0,n:p.s.n,bad,
  me:{...v(p),...(bad||q.full?{state:{...p.s,until:Math.max(0,p.s.until-now)}}:{})},foe:v(foe)||null,out:r.done?r.out:undefined,forfeited:!!p.departed}
}
/** 2026-12-28: 저장이 겹쳐 다시 하거나 늦게 읽은 말은, 그사이 저장된 말보다 과거의 시각으로 적지 않음(접속 시각이 뒤로 가 멀쩡한 판이 물리던 것). 겹치지 않으면 닿은 시각 그대로 */
const tick=(r,now)=>Math.max(now,...(r?.players||[]).map(p=>p.seen))
/** store: get(code)→{ver,state}|null · put(code,ver|null,state)→true|false(누가 먼저 바꿈). user(auth)→로그인 번호|null */
export async function handle(q,store,user,auth,came=Date.now()){
 if(q.op==='join'){
  const code=String(q.code||'').toUpperCase()   // 모양부터 확인: 이상한 코드로는 로그인 확인·표 읽기를 하지 않음
  if(!/^\w{6}$/.test(q.id))throw Error('join')
  if(!/^[A-Z0-9]{4,8}$/.test(code))throw Error('code')
  const uid=await user(auth);if(!uid)throw Error('login')
  const name=String(store.nick?await store.nick(uid).catch(()=>'')||'':'').slice(0,12),tok=code+'.'+crypto.randomUUID(),seed=crypto.getRandomValues(new Uint32Array(1))[0]%1000000
  for(let n=0;n<8;n++){const row=await store.get(code),now=tick(row?.state,came)
   if(row&&!row.state.done){expire(row.state,now);if(row.state.done){await store.put(code,row.ver,row.state);continue}}   // 들어오는 순간 끝난 것으로 정해진 경기는 결과부터 저장하고 다시(바로 새 방으로 바꾸면 결과가 안 남음)
   const r=join(row?row.state:null,code,now,uid,tok,seed,q.rd===1,name)
   if(!r.players.some(p=>p.tok===tok))throw Error('wait')
   if(await store.put(code,row?row.ver:null,r))return {token:tok}}
  throw Error('busy')
 }
 if(!['sync','ready','leave'].includes(q.op))throw Error('op')
 const tok=String(q.token||''),code=tok.split('.')[0]
 if(!/^[A-Z0-9]{4,8}$/.test(code))throw Error('session')
 for(let n=0;n<8;n++){const row=await store.get(code);if(!row)throw Error('session');const res=act(row.state,tok,q,tick(row.state,came),came);if(await store.put(code,row.ver,row.state))return res}
 throw Error('busy')
}

const ORIGINS = ['https://whales-team-lee.github.io', 'http://127.0.0.1:8131', 'http://localhost:8131']
// deno-lint-ignore no-explicit-any
const D = (globalThis as any).Deno
if (D && D.serve) {
  let KEY = D.env.get('SUPABASE_SERVICE_ROLE_KEY') || ''
  if (!KEY) { try { const k = JSON.parse(D.env.get('SUPABASE_SECRET_KEYS') || '{}'); KEY = k.default || Object.values(k)[0] || '' } catch { KEY = '' } }
  const T = D.env.get('SUPABASE_URL') + '/rest/v1/tm_rooms'
  const H0: Record<string, string> = KEY.startsWith('sb_') ? { apikey: KEY, 'Content-Type': 'application/json' } : { apikey: KEY, Authorization: 'Bearer ' + KEY, 'Content-Type': 'application/json' }
  const store = {
    async get(code: string) { const r = await fetch(`${T}?code=eq.${code}&select=ver,state`, { headers: H0 }); if (!r.ok) throw Error('db'); return (await r.json())[0] || null },
    // deno-lint-ignore no-explicit-any
    async put(code: string, ver: number | null, state: any) {
      const upd = new Date().toISOString()
      if (ver === null) { const r = await fetch(T, { method: 'POST', headers: { ...H0, Prefer: 'return=minimal' }, body: JSON.stringify({ code, ver: 1, state, upd }) }); if (r.status === 409) return false; if (!r.ok) throw Error('db'); return true }
      const r = await fetch(`${T}?code=eq.${code}&ver=eq.${ver}&select=ver`, { method: 'PATCH', headers: { ...H0, Prefer: 'return=representation' }, body: JSON.stringify({ ver: ver + 1, state, upd }) })
      if (!r.ok) throw Error('db'); return (await r.json()).length === 1
    },
  }
  // 욕설을 걸러 둔 닉네임 (docs/supabase_chat.sql gb_who, 읽을 권한은 docs/supabase_mc.sql 끝의 grant). 못 읽으면 '다이버'로 보임
  Object.assign(store, { async nick(uid: string) {
    const r = await fetch(`${D.env.get('SUPABASE_URL')}/rest/v1/gb_who?user_id=eq.${uid}&select=nick`, { headers: H0 })
    if (!r.ok) return ''; return (await r.json())[0]?.nick || ''
  } })
  const user = async (auth: string) => {
    if (!auth) return null
    const r = await fetch(D.env.get('SUPABASE_URL') + '/auth/v1/user', { headers: { apikey: KEY, Authorization: auth } })
    if (!r.ok) return null; const u = await r.json(); return u && u.id || null
  }
  D.serve(async (req: Request) => {
    const o = req.headers.get('origin') || ''
    const cors = { 'Access-Control-Allow-Origin': ORIGINS.includes(o) ? o : ORIGINS[0], 'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'authorization, content-type, apikey, x-client-info', 'Access-Control-Max-Age': '86400', Vary: 'Origin' }
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors })
    if (req.method !== 'POST' || !ORIGINS.includes(o)) return new Response('{}', { status: 403, headers: cors })
    try {
      const raw = await req.text(); if (raw.length > 4096) throw Error('big')
      const res = await handle(JSON.parse(raw), store, user, req.headers.get('authorization') || '')
      return new Response(JSON.stringify(res), { headers: { ...cors, 'Content-Type': 'application/json' } })
    } catch (e) {
      return new Response(JSON.stringify({ e: String((e as Error).message || e) }), { status: 400, headers: { ...cors, 'Content-Type': 'application/json' } })
    }
  })
}
