// 마린커넥트 실시간 대전 서버 (2026-12-21 베타 4단계) — Supabase Edge Function 'mc-match'
// 배포: Supabase → Edge Functions → Deploy a new function → Via Editor → 이름 mc-match → 이 파일 내용을 그대로 붙여 넣기 → Deploy
//       → 그 함수의 Details(설정)에서 'Verify JWT with legacy secret'(JWT 확인)을 끔 (로그인 확인은 아래 join에서 직접 함)
// 먼저 docs/supabase_mc.sql 을 SQL Editor에서 실행해 둘 것 (방 표 mc_rooms). 타임어택 확인(ta_start·ta_end)은 docs/supabase_ta.sql 의 ta_put도 필요.
// 규칙은 받은 게임의 대전 규칙(marine-connect src/match.mjs)을 그대로 옮김. 방 상태는 mc_rooms 표에 저장(버전 번호로 동시에 쓰기 막음).
// 키는 코드에 없음: SUPABASE_URL · SUPABASE_SERVICE_ROLE_KEY(또는 SUPABASE_SECRET_KEYS)는 Supabase가 Edge Function에 자동으로 넣어 주는 값.
// 이 파일은 node(--experimental-strip-types 없이 node 22.6+)로도 읽히게 Deno 전용 코드는 맨 아래에만 둠 (시험: tools/mc-match/test.mjs).

type Tile = { x: number; y: number; z: number; id: string }
type Point = { x: number; y: number }
const W = 6, H = 7
const ORIGINS = ['https://whales-team-lee.github.io', 'http://127.0.0.1:8131', 'http://localhost:8131']

/* ---------- 판 규칙 (marine-connect src/engine.ts · combo.ts 그대로) ---------- */
function open(b: Tile[], t: Tile) { return b.includes(t) && !b.some(u => u.x === t.x && u.y === t.y && u.z > t.z) }
export function route(b: Tile[], a: Tile, c: Tile, ignoreId = false) {
  if (a === c || (!ignoreId && a.id !== c.id) || !open(b, a) || !open(b, c)) return null
  const occupied = new Set(b.map(t => t.y * W + t.x))
  function clear(p: Point, q: Point) {
    const dx = Math.sign(q.x - p.x), dy = Math.sign(q.y - p.y)
    for (let x = p.x, y = p.y; ; x += dx, y += dy) {
      if (x >= 0 && x < W && y >= 0 && y < H && occupied.has(y * W + x) && !(x === a.x && y === a.y) && !(x === c.x && y === c.y)) return false
      if (x === q.x && y === q.y) return true
    }
  }
  const paths: Point[][] = []
  for (let x = -1; x <= W; x++) paths.push([a, { x, y: a.y }, { x, y: c.y }, c])
  for (let y = -1; y <= H; y++) paths.push([a, { x: a.x, y }, { x: c.x, y }, c])
  const cost = (p: Point[]) => p.reduce((n, t, i) => i ? n + Math.abs(t.x - p[i - 1].x) + Math.abs(t.y - p[i - 1].y) : 0, 0)
  return paths.sort((p, q) => cost(p) - cost(q)).find(p => p.every((t, i) => !i || clear(p[i - 1], t))) ?? null
}
function move(b: Tile[]) { for (const a of b) for (const c of b) if (route(b, a, c)) return [a, c]; return null }
function deal(tiles: Tile[], seed: number, obstacles: Tile[] = []) {
  const rand = (n: number) => Math.floor(((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296) * n)
  if (tiles.length === 2 && tiles[0].x === tiles[1].x && tiles[0].y === tiles[1].y) {
    const { x, y } = tiles[0]
    tiles = [{ ...tiles[0], z: 0 }, { ...tiles[1], z: 0, x: x === 0 ? 1 : x - 1, y }]
  }
  const pool = tiles.map(t => t.id).sort()
  if (pool.some((id, i) => i % 2 === 0 && pool[i + 1] !== id)) throw Error('Unpaired tiles')
  const ids = pool.filter((_, i) => i % 2 === 0)
  const board = tiles.map(t => ({ ...t, id: '' }))
  let rest = board.slice()
  while (rest.length) {
    const free = rest.filter(t => open(rest, t))
    const a = free.find(t => t.z > 0) ?? free[rand(free.length)]
    const targets = free.filter(c => route([...rest, ...obstacles], a, c))
    const pair = targets.length ? [a, targets[rand(targets.length)]] : free.sort((p, q) => p.y - q.y).slice(0, 2)
    if (pair.length !== 2 || !route([...rest, ...obstacles], pair[0], pair[1])) throw Error('Invalid layout')
    const id = ids.splice(rand(ids.length), 1)[0]
    pair.forEach(t => t.id = id)
    rest = rest.filter(t => !pair.includes(t))
  }
  return { board }
}
function start(ids: string[], seed: number) {
  const cells: Tile[] = []
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) cells.push({ x, y, z: 0, id: '' })
  cells.forEach((t, i) => t.id = ids[Math.floor(i / 2) % ids.length])
  return deal(cells, seed)
}
const streak = (previous: number, last: number, now: number) => now - last <= 3000 ? previous + 1 : 1
const IDS = Array.from({ length: 10 }, (_, i) => String(i + 1).padStart(3, '0'))
const week = (now: number) => Math.floor((now + 9 * 3600000 - 4 * 86400000) / 604800000)
/** 2026-12-22 사용자: 다 들어오면 3·2·1·READY·START (5초) 뒤 시작. 시작 시각은 서버가 정해 모든 휴대폰이 같은 순간에 시작 */
export const CD = 5000
/** 2026-12-27 사용자: 1:1은 둘 다 '준비'를 누르고 두 휴대폰이 판 그림을 다 받아야 시작 시각을 정함. LEAD = 그 소식이 두 휴대폰에 닿을 여유(3부터 함께 보게), LOAD = 이 안에 그림을 못 받으면 준비를 풂
 *  옛 화면(rd 없음)은 준비 버튼이 없으므로 들어오면 준비된 것으로 봄 → 방에 갇히지 않음 */
