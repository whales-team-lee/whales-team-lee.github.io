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

// 막히던 열여섯 단계만 게임에서 다른 배치를 씀(tmRules.ts LAYOUT). 위의 원본 비교는 엔진 그대로 999단계 기준이라 예외 없이 둠
import {newGame,LAYOUT} from '../src/tmRules.ts'
test('트리플매치: 배치를 바꾼 단계는 열여섯 개뿐이고, 장수·특수 타일이 같고 풀 수 있음',()=>{
 assert.deepEqual(Object.keys(LAYOUT).map(Number),[98,156,373,378,400,457,468,569,576,593,633,675,758,844,855,943])
 const sp=a=>a.map(t=>t.special||'').filter(Boolean).sort()
 for(let n=1;n<=999;n++){const timed=n%10===0,o=E.build(n,timed,false,timed).tiles,g=newGame(n).board
  if(!LAYOUT[n]){assert.deepEqual(g,o,'n'+n);continue}
  assert.notDeepEqual(g,o);assert.equal(g.length,o.length);assert.deepEqual(sp(g),sp(o));assert.ok(E.simulate(E.build(LAYOUT[n],timed,false,timed)).ok);assert.ok(Object.values(E.counts(g)).every(v=>v%3===0))
  assert.equal(new Set(g.map(t=>[t.x,t.y,t.z].join())).size,g.length);assert.ok(g.every(t=>t.x>=0&&t.x<=16&&t.y>=0&&t.y<=12))}
})
