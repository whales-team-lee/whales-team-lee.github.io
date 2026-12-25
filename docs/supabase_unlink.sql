-- 카카오 연결을 끊은 회원: 보관 뒤 삭제 (2026-12-25 사용자 '보관후 삭제처리'). Supabase → SQL Editor에서 실행. 다시 실행해도 기록은 남는다.
-- 카카오가 Edge Function kakao-unlink(코드 tools/kakao-unlink/index.ts)를 부르면 그 함수가 kakao_unlinked를 부른다.
--  · 카카오톡에서 연결만 끊음 → 30일 보관(그 안에 다시 로그인하면 그대로 이어짐) → 회원 탈퇴와 똑같이 삭제
--  · 카카오계정 자체를 없앰(다시 로그인할 수 없음) → 5일 뒤 삭제
-- 기간을 바꾸면 아래 두 숫자와 privacy.html 3·4항을 같이 고친다.
create table if not exists public.kakao_unlinks (
  user_id uuid primary key references auth.users(id) on delete cascade,
  at      timestamptz not null default now(),
  del_at  timestamptz not null
);
alter table public.kakao_unlinks enable row level security;
revoke all on public.kakao_unlinks from anon, authenticated;

create or replace function public.kakao_unlinked(p_kakao text, p_type text) returns boolean language plpgsql security definer set search_path = '' as $$
declare u uuid; begin
  select user_id into u from auth.identities where provider = 'kakao' and provider_id = p_kakao limit 1;
  if u is null then return false; end if;
  insert into public.kakao_unlinks as k(user_id, del_at) values (u, now() + case when p_type in ('ACCOUNT_DELETE', 'FORCED_ACCOUNT_DELETE') then interval '5 days' else interval '30 days' end)
    on conflict (user_id) do update set at = now(), del_at = least(k.del_at, excluded.del_at);
  delete from auth.sessions where user_id = u;   -- 로그인된 기기도 1시간 안에 풀림 (다시 쓰려면 카카오 로그인 = 다시 연결)
  return true;
end $$;

-- 날마다: 끊은 뒤 다시 로그인한 회원은 목록에서 빼고, 기간이 지난 회원은 계정과 기록을 모두 지움
create or replace function public.kakao_unlink_clean() returns void language plpgsql security definer set search_path = '' as $$ begin
  delete from public.kakao_unlinks k using auth.users a where a.id = k.user_id and a.last_sign_in_at > k.at;
  delete from auth.users a using public.kakao_unlinks k where a.id = k.user_id and k.del_at < now();
end $$;
revoke all on function public.kakao_unlinked(text, text) from public, anon, authenticated;
revoke all on function public.kakao_unlink_clean() from public, anon, authenticated;
grant execute on function public.kakao_unlinked(text, text) to service_role;
select cron.schedule('kakao-unlink-clean', '47 4 * * *', 'select public.kakao_unlink_clean()');
