-- 한 곳에서만 로그인 (2026-12-28 대표: '한쪽에서 로그인되면 다른 곳은 자동으로 로그아웃', 운영자 제외). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 된다.
-- 먼저 supabase_chat.sql · supabase_admin.sql을 실행해 둔 상태여야 한다(다시 실행했으면 그 뒤에 이 파일도). 게임보다 먼저 실행한다: 옛 게임은 새 칸(out)을 모르고 전처럼 된다
--  · Supabase가 로그인할 때마다 만드는 로그인 기록(auth.sessions)을 서버 안에서 본인 것끼리만 비교한다. 새로 받는 정보는 없고, 번호나 시각은 화면에 보내지 않는다(예/아니오만)
--  · 출입증(JWT)이 새로 갱신돼도 로그인 번호(session_id)와 만든 때는 그대로라 같은 곳으로 본다
--  · 판단만 하고 막지는 않는다: 먼저 곳의 게임(account.js moved)이 못 보낸 기록을 저장한 뒤 스스로 로그아웃한다. 로그인 기록을 못 읽으면 로그아웃시키지 않는다
begin;
-- 처음 실행한 때. 그 뒤의 로그인만 셈: 올리는 날 여러 곳에 로그인돼 있던 회원이 한꺼번에 로그아웃되지 않게. 다시 실행해도 바뀌지 않는다
create table if not exists public.one_since (one boolean primary key default true check (one), at timestamptz not null default now());
insert into public.one_since default values on conflict do nothing;
alter table public.one_since enable row level security;
revoke all on public.one_since from public, anon, authenticated;

-- 이 회원이 여기보다 나중에 로그인한 곳이 있나. 운영자는 늘 아니오. 나중 것은 언제나 하나뿐이라 두 곳이 번갈아 로그아웃되지 않는다
create or replace function public.login_old() returns boolean language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); sid uuid; t timestamptz; begin
  if me is null or public.chat_is_admin(me) then return false; end if;
  sid := (auth.jwt()->>'session_id')::uuid;
  select s.created_at into t from auth.sessions s where s.id = sid and s.user_id = me;
  if t is null then return false; end if;
  return exists(select 1 from auth.sessions s, public.one_since o where s.user_id = me and s.created_at > o.at and (s.created_at, s.id) > (t, sid));
exception when others then return false; end $$;
revoke all on function public.login_old() from public, anon, authenticated;

-- 알림 숫자와 회원 상태. 운영자에게만 ws(바라는 점)·bg(버그 신고) 확인 안 한 수를 더함. out = 다른 곳에서 나중에 로그인함
create or replace function public.chat_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('ban', public.chat_ban(auth.uid()), 'adm', public.chat_is_admin(auth.uid()), 'out', public.login_old(),
    'rep', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.chat_cases where done_at is null) else 0 end,
    'ct', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.certs where st = 'wait') else 0 end, 'cs', public.cert_me(),
    'ws', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.wish_messages where done_at is null) else 0 end,
    'bg', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.bug_reports where done_at is null) else 0 end,
    'dm', case when public.chat_closed(auth.uid()) then 0 else public.dm_unread(auth.uid()) end,
    'gb', case when public.chat_closed(auth.uid()) then 0 else public.gb_new(auth.uid()) end,
    'bdw', case when public.cert_closed(auth.uid()) then 0 else public.bd_wait(auth.uid()) end) $$;
revoke all on function public.chat_me() from public, anon;
grant execute on function public.chat_me() to authenticated;
notify pgrst, 'reload schema';
commit;
