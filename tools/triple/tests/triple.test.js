import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import E from '../src/tmEngine.mjs'
test('트리플매치: 999단계 모두 3의 배수·풀이 가능',()=>{
 for(let n=1;n<=999;n++){const timed=n%10===0,b=E.build(n,timed,false,timed);assert.equal(b.tiles.length%3,0,'n'+n);assert.ok(E.simulate(b).ok,'풀이 '+n);const c=E.counts(b.tiles);assert.ok(Object.values(c).every(v=>v%3===0),'종류 '+n)}
})
test('트리플매치: 같은 층에서 타일이 겹치지 않음',()=>{for(let n=1;n<=999;n+=7){const s=new Set();for(const t of E.build(n).tiles){const k=[t.x,t.y,t.z].join();assert.ok(!s.has(k),k);s.add(k)}}})
const ref=new URL('./v086_ref.json',import.meta.url)
test('트리플매치: 웨일스퍼즐 V08.6 원본과 배치가 같음',()=>{const r=JSON.parse(fs.readFileSync(ref,'utf8'));for(const [n,t] of Object.entries(r.b)){const timed=n%10===0;assert.deepEqual(E.build(+n,false,false,timed).tiles.map(t=>[t.x,t.y,t.z,t.k==='heart_bonus'?-1:E.kinds.indexOf(t.k),t.special||'']),t,'n'+n)}})

// 21단계부터는 새로 만든 판(tmHard.ts, 번호는 tmHardPick.ts). 위의 원본 비교는 엔진 그대로 999단계 기준이라 예외 없이 둠
import {continued,CONTINUE_MAX,newGame,isNew,isTimed,pick,legal,stuck,TRAY} from '../src/tmRules.ts'
import {hardBoard} from '../src/tmHard.ts'
import {PICK} from '../src/tmHardPick.ts'
const kindsOf=a=>a.map(t=>t.special||(t.k==='heart_bonus'?'heart':'')).filter(Boolean).sort()
test('트리플매치: 1~20단계는 원래 배치, 21~999단계는 새 판이고 아이템 없이 끝까지 풀림',()=>{
 for(let n=1;n<=999;n++){const g=newGame(n);assert.equal(isNew(n),n>20,'새 판 '+n)
  if(n<=20){assert.deepEqual(g.board,E.build(n,isTimed(n),false,isTimed(n)).tiles);continue}
  assert.deepEqual(g.board,newGame(n).board,'늘 같은 판 '+n)
  assert.equal(g.board.length%3,0);assert.ok(Object.values(E.counts(g.board)).every(v=>v%3===0),'종류 '+n)
  assert.equal(new Set(g.board.map(t=>[t.x,t.y,t.z].join())).size,g.board.length,'겹침 '+n);assert.ok(g.board.every(t=>t.x>=0&&t.x<=16&&t.y>=0&&t.y<=12),'자리 '+n)
  assert.deepEqual(kindsOf(g.board),n%10===0?[]:[...n%4===1&&n>=101?['ice']:[],...n%17===0&&n>=31?['heart','heart','heart']:[],...n%3===0&&n>=51?['mystery']:[]].sort(),'특수 '+n)
  for(const id of hardBoard(n,PICK[n]).solution){const t=g.board.find(t=>t.id===id);assert.ok(t&&legal(g,t),'정답길 '+n);pick(g,t);assert.ok(g.tray.length<TRAY,'쟁반 '+n)}
  assert.equal(g.board.length+g.tray.length,0,'끝 '+n)}
})
test('타임어택은 옛 배치, 이어하기는 정한 횟수까지',()=>{
 for(const n of [30,100,200,990]){const o=E.build(n,true,false,true).tiles;assert.deepEqual(newGame(n,true).board,o);assert.notDeepEqual(newGame(n).board,o)}
 let g=newGame(25),k=0;for(;k<9;k++){for(let i=0;i<3&&g.tray.length<6;i++){const t=g.board.find(x=>legal(g,x));if(t)pick(g,t)}const c=continued(g);if(!c)break;g=c}
 assert.equal(k,CONTINUE_MAX)
})
const fill=g=>{const kinds=new Set();while(g.tray.length<TRAY&&g.board.length){const a=g.board.filter(t=>legal(g,t)),t=a.find(t=>!kinds.has(t.k))||a.find(t=>g.tray.filter(u=>u.k===t.k).length<2)||a[0];kinds.add(t.k);pick(g,t)}return g}
test('어려운 판(10단계마다) 이어하기: 섞지 않고 3장만 제자리로, 시간만 다 됐으면 판은 그대로, 단추는 늘 나오고 두 번째는 없음',()=>{
 const at=a=>a.map(t=>[t.id,t.x,t.y,t.z,t.k].join()).sort()
 for(let n=10;n<=990;n+=10){
  const start=at(newGame(n).board),full=fill(newGame(n));assert.equal(full.tray.length,TRAY)
  for(const time of [false,true]){const c=continued(full,true,time);assert.ok(c,'이어하기 '+n);assert.equal(c.tray.length,TRAY-3);assert.ok(c.board.some(t=>legal(c,t)));assert.equal(continued(c,true,time),null)
   assert.ok(at([...c.board,...c.tray]).every(k=>start.includes(k)),'섞이지 않음 '+n);assert.deepEqual(at(c.board),at([...full.board,...full.tray.slice(-3)]))}
  const g=newGame(n);pick(g,g.board.find(t=>legal(g,t)));const c=continued(g,true,true);assert.ok(c);if(!stuck(g)){assert.deepEqual(c.board,g.board);assert.deepEqual(c.tray,g.tray)}assert.equal(continued(c,true,true),null)
 }
})
test('보통 판 이어하기: 3장을 돌려놓고 풀 수 있게 섞음',()=>{
 for(const n of [21,51,68,105,153,201,299,305,501,755,999]){const c=continued(fill(newGame(n)));assert.ok(c,'이어하기 '+n);assert.equal(c.tray.length,TRAY-3);assert.ok(!stuck(c))}
})