export const LEAD = 2000, LOAD = 20000
/** 2026-12-26 사용자(2:2 렉): 상태만 묻는 요청은 바뀐 것이 없으면 저장하지 않음(저장이 겹치면 처음부터 다시 해서 늦어짐). '아직 있음' 표시만 이 간격으로 저장 */
export const SEEN = 2000
const same = (r: Room) => JSON.stringify({ ...r, players: r.players.map((p: Room) => ({ ...p, seen: 0 })) })
/** 2026-12-27 사용자: 방 만들기·코드로 들어가기, 2:2는 방장이 팀을 바꾸고 시작. 시작 전에는 카톡으로 초대하러 다녀와도 자리가 남게 오래 기다림(방장 3분, 다른 사람 1분) */
export const WAIT_HOST = 180000, WAIT = 60000
/** 이 시간 안에 소식이 있어야 '자리에 있음' (시작하려면 모두 있어야 함) */
const HERE = 6000
/** 2026-12-28 2차 감사: START 순간에 이 시간 넘게 소식이 없었으면 START 전에 끊긴 사람. 화면은 0.5초마다 물음 */
const GONE = 4000
const NEVER = -1e15 // 원본의 -Infinity (표에 저장하려고 숫자로)

/* ---------- 대전 규칙 (match.mjs 의 2·4명 부분을 그대로, 방 하나씩 다룸) ---------- */
// deno-lint-ignore no-explicit-any
type Room = any
export function newRoom(code: string, mode: number, now: number): Room {
  const seed = now % 1000000
  return { code, seed, mode, week: week(now), players: [], tiles: start(IDS, seed).board, hits: [], score: [0, 0],
    streaks: [0, 1].map(() => ({ last: NEVER, count: 0, best: 0 })), first: 'expired', begin: 0, end: 0, rev: 0, sameTick: 0, pairCount: 0 }
}
function finish(r: Room) { if (r.done) return; r.done = true; r.out = r.score[0] === r.score[1] ? r.first : r.score[0] > r.score[1] ? 0 : 1 }
function resolveDepartures(r: Room) {
  // deno-lint-ignore no-explicit-any
  const red = r.players.some((p: any) => p.team === 0 && !p.departed), blue = r.players.some((p: any) => p.team === 1 && !p.departed)
  if (!red || !blue) { r.done = true; r.out = red ? 0 : blue ? 1 : 'expired' }
}
const hostOf = (r: Room) => r.players.find((p: Room) => p.tok === r.host) || r.players[0]
const isHost = (r: Room, p: Room) => hostOf(r) === p
/** 시작 전 자리: slot 0·2 빨강, 1·3 파랑. 누가 나가도 다른 사람의 자리는 그대로 */
function drop(r: Room, out: Room[]) { r.players = r.players.filter((p: Room) => !out.includes(p)); r.host = hostOf(r)?.tok; unready(r) }
/** g = 준비 번호: 준비가 풀릴 때마다(드나듦·늦음·시작 물림) 올림. 새 화면은 자기가 본 번호를 붙여 보내므로 앞 판에서 늦게 온 준비·나가기를 가려냄 (2026-12-28 2차 감사) */
const unready = (r: Room) => { r.go = 0; r.g = (r.g || 0) + 1; for (const p of r.players) p.ok = false }
const isOk = (p: Room) => !p.rd || p.ok, isLd = (p: Room) => !p.rd || p.ld
/** 새 화면끼리의 1:1에서 START 전에 나가면 진 것이 아님: 시작을 물리고 새 판으로 다시 기다림 */
const early = (r: Room, now: number) => r.mode === 2 && r.begin && now < r.begin && r.players.every((p: Room) => p.rd)
/** 2026-12-28 2차 감사: 나간다는 소식과 엇갈려 START 직후의 누르기가 먼저 저장됐을 수 있으므로 점수·고른 칸까지 모두 처음부터. 판 번호는 이어서 올림 → 앞 판에서 늦게 온 누르기는 번호가 옛것이라 안 받음 */
function undo(r: Room, now: number, out: Room[] = []) {
  r.begin = r.end = r.on = 0; r.seed = (r.seed * 7919 + now) % 1000000; r.tiles = start(IDS, r.seed).board
  r.score = [0, 0]; r.streaks = [0, 1].map(() => ({ last: NEVER, count: 0, best: 0 })); r.hits = []; r.first = 'expired'; r.pairCount = 0; r.extra = undefined; r.rev++; r.dealt = r.rev
  for (const p of r.players) { p.lock = -1; p.until = 0; p.previous = -1; p.cooldown = 0; p.tapAt = 0 }
  drop(r, out)
}
function begin(r: Room, now: number) {
  if (r.begin || r.players.length !== r.mode || r.players.some((p: Room) => now - p.seen > HERE)) return
  r.players.sort((a: Room, b: Room) => a.slot - b.slot); r.begin = now + CD + (r.players.some((p: Room) => p.rd) ? LEAD : 0); r.end = r.begin + 120000
}
/** 1:1은 두 명이 모두 준비되면. 2:2는 방장이 '시작'을 누름 (방장이 옛 화면이면 시작 버튼이 없으므로 전처럼 저절로) */
function auto(r: Room, now: number) {
  if (r.mode !== 2) { if (hostOf(r)?.v !== 2) begin(r, now); return }
  if (r.begin || r.players.length !== 2) return
  if (r.go && now - r.go > LOAD) { unready(r); r.late = now }
  if (!r.players.every(isOk)) return
  r.go = r.go || now
  if (r.players.every(isLd)) begin(r, now)
}
/** 옛 서버(V192)가 만들었거나 고친 방: 자리 번호·방장이 없거나 팀과 어긋남 → 채움. 경기 중·끝난 방은 팀을 그대로 두고 번호만 순서대로 */
function fill(r: Room) {
  if (r.players.some((p: Room) => !Number.isInteger(p.slot) || p.slot % 2 !== p.team)) {
    if (r.begin || r.done) r.players.forEach((p: Room, i: number) => p.slot = i)
    else for (const p of r.players) {
      if (!Number.isInteger(p.slot)) p.slot = [0, 1, 2, 3].find(s => !r.players.some((x: Room) => x.slot === s))
      p.team = p.slot % 2
    }
  }
  if (!r.host) r.host = r.players[0]?.tok
}
/** START 뒤 처음 온 말에서 딱 한 번(on): START 전에 끊긴 사람이 있는데 물리는 시간대에 아무도 묻지 않아 그냥 지나간 것이면 그때 물림.
 *  한 번 지나가면 다시 물리지 않으므로, START 뒤에 끊거나 나가서 지는 경기를 무르는 길은 없음 */
