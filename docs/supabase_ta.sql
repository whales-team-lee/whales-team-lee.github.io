-- 마린커넥트 주간 타임어택 기록·순위 (2026-12-21 베타). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다(chat_who·chat_ban 함수를 씀).
-- 판은 휴대폰에서 돌리고(받은 대전 규칙 그대로), 끝난 시간만 여기로 보낸다. 주는 월요일 00:00(한국)에 바뀐다 — 게임(match.mjs week)과 같은 계산.
-- 기록 보내기는 카카오 회원만, 순위 보기는 누구나. 순위에는 닉네임과 기록이 보인다(개인정보 처리방침).
-- 보관: 8주. 회원이 탈퇴하면 함께 지워진다.
-- 2026-12-23 V157: 기록은 대전 서버(Edge Function mc-match, tools/mc-match/index.ts의 ta_start·ta_end)만 올림 — 시작 시각을 서버가 적고, 끝에 누른 순서로 판을 다시 풀어 본 뒤
--   서버가 잰 시간으로 ta_put을 부름. 휴대폰이 시간을 보내던 ta_submit은 닫음(남겨 두기만).
create extension if not exists pg_cron;

create table if not exists public.ta_times (
  week       integer not null,
  user_id    uuid not null references auth.users(id) on delete cascade,
  ms         integer not null check (ms between 5000 and 3600000),
  at         timestamptz not null default now(),
  primary key (week, user_id)
);
create index if not exists ta_rank on public.ta_times(week, ms, at);
alter table public.ta_times enable row level security;
revoke all on public.ta_times from anon, authenticated;

-- 지금 주 번호 (게임과 같음: floor((ms + 9시간 - 4일) / 7일))
create or replace function public.ta_week() returns integer language sql stable set search_path = '' as $$
  select floor((extract(epoch from now()) * 1000 + 9 * 3600000 - 4 * 86400000) / 604800000)::integer $$;

-- 기록 보내기: 이번 주만, 더 빠를 때만 바꿈
create or replace function public.ta_submit(p_ms integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); w integer := public.ta_week(); old integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  if p_ms is null or p_ms < 5000 or p_ms > 3600000 then return '{"e":"ms"}'; end if;
  select ms into old from public.ta_times where week = w and user_id = me;
  if old is null then insert into public.ta_times(week, user_id, ms) values (w, me, p_ms);
  elsif p_ms < old then update public.ta_times set ms = p_ms, at = now() where week = w and user_id = me; end if;
  return jsonb_build_object('ok', true, 'best', least(coalesce(old, p_ms), p_ms));
end $$;

-- 기록 올리기 (서버 키로만: mc-match가 판을 확인한 뒤) — 이번 주, 더 빠를 때만 바꿈. 돌려주는 값 = 이번 주 내 최고 기록(ms), 정지 계정은 0
create or replace function public.ta_put(p_uid uuid, p_ms integer) returns integer language plpgsql security definer set search_path = '' as $$
declare w integer := public.ta_week(); old integer; begin
  if p_uid is null or p_ms is null or p_ms < 5000 or p_ms > 3600000 then return 0; end if;
  if public.chat_ban(p_uid, 'account') is not null then return 0; end if;
  select ms into old from public.ta_times where week = w and user_id = p_uid;
  if old is null then insert into public.ta_times(week, user_id, ms) values (w, p_uid, p_ms);
  elsif p_ms < old then update public.ta_times set ms = p_ms, at = now() where week = w and user_id = p_uid; end if;
  return least(coalesce(old, p_ms), p_ms);
end $$;

-- 순위: 이번 주·지난주 위 50명 (닉네임·기록, 내 줄은 me), m = 이번 주 내 순위·기록
create or replace function public.ta_rank() returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare w integer := public.ta_week(); me uuid := auth.uid(); begin
  return jsonb_build_object('week', w,
    'm', (select jsonb_build_object('rank', (select count(*) + 1 from public.ta_times x where x.week = w and (x.ms < t.ms or (x.ms = t.ms and x.at < t.at))), 'ms', t.ms) from public.ta_times t where t.week = w and t.user_id = me),
    'l', (select coalesce(jsonb_agg(jsonb_build_object('n', coalesce(nullif((select c.nick from public.chat_who(t.user_id) c), ''), '다이버'), 'ms', t.ms, 'me', t.user_id = me) order by t.ms, t.at), '[]')
          from (select * from public.ta_times where week = w order by ms, at limit 50) t),
    'p', (select coalesce(jsonb_agg(jsonb_build_object('n', coalesce(nullif((select c.nick from public.chat_who(t.user_id) c), ''), '다이버'), 'ms', t.ms, 'me', t.user_id = me) order by t.ms, t.at), '[]')
          from (select * from public.ta_times where week = w - 1 order by ms, at limit 50) t));
end $$;

-- 8주 지난 기록 지우기 (하루 한 번)
create or replace function public.ta_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.ta_times where week < public.ta_week() - 8 $$;
select cron.unschedule('ta-clean') where exists (select 1 from cron.job where jobname = 'ta-clean');
select cron.schedule('ta-clean', '27 4 * * *', 'select public.ta_clean()');

-- 부를 수 있는 함수만 열기: ta_rank는 누구나, ta_put은 서버 키만 (ta_submit은 V157부터 아무도 못 부름)
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'ta\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n = 'ta_rank' then execute format('grant execute on function %s to anon, authenticated', f.s);
    elsif f.n = 'ta_put' then execute format('grant execute on function %s to service_role', f.s); end if;
  end loop; end $$;
