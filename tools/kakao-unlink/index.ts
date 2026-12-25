// 카카오 연결 해제 알림 받기 (2026-12-25) — Supabase Edge Function 'kakao-unlink'
// 배포: Supabase → Edge Functions → Via Editor → 이름 kakao-unlink → 이 파일 내용 붙여 넣기 → Deploy → 설정에서 'Verify JWT'를 끔
// 비밀 값: Edge Functions → Secrets 에 KAKAO_ADMIN_KEY(카카오 대표 어드민 키)를 대표님이 직접 넣는다. 코드·저장소에는 절대 넣지 않는다.
// 카카오 등록: 카카오 개발자 → 앱 → 웹훅 → 연결 해제 웹훅 = 이 함수 주소. 먼저 docs/supabase_unlink.sql 을 실행해 둘 것.
// 카카오는 GET 또는 POST로 app_id·user_id·referrer_type을 보내고 3초 안의 200만 성공으로 본다.
const same = (a: string, b: string) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i % (b.length || 1)); return d === 0 }

export async function handle(req: Request, key: string, save: (user: string, type: string) => Promise<unknown>) {
  if (!key || !same(req.headers.get('authorization') ?? '', 'KakaoAK ' + key)) return new Response('no', { status: 401 })
  const p = req.method === 'POST' ? new URLSearchParams(await req.text()) : new URL(req.url).searchParams
  const user = p.get('user_id') ?? ''
  if (/^\d{1,20}$/.test(user)) try { await save(user, p.get('referrer_type') ?? '') } catch (e) { console.error('unlink save failed', String(e)) }
  return new Response('ok')
}

declare const Deno: any
if (typeof Deno !== 'undefined') {
  const env = (k: string) => Deno.env.get(k) ?? ''
  let svc = env('SUPABASE_SERVICE_ROLE_KEY')
  if (!svc) try { svc = String(Object.values(JSON.parse(env('SUPABASE_SECRET_KEYS')))[0] ?? '') } catch { /* 없음 */ }
  Deno.serve((req: Request) => handle(req, env('KAKAO_ADMIN_KEY'), async (user, type) => {
    const r = await fetch(env('SUPABASE_URL') + '/rest/v1/rpc/kakao_unlinked', { method: 'POST', signal: AbortSignal.timeout(2500),
      headers: { apikey: svc, Authorization: 'Bearer ' + svc, 'Content-Type': 'application/json' }, body: JSON.stringify({ p_kakao: user, p_type: type }) })
    if (!r.ok) throw Error('rpc ' + r.status)
  }))
}
