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
/** 2026-12-26 사용자(2:2 렉): 상태만 묻는 요청은 바뀐 것이 없으면 저장하지 않음(저장이 겹치면 처음부터 다시 해서 늦어짐). '아직 있음' 표시만 이 간격으로 저장 */
export const SEEN = 2000
const same = (r: Room) => JSON.stringify({ ...r, players: r.players.map((p: Room) => ({ ...p, seen: 0 })) })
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
export function expire(r: Room, now: number) {
  if (r.done) return
  // deno-lint-ignore no-explicit-any
  const absent = r.players.filter((p: any) => !p.departed && now - p.seen > 10000 + SEEN)
  if (absent.length) {
    if (r.begin) { for (const p of absent) { p.departed = true; p.lock = -1 } resolveDepartures(r); if (r.done) return }
    // deno-lint-ignore no-explicit-any
    else { r.players = r.players.filter((p: any) => !absent.includes(p)); r.players.forEach((p: any, i: number) => p.team = i % 2) }
  }
  if (r.begin && now >= r.end) {
    if (!r.score[0] && !r.score[1] && !r.extra) { r.extra = true; r.end = now + 15000 }
    else finish(r)
  }
}
// 방에 들어가기 (r: 지금 방 또는 null). 새 방이 필요하면 만들어 돌려줌
export function join(r: Room | null, q: Room, now: number, uid: string, tok: string): Room {
  const mode = q.mode
  if (![2, 4].includes(mode) || !/^\w{6}$/.test(q.id)) throw Error('join')
  const code = String(q.code).toUpperCase()
  if (!/^[A-Z0-9]{4,8}$/.test(code)) throw Error('code')
  if (r) expire(r, now)
  // 2026-12-27: 끝난 방을 새 방으로 바꿀 때 직전 경기를 prev에 남김 → 결과를 아직 못 받은 사람이 옛 번호표로 물어도 그 결과를 받음 (한 경기만, 판은 뺌)
  const prev = r ? (r.done ? { ...r, tiles: [], prev: undefined } : r.prev) : undefined
  if (!r || r.done || r.players.every((p: Room) => now - p.seen > 600000)) r = { ...newRoom(code, mode, now), prev }
  if (r.mode !== mode || r.begin || r.players.length >= mode) throw Error('full')
  r.players = r.players.filter((p: Room) => p.uid !== uid) // 같은 사람이 다시 들어오면 옛 자리 지움
  r.players.forEach((p: Room, i: number) => p.team = i % 2)
  r.players.push({ id: q.id, uid, tok, team: r.players.length % 2, seen: now, lock: -1, until: 0 })
  if (r.players.length === mode) { r.begin = now + CD; r.end = r.begin + 120000 }
  return r
}
// 방 안에서 한 번 (poll · tap · leave). 응답은 원본과 같은 모양
export function act(r: Room, tok: string, q: Room, now: number) {
  let p = r.players.find((a: Room) => a.tok === tok)
  if (!p) throw Error('session')
  expire(r, now)
  p = r.players.find((a: Room) => a.tok === tok)
  if (!p) throw Error('expired')
  if (p.departed && !r.done) throw Error('expired')
  p.seen = now
  if (q.op === 'leave' && !r.done) {
    if (!r.begin) { r.players.splice(r.players.indexOf(p), 1); r.players.forEach((a: Room, i: number) => a.team = i % 2) }
    else { p.departed = true; p.lock = -1; resolveDepartures(r) }
    return {}
  }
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
    elapsed: r.begin ? now - r.begin : 0, miss, left: Math.max(0, r.end - Math.max(now, r.begin)), out: r.out }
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
export async function handle(q: Room, store: Room, user: (t: string) => Promise<string | null>, auth: string, now = Date.now()) {
  if (q.op === 'ta_start' || q.op === 'ta_end') return taHandle(q, store, user, auth, now)
  if (q.op === 'join') {
    const uid = await user(auth)
    if (!uid) throw Error('login')
    const code = String(q.code || '').toUpperCase()
    const tok = code + '.' + crypto.randomUUID()
    for (let n = 0; n < 8; n++) {
      const row = await store.get(code)
      // 들어오는 순간 시간이 끝난 것으로 정해진 경기는 결과부터 저장하고 다시 (바로 새 방으로 바꾸면 결과 기록 mc_results가 안 남아 진주를 못 받음)
      if (row && !row.state.done) { const old = structuredClone(row.state); expire(old, now); if (old.done) { await store.put(code, row.ver, old); continue } }
      const r = join(row ? row.state : null, q, now, uid, tok)
      if (await store.put(code, row ? row.ver : null, r)) return { token: tok }
    }
    throw Error('busy')
  }
  const tok = String(q.token || ''), code = tok.split('.')[0]
  if (!/^[A-Z0-9]{4,8}$/.test(code)) throw Error('session')
  for (let n = 0; n < 8; n++) {
    const row = await store.get(code)
    if (!row) throw Error('session')
    // 다시 대전으로 새 방이 된 뒤 옛 번호표로 물으면 직전 경기의 결과를 줌 (저장하지 않음, 새 방은 그대로)
    const has = (r: Room) => r && r.players.some((p: Room) => p.tok === tok)
    if (!has(row.state) && has(row.state.prev)) return { ...act(row.state.prev, tok, { op: 'poll' }, now), v: row.ver }
    const poll = q.op === 'poll', was = poll ? same(row.state) : '', seen = row.state.players.find((p: Room) => p.tok === tok)?.seen ?? 0
    const res = act(row.state, tok, q, now)
    // v = 방 저장 번호: 게임이 늦게 도착한 옛 답을 버리는 데 씀
    if (poll && now - seen < SEEN && same(row.state) === was) return { ...res, v: row.ver }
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
