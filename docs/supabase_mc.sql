-- 마린커넥트 실시간 대전 방 (2026-12-21 베타 4단계). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 괜찮다.
-- 대전 서버는 Edge Function 'mc-match' (코드 tools/mc-match/index.ts). 방 상태를 이 표에 저장하고, 함수만 읽고 쓴다(service_role).
-- 이용자는 이 표를 직접 읽거나 쓸 수 없다(권한 없음 + RLS). 방은 마지막으로 바뀐 뒤 1시간이 지나면 지운다.
-- 방 안에는 방 코드·게임 안 임시 번호(6자)·로그인 번호·판 상태만 있다. 닉네임·대화는 없다.
create extension if not exists pg_cron;
create table if not exists public.mc_rooms (
  code  text primary key check (code ~ '^[A-Z0-9]{4,8}$'),
  ver   integer not null default 1,
  state jsonb not null,
  upd   timestamptz not null default now()
);
alter table public.mc_rooms enable row level security;
revoke all on public.mc_rooms from anon, authenticated;
grant select, insert, update, delete on public.mc_rooms to service_role;

create or replace function public.mc_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.mc_rooms where upd < now() - interval '1 hour' $$;
revoke all on function public.mc_clean() from public, anon, authenticated;
select cron.unschedule('mc-clean') where exists (select 1 from cron.job where jobname = 'mc-clean');
select cron.schedule('mc-clean', '*/15 * * * *', 'select public.mc_clean()');