function opened(r: Room, now: number) {
  if (!r.begin || now < r.begin || r.on || r.done) return
  r.on = 1
  if (r.mode === 2 && r.players.every((p: Room) => p.rd && !p.departed) && r.players.some((p: Room) => r.begin - Math.max(p.seen, r.begin - CD - LEAD) > GONE)) { undo(r, now); r.late = now }
}
export function expire(r: Room, now: number) {
  fill(r); if (r.prev) fill(r.prev)
  if (r.done) return
  opened(r, now)
  // 2026-12-28 2차 감사: START 전에는 끊겨도 지지 않음. 새 화면끼리의 1:1은 시작 시각을 정한 뒤 HERE 동안 소식이 없는 사람이 있으면 시작을 물리고(자리는 그대로) 다시 준비. 끊김은 START부터 셈
  if (r.begin && now < r.begin) {
    if (early(r, now) && r.players.some((p: Room) => now - Math.max(p.seen, r.begin - CD - LEAD) > HERE)) { undo(r, now); r.late = now }
    return
  }
  // deno-lint-ignore no-explicit-any
  const absent = r.players.filter((p: any) => !p.departed && now - Math.max(p.seen, r.begin) > (r.begin ? 10000 + SEEN : isHost(r, p) ? WAIT_HOST : WAIT))
  if (absent.length) {
    if (r.begin) { for (const p of absent) { p.departed = true; p.lock = -1 } resolveDepartures(r); if (r.done) return }
    else drop(r, absent)
  }
  if (r.begin && now >= r.end) {
    if (!r.score[0] && !r.score[1] && !r.extra) { r.extra = true; r.end = now + 15000 }
    else finish(r)
  }
}
// 방에 들어가기 (r: 지금 방 또는 null). 새 방이 필요하면 만들어 돌려줌
// make = 방 만들기(남이 쓰는 코드면 'taken'), enter = 코드로 들어가기(방이 없으면 'none', 1:1·2:2는 방을 따름), 둘 다 없으면 다시 대전·옛 화면(있으면 들어가고 없으면 만듦)
export function join(r: Room | null, q: Room, now: number, uid: string, tok: string, name = ''): Room {
  if ((q.enter !== 1 && ![2, 4].includes(q.mode)) || !/^\w{6}$/.test(q.id)) throw Error('join')
  const code = String(q.code).toUpperCase()
  if (!/^[A-Z0-9]{4,8}$/.test(code)) throw Error('code')
  if (r) expire(r, now)
  const mine = (p: Room) => p.uid === uid
  const live = r && !r.done && !r.players.every((p: Room) => now - p.seen > 600000)
  if (q.enter === 1 && !live) throw Error('none')
  if (q.make === 1 && live && !r.players.every(mine)) throw Error('taken')
  const mode = q.enter === 1 ? r.mode : q.mode
  // 2026-12-27: 끝난 방을 새 방으로 바꿀 때 직전 경기를 prev에 남김 → 결과를 아직 못 받은 사람이 옛 번호표로 물어도 그 결과를 받음 (한 경기만, 판과 닉네임은 뺌)
  const prev = r ? (r.done ? { ...r, tiles: [], prev: undefined, players: r.players.map((p: Room) => ({ ...p, n: '' })) } : r.prev) : undefined
  if (!live || q.make === 1) r = { ...newRoom(code, mode, now), prev }
  if (r.mode !== mode || r.begin) throw Error('full')
  const before = r.players.find(mine), wasHost = before && isHost(r, before)
  if (before) r.players = r.players.filter((p: Room) => p !== before) // 같은 사람이 다시 들어오면 옛 자리 지움
  if (r.players.length >= mode) { // 자리가 없으면 자리를 비운 사람(방장 말고) 대신 들어감
    const gone = r.players.filter((p: Room) => !isHost(r, p) && now - p.seen > 10000 + SEEN).sort((a: Room, b: Room) => a.seen - b.seen)[0]
    if (!gone) throw Error('full')
    r.players = r.players.filter((p: Room) => p !== gone)
  }
  unready(r) // 들어오는 사람이 있으면 예전 준비는 모두 풀고 둘 다 다시 누름 (20초 시계도 새로)
  // 자리: 있던 자리 → 직전 경기의 자리(다시 대전해도 팀 그대로) → 빈자리
  const last = r.prev && r.prev.mode === mode ? r.prev.players.find(mine) : null, free = (s: unknown) => Number.isInteger(s) && !r.players.some((p: Room) => p.slot === s)
  const slot = [before?.slot, last?.slot, 0, 1, 2, 3].find(free)
  r.players.push({ id: q.id, uid, tok, v: q.v === 2 ? 2 : 1, rd: q.rd === 1, ok: false, ld: false, n: name, slot, team: slot % 2, seen: now, lock: -1, until: 0 })
  if (wasHost || r.players.length === 1 || (last && last.tok === r.prev.host)) r.host = tok // 다시 대전이면 방장도 그대로
  auto(r, now)
  return r
}
// 방 안에서 한 번 (poll · tap · leave). 응답은 원본과 같은 모양
// came = 이 말이 서버에 닿은 시각 (now는 이미 저장된 말보다 과거가 되지 않게 맞춘 시각, tick)
export function act(r: Room, tok: string, q: Room, now: number, came = now) {
  let p = r.players.find((a: Room) => a.tok === tok)
  if (!p) throw Error('session')
  if (now < r.begin) p.seen = now // 카운트다운 중에 지금 말을 건 사람은 끊긴 것이 아님
  expire(r, now)
  p = r.players.find((a: Room) => a.tok === tok)
  if (!p) throw Error('expired')
  if (p.departed && !r.done) throw Error('expired')
  const g = r.g || 0, past = q.g !== undefined && q.g !== g // past = 앞 판(준비가 풀리기 전)에서 보낸 말이 늦게 옴
  const page = Number.isInteger(q.w) ? q.w : 0, shut = page < (p.w || 0); if (!shut) p.w = page // w = 화면을 연 번호. shut = 새로 고치기 전 화면에서 늦게 온 말
  p.seen = now; if (!r.begin && !shut && !past) p.ld = q.ld === 1 // 그림을 받는 중에 새로 고치면 다시 받는 중으로. 앞 판에서 늦게 온 말은 안 봄
  if (q.op === 'leave' && !r.done) {
    if (shut) return {} // 새로 고치기 전 화면에서 늦게 온 나가기: 새 화면이 이어 하고 있음. 정말 떠났으면 끊김으로 짐
    if (!r.begin) drop(r, [p])
    else if (past) return {} // 앞 판에서 보낸 나가기: 그 뒤 새 판에서 다시 준비를 눌러 시작했으므로 여기 있는 사람
    else if (early(r, came)) undo(r, now, [p])
    else { p.departed = true; p.lock = -1; resolveDepartures(r) }
    return {}
  }
  if (q.op === 'ready' && q.g === g && !shut && !r.begin && r.mode === 2 && r.players.length === 2) { p.ok = q.on === 1; r.late = 0; if (!p.ok) r.go = 0 }
  if (!r.begin && !past && isHost(r, p) && r.mode === 4) {
    if (q.op === 'start') begin(r, now)
    if (q.op === 'swap' && [q.a, q.b].every(s => Number.isInteger(s) && s >= 0 && s < 4) && q.a !== q.b)
      for (const x of r.players) { if (x.slot === q.a) x.slot = q.b; else if (x.slot === q.b) x.slot = q.a; x.team = x.slot % 2 }
  }
  auto(r, now)
  const b: Tile[] = r.tiles
  const last = b.length === 2
  const locked = (i: number) => r.players.some((a: Room) => a !== p && !a.departed && a.until > now && a.lock >= 0 && (a.lock === i || last))
  // 2026-12-22 사용자: 동시에 누를 때 한 사람이 안 눌림 → 판 번호(rev)가 달라도 그 칸에 같은 생물(q.id)이 그대로 있고 판을 새로 섞기 전이면 받음
  const fresh = q.rev === r.rev || (typeof q.id === 'string' && Number.isInteger(q.rev) && q.rev >= (r.dealt || 0) && q.rev < r.rev)
  // miss = 늦게 눌러 진 경우(상대가 먼저 잡은 칸·마지막 두 칸·남은 두 칸뿐인 같은 생물) → 게임이 실패 소리를 냄
  let miss = false
  if (q.op === 'tap' && r.begin && now >= r.begin && !r.done && fresh && Number.isInteger(q.i)) { const j = b.findIndex(t => t.y * 6 + t.x === q.i); if (j >= 0 && locked(j)) miss = true }
  if (q.op === 'tap' && r.begin && now >= r.begin && !r.done && fresh && Number.isInteger(q.i) && b.some((t, j) => t.y * 6 + t.x === q.i && (typeof q.id !== 'string' || t.id === q.id) && open(b, t) && !locked(j))) {
    const i = b.findIndex(t => t.y * 6 + t.x === q.i)
    if (p.until <= now) p.lock = -1
    if (p.lock === i) p.lock = -1
    // 2026-12-22 사용자: 같은 생물을 서로 골라도 둘 다 풀지 않음. 그 생물이 판에 두 칸뿐이면 먼저 고른 사람 몫(늦은 사람만 실패)
    else if (!last && (p.lock < 0 || b[p.lock].id !== b[i].id) && b.filter(t => t.id === b[i].id).length === 2 && r.players.some((a: Room) => a !== p && !a.departed && a.until > now && a.lock >= 0 && a.lock !== i && b[a.lock].id === b[i].id)) {
      miss = true
    }
    else if (p.lock < 0 || b[p.lock].id !== b[i].id) {
      if (!(p.previous === i && now < p.cooldown)) { p.lock = i; p.tapAt = now; p.until = now + 2000; p.previous = i; p.cooldown = now + 2600 }
    } else {
      const a = b[p.lock], c = b[i], line = route(b, a, c)
      p.lock = -1
      if (line) {
        r.pairCount++
        const next = b.filter(t => t !== a && t !== c)
        const chain = r.streaks[p.team]
        chain.count = streak(chain.count, chain.last, now)
        chain.best = Math.max(chain.count, chain.best)
        chain.last = now
        r.score[p.team] += 2
        if (r.score[p.team] > r.score[1 - p.team]) r.first = p.team
        r.rev++
        r.hits.push({ rev: r.rev, seat: r.players.indexOf(p), team: p.team, combo: chain.count, id: a.id,
          line: line.map(({ x, y }) => ({ x, y })).filter((v, j, list) => !j || v.x !== list[j - 1].x || v.y !== list[j - 1].y) })
        if (r.hits.length > 6) r.hits.shift()
        if (next.length && !move(next)) { r.tiles = deal(next, r.seed + r.rev).board; r.dealt = r.rev } else r.tiles = next
        // 2026-12-22 사용자: 상대가 짝을 맞춰도 내가 골라 둔 칸은 그대로 (판을 새로 섞었거나 내 칸이 없어졌으면 지움)
        for (const x of r.players) { x.lock = x === p || x.lock < 0 || r.dealt === r.rev ? -1 : r.tiles.indexOf(b[x.lock]); x.previous = -1 }
        if (!next.length || r.extra) finish(r)
      }
    }
  }
  return { hits: r.hits.slice(), extra: !!r.extra, streaks: r.streaks.map((c: Room) => ({ best: c.best, count: now - c.last <= 3000 ? c.count : 0, left: Math.max(0, 3000 - now + c.last) })),
    seat: r.players.indexOf(p), team: p.team, count: r.players.length, departed: r.players.map((a: Room) => !!a.departed), forfeited: !!p.departed,
    tiles: r.begin && now >= r.begin ? Array.from({ length: 42 }, (_, i) => r.tiles.find((t: Tile) => t.y * 6 + t.x === i)?.id || '') : [], rev: r.rev,
    locks: r.players.map((a: Room) => [a.until > now && b[a.lock] ? b[a.lock].y * 6 + b[a.lock].x : -1, a.team]), score: r.score, started: !!r.begin,
    elapsed: r.begin ? now - r.begin : 0, miss,
    // 경기 전(카운트다운까지)만: 자리마다 닉네임·자리 비움, 방장 자리, 내 자리
    room: r.done || (r.begin && now >= r.begin) ? undefined : { mode: r.mode, rd: r.mode === 2 ? 1 : 0, late: r.late ? 1 : 0, host: hostOf(r).slot, me: p.slot, s: Array.from({ length: r.mode }, (_, s) => { const x = r.players.find((a: Room) => a.slot === s); return x ? { n: x.n || '', away: now - x.seen > HERE, ok: isOk(x) } : null }) },
    left: Math.max(0, r.end - Math.max(now, r.begin)), out: r.out,
    // g = 준비 번호, t·at = 서버 시계와 시작 시각(휴대폰이 START 순간을 더 정확히 맞춤), pre = 시작 직전에 미리 주는 판(인터넷이 느려도 START에 바로 보이게. 누르기는 시작 뒤에만 받음)
    g: r.g || 0, t: now, at: r.begin || undefined, pre: r.begin && now < r.begin && r.begin - now < 2500 ? Array.from({ length: 42 }, (_, i) => r.tiles.find((t: Tile) => t.y * 6 + t.x === i)?.id || '') : undefined }
}

