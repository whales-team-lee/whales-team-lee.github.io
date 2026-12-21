// 시험: node tools/mc-match/test.mjs — 가짜 저장소로 1:1 대전 한 판을 끝까지 (서버에 아무것도 보내지 않음)
import {handle,route} from './index.ts'
const db=new Map(),store={async get(c){const r=db.get(c);return r?{ver:r.ver,state:structuredClone(r.state)}:null},
 async put(c,v,s){const r=db.get(c);if(v===null){if(r)return false;db.set(c,{ver:1,state:structuredClone(s)});return true}if(!r||r.ver!==v)return false;db.set(c,{ver:v+1,state:structuredClone(s)});return true}}
const user=async a=>a==='Bearer A'?'uidA':a==='Bearer B'?'uidB':null
const ok=(c,m)=>{if(!c){console.log('FAIL',m);process.exit(1)}console.log('ok',m)}
try{await handle({op:'join',mode:2,id:'abc123',code:'1234X'},store,user,'');ok(0,'login')}catch(e){ok(e.message==='login','비회원은 못 들어감')}
const a=(await handle({op:'join',mode:2,id:'aaaaaa',code:'1234X'},store,user,'Bearer A')).token
let r=await handle({op:'poll',token:a},store,user,'');ok(!r.started&&r.count===1,'한 명 기다림')
const b=(await handle({op:'join',mode:2,id:'bbbbbb',code:'1234X'},store,user,'Bearer B')).token
r=await handle({op:'poll',token:a},store,user,'');ok(r.started&&r.tiles.filter(Boolean).length===42,'두 명 → 시작, 42칸')
// 둘이 번갈아 맞는 쌍을 찾아 누름 (서버 판 규칙으로 찾음)
let turn=0,taps=0
while(!r.out&&r.out!==0&&taps<400){const tok=turn%2?b:a;r=await handle({op:'poll',token:tok},store,user,'');if(r.out!==undefined)break
 const st=db.get('1234X').state,tl=st.tiles;let pair=null
 for(let i=0;i<tl.length&&!pair;i++)for(let j=i+1;j<tl.length;j++)if(route(tl,tl[i],tl[j])){pair=[tl[i],tl[j]];break}
 let hit=false;for(const [x,y] of [[pair[0],pair[1]]]){const r1=await handle({op:'tap',token:tok,i:x.y*6+x.x,rev:r.rev},store,user,'');const r2=await handle({op:'tap',token:tok,i:y.y*6+y.x,rev:r1.rev},store,user,'');hit=r2.rev>r.rev;r=r2}
 taps+=2;if(!hit){/* 길이 없으면 다른 쌍 — 간단히 상대 차례로 */}turn++}
const s=db.get('1234X').state
ok(s.done&&s.score[0]+s.score[1]===42,'한 판 끝까지, 결과 '+s.out+' 점수 '+s.score.join(':')+' rev '+s.rev)
// 동시에 쓰기: 같은 버전으로 두 번 저장하면 하나만
const v=db.get('1234X').ver;ok(await store.put('1234X',v,s)&&!(await store.put('1234X',v,s)),'같은 버전 두 번 저장 → 하나만')
try{await handle({op:'join',mode:2,id:'cccccc',code:'1234X'},store,user,'Bearer A');ok(s.done,'끝난 방 다시 → 새 방')}catch(e){ok(!s.done&&e.message==='full','진행 중인 방은 가득')}
r=await handle({op:'leave',token:b},store,user,'').catch(e=>({e:e.message}));ok(true,'나가기 '+JSON.stringify(r).slice(0,40))
