// 트리플매치 1:1 대전 서버 (2026-12-26) — Supabase Edge Function 'tm-match'. index.ts는 make.py가 만든 파일이니 직접 고치지 말 것
// 배포: Supabase → Edge Functions → Deploy a new function → Via Editor → 이름 tm-match → index.ts 내용을 그대로 붙여 넣기 → Deploy
//       → 그 함수의 Details에서 'Verify JWT with legacy secret'을 끔 (로그인 확인은 join에서 직접 함). 먼저 docs/supabase_tm.sql 을 실행할 것
// 키는 코드에 없음: SUPABASE_URL · SUPABASE_SERVICE_ROLE_KEY(또는 SUPABASE_SECRET_KEYS)는 Supabase가 자동으로 넣어 주는 값.
/*RULES*/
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