/* ---------- 주간 타임어택 확인 (2026-12-23 V157) ----------
   판은 휴대폰에서 돌리고(한 주 같은 판, 씨앗 = 주 번호), 서버는 시작·끝 두 번만 받음.
   시작(ta_start) 때 시각을 적어 두고, 끝(ta_end)에 받은 누른 순서 [칸 번호, 판 번호]로 같은 판을 처음부터 다시 풀어 봄
   (match.mjs 의 1명 규칙 그대로). 다 지워졌을 때만 서버가 잰 시간(끝 − 시작 − 카운트다운 5초)으로 기록(ta_put). */
export const TA_TAP = 250 // 한 번 누르는 데 걸리는 가장 짧은 평균 시간(ms) — 이보다 빠르면 사람이 아님
export function taReplay(taps: unknown, wk: number) {
  if (!Array.isArray(taps) || taps.length > 400) return { left: -1, taps: 0 }
  let b = start(IDS, wk).board, rev = 0, lock = -1
  for (const t of taps) {
    if (!Array.isArray(t) || !Number.isInteger(t[0]) || !Number.isInteger(t[1])) return { left: -1, taps: 0 }
    const [i, v] = t as number[]
    if (v !== rev) continue
    const j = b.findIndex(x => x.y * 6 + x.x === i)
    if (j < 0 || !open(b, b[j])) continue
    if (lock === j) lock = -1
    else if (lock < 0 || b[lock].id !== b[j].id) lock = j
    else {
      const a = b[lock], c = b[j], line = route(b, a, c)
      lock = -1
      if (line) { const next = b.filter(x => x !== a && x !== c); rev++; b = next.length && !move(next) ? deal(next, wk + rev).board : next }
    }
  }
  return { left: b.length, taps: taps.length }
}
const runCode = () => 'T' + Array.from(crypto.getRandomValues(new Uint8Array(7)), n => 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'[n % 32]).join('')
export async function taHandle(q: Room, store: Room, user: (t: string) => Promise<string | null>, auth: string, now: number) {
  const uid = await user(auth)
  if (!uid) throw Error('login')
  if (q.op === 'ta_start') {
    const code = runCode()
    if (!await store.put(code, null, { ta: 1, uid, at: now, wk: week(now) })) throw Error('busy')
    return { run: code }
  }
  const code = String(q.run || '')
  if (!/^T[A-Z0-9]{7}$/.test(code)) throw Error('run')
  const row = await store.get(code)
  if (!row || !row.state.ta || row.state.uid !== uid || row.state.used) throw Error('run')
  row.state.used = 1
  if (!await store.put(code, row.ver, row.state)) throw Error('run')
  const ms = now - row.state.at - CD
  if (week(now) !== row.state.wk) return { e: 'week' }
  const v = taReplay(q.taps, row.state.wk)
  if (v.left !== 0) return { e: 'unsolved' }
  if (ms < Math.max(5000, v.taps * TA_TAP)) return { e: 'fast' }
  const best = await store.taPut(uid, ms)
  return { ok: true, ms, best }
}

/* ---------- 저장 (mc_rooms 표, 버전 번호가 같을 때만 바꿈 → 동시에 눌러도 하나씩) ---------- */
// store: get(code) → {ver,state}|null, put(code,ver|null,state) → true(저장됨)|false(누가 먼저 바꿈)
/** 2026-12-28: 저장이 겹쳐 다시 하거나 늦게 읽은 말은, 그사이 저장된 말보다 과거의 시각으로 적지 않음(접속 시각이 뒤로 가 멀쩡한 판이 물리던 것). 겹치지 않으면 닿은 시각 그대로 */
const tick = (r: Room, now: number) => Math.max(now, ...(r?.players || []).map((p: Room) => p.seen))
export async function handle(q: Room, store: Room, user: (t: string) => Promise<string | null>, auth: string, came = Date.now()) {
  if (q.op === 'ta_start' || q.op === 'ta_end') return taHandle(q, store, user, auth, came)
  if (q.op === 'join') {
    const uid = await user(auth)
    if (!uid) throw Error('login')
    const code = String(q.code || '').toUpperCase()
    const tok = code + '.' + crypto.randomUUID()
    const name = String(store.nick ? await store.nick(uid).catch(() => '') || '' : '').slice(0, 12)
    for (let n = 0; n < 8; n++) {
      const row = await store.get(code), now = tick(row?.state, came)
      // 들어오는 순간 시간이 끝난 것으로 정해진 경기는 결과부터 저장하고 다시 (바로 새 방으로 바꾸면 결과 기록 mc_results가 안 남아 진주를 못 받음)
      if (row && !row.state.done) { const old = structuredClone(row.state); expire(old, now); if (old.done) { await store.put(code, row.ver, old); continue } }
      const r = join(row ? row.state : null, q, now, uid, tok, name)
      if (await store.put(code, row ? row.ver : null, r)) return { token: tok, mode: r.mode }
    }
    throw Error('busy')
  }
  const tok = String(q.token || ''), code = tok.split('.')[0]
  if (!/^[A-Z0-9]{4,8}$/.test(code)) throw Error('session')
  for (let n = 0; n < 8; n++) {
    const row = await store.get(code)
    if (!row) throw Error('session')
    const now = tick(row.state, came)
    // 다시 대전으로 새 방이 된 뒤 옛 번호표로 물으면 직전 경기의 결과를 줌 (저장하지 않음, 새 방은 그대로)
    const has = (r: Room) => r && r.players.some((p: Room) => p.tok === tok)
    if (!has(row.state) && has(row.state.prev)) return { ...act(row.state.prev, tok, { op: 'poll' }, now), v: row.ver }
    const poll = q.op === 'poll', was = poll ? same(row.state) : '', seen = row.state.players.find((p: Room) => p.tok === tok)?.seen ?? 0
    const res = act(row.state, tok, q, now, came)
    // v = 방 저장 번호: 게임이 늦게 도착한 옛 답을 버리는 데 씀
    // START 4초 전(GONE)부터 처음 온 말은 바로 적음: 2초마다만 적으면 끊긴 시간이 실제보다 길어 보여 잘못 물림
    const mark = row.state.begin - GONE, near = row.state.begin && now >= mark && seen < mark
    if (poll && !near && now - seen < SEEN && same(row.state) === was) return { ...res, v: row.ver }
    if (await store.put(code, row.ver, row.state)) return { ...res, v: row.ver + 1 }
  }
  throw Error('busy')
}

/* ---------- Supabase Edge Function (Deno) ---------- */
// deno-lint-ignore no-explicit-any
const D = (globalThis as any).Deno
if (D && D.serve) {
  // 옛 service_role 키가 있으면 그것을, 없으면 새 비밀 키(sb_secret_…, Supabase가 SUPABASE_SECRET_KEYS로 넣어 줌)를 씀
  let KEY = D.env.get('SUPABASE_SERVICE_ROLE_KEY') || ''
  if (!KEY) { try { const k = JSON.parse(D.env.get('SUPABASE_SECRET_KEYS') || '{}'); KEY = k.default || Object.values(k)[0] || '' } catch { KEY = '' } }
  const URL0 = D.env.get('SUPABASE_URL')
  const H0: Record<string, string> = KEY.startsWith('sb_') ? { apikey: KEY, 'Content-Type': 'application/json' } : { apikey: KEY, Authorization: 'Bearer ' + KEY, 'Content-Type': 'application/json' }
  const store = {
    async get(code: string) {
      const r = await fetch(`${URL0}/rest/v1/mc_rooms?code=eq.${code}&select=ver,state`, { headers: H0 })
      if (!r.ok) throw Error('db'); const a = await r.json(); return a[0] || null
    },
    async put(code: string, ver: number | null, state: Room) {
      if (ver === null) {
        const r = await fetch(`${URL0}/rest/v1/mc_rooms`, { method: 'POST', headers: { ...H0, Prefer: 'return=minimal' }, body: JSON.stringify({ code, ver: 1, state, upd: new Date().toISOString() }) })
        if (r.status === 409) return false; if (!r.ok) throw Error('db'); return true
      }
      const r = await fetch(`${URL0}/rest/v1/mc_rooms?code=eq.${code}&ver=eq.${ver}`, { method: 'PATCH', headers: { ...H0, Prefer: 'return=representation' }, body: JSON.stringify({ ver: ver + 1, state, upd: new Date().toISOString() }) })
      if (!r.ok) throw Error('db'); const a = await r.json(); return a.length === 1
    },
    async nick(uid: string) { // 욕설을 걸러 둔 닉네임 (docs/supabase_chat.sql gb_who). 읽을 권한은 docs/supabase_mc.sql 끝의 grant
      const r = await fetch(`${URL0}/rest/v1/gb_who?user_id=eq.${uid}&select=nick`, { headers: H0 })
      if (!r.ok) return ''; const a = await r.json(); return a[0]?.nick || ''
    },
    async taPut(uid: string, ms: number) { // 주간 기록 (docs/supabase_ta.sql ta_put, 서버 키로만 부를 수 있음)
      const r = await fetch(`${URL0}/rest/v1/rpc/ta_put`, { method: 'POST', headers: H0, body: JSON.stringify({ p_uid: uid, p_ms: ms }) })
      if (!r.ok) throw Error('db'); return await r.json()
    },
  }
  const user = async (auth: string) => {
    if (!auth) return null
    const r = await fetch(`${URL0}/auth/v1/user`, { headers: { apikey: KEY, Authorization: auth } })
    if (!r.ok) return null; const u = await r.json(); return u && u.id || null
  }
  D.serve(async (req: Request) => {
    const o = req.headers.get('origin') || ''
    const cors = { 'Access-Control-Allow-Origin': ORIGINS.includes(o) ? o : ORIGINS[0], 'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'authorization, content-type, apikey, x-client-info', 'Access-Control-Max-Age': '86400', Vary: 'Origin' }
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors })
    if (req.method !== 'POST' || !ORIGINS.includes(o)) return new Response('{}', { status: 403, headers: cors })
    try {
      const raw = await req.text(); if (raw.length > 8192) throw Error('big')
      const res = await handle(JSON.parse(raw), store, user, req.headers.get('authorization') || '')
      return new Response(JSON.stringify(res), { headers: { ...cors, 'Content-Type': 'application/json' } })
    } catch (e) {
      return new Response(JSON.stringify({ e: String((e as Error).message || e) }), { status: 400, headers: { ...cors, 'Content-Type': 'application/json' } })
    }
  })
}
