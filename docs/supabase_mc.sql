-- 마린커넥트 실시간 대전 방 (2026-12-21 베타 4단계). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 괜찮다.
-- 대전 서버는 Edge Function 'mc-match' (코드 tools/mc-match/index.ts). 방 상태를 이 표에 저장하고, 함수만 읽고 쓴다(service_role).
-- 이용자는 이 표를 직접 읽거나 쓸 수 없다(권한 없음 + RLS). 방은 마지막으로 바뀐 뒤 1시간이 지나면 지운다.
-- 방 안에는 방 코드·게임 안 임시 번호(6자)·로그인 번호·판 상태만 있다. 2026-12-27부터 같은 방 사람에게 보여 줄 닉네임도 있다(경기가 끝난 방에서는 새 방으로 바뀔 때 지움). 대화는 없다.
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

-- ===== 2026-12-23 (V156) 대전 보상은 서버가 셈 =====
-- 대전이 끝나는 순간(방 상태 done) 방 안 사람마다 결과를 mc_results에 남김(같은 방 코드로 '다시 대전'을 해도 앞 경기 결과는 남음, 2일 보관).
-- 게임은 경기가 끝나면 mc_battle_pay(경기 번호표)를 부르고, 서버가 그 결과로 진주를 정함 (게임 battleRewards.ts와 같은 숫자):
--   한 판 승 3 · 패 1, 하루 대전 진주 20까지(한국 날짜) / 목표 보상 첫 승 20 · 10승 30 · 50승 50 · 100승 100 · 10연승 50 (계정마다 한 번)
--   상대가 나가서 이겼는데 우리 편 점수가 0이면 이긴 것으로 보이지만 진주·승수·연승 모두 그대로 (2026-12-28 대표 결정: 바로 나가기를 되풀이해 보상이 쌓이던 것. 2:2는 팀 점수)
--   경기를 나간 사람·무효 경기는 없음, 같은 경기는 한 번만. 목표 보상은 econ_log 'mcg'에 남겨 하루 진주 검사에서 더 받을 수 있는 몫으로 셈.
--   처음 기록을 만들 때 그 계정의 옛 기기 기록(whales:marine:battle:v1)에서 이미 받은 목표만 받은 것으로 옮김(다시 주지 않게).
create table if not exists public.mc_results (
  tok      text primary key,
  user_id  uuid not null references auth.users(id) on delete cascade,
  team     smallint not null,
  out      text,
  departed boolean not null default false,
  at       timestamptz not null default now()
);
alter table public.mc_results add column if not exists score integer;   -- 우리 편 점수(방 상태 score). 이 칸이 생기기 전 결과는 비어 있고 전처럼 보상
create table if not exists public.mc_bstat (
  user_id uuid primary key references auth.users(id) on delete cascade,
  day     date,
  today   integer not null default 0,
  wins    integer not null default 0,
  streak  integer not null default 0,
  best    integer not null default 0,
  goals   text[] not null default '{}'
);
create table if not exists public.mc_bpaid (
  tok     text primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  at      timestamptz not null default now()
);
do $$ declare t text; begin
  foreach t in array array['mc_results','mc_bstat','mc_bpaid'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop; end $$;

create or replace function public.mc_room_done() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into public.mc_results(tok, user_id, team, out, departed, score)
    select p->>'tok', (p->>'uid')::uuid, (p->>'team')::smallint, new.state->>'out', coalesce((p->>'departed')::boolean, false), (new.state->'score'->>((p->>'team')::integer))::integer
    from jsonb_array_elements(coalesce(new.state->'players', '[]')) p
    where p->>'tok' is not null and (p->>'uid') ~ '^[0-9a-f-]{36}$' and (p->>'team') ~ '^[0-9]$'
      and exists (select 1 from auth.users u where u.id = (p->>'uid')::uuid)
    on conflict (tok) do nothing;
  return new;
exception when others then return new; end $$;
drop trigger if exists mc_room_done_i on public.mc_rooms;
drop trigger if exists mc_room_done_u on public.mc_rooms;
create trigger mc_room_done_i after insert on public.mc_rooms for each row when (new.state->>'done' = 'true') execute function public.mc_room_done();
create trigger mc_room_done_u after update on public.mc_rooms for each row
  when (new.state->>'done' = 'true' and coalesce(old.state->>'done', '') <> 'true') execute function public.mc_room_done();

create or replace function public.mc_battle_pay(p_token text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); x public.mc_results; s public.mc_bstat; d date := (now() at time zone 'Asia/Seoul')::date;
  win boolean; zero boolean; pay integer; give integer; extra integer := 0; g jsonb := '[]'; old jsonb; r record; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  select * into x from public.mc_results where tok = p_token and user_id = me;
  if not found then return '{"e":"none"}'; end if;
  if x.departed then return '{"e":"left"}'; end if;
  if x.out is null or x.out !~ '^[0-9]$' then return '{"e":"void"}'; end if;
  insert into public.mc_bpaid(tok, user_id) values (p_token, me) on conflict do nothing;
  if not found then return '{"e":"seen"}'; end if;
  if not exists (select 1 from public.mc_bstat where user_id = me) then
    begin old := ((select data from public.player_saves where user_id = me)->>'whales:marine:battle:v1')::jsonb->'goals'; exception when others then old := null; end;
    insert into public.mc_bstat(user_id, goals) values (me, coalesce((select array_agg(k) from jsonb_each_text(case when jsonb_typeof(old) = 'object' then old else '{}' end) e(k, v)
      where v = 'true' and k in ('win1','win10','win50','win100','streak10')), '{}')) on conflict do nothing;
  end if;
  select * into s from public.mc_bstat where user_id = me for update;
  if s.day is distinct from d then s.day := d; s.today := 0; end if;
  win := x.out::integer = x.team; zero := win and coalesce(x.score, 1) < 1;   -- 점수 없이 이기는 길은 상대가 나간 것뿐
  pay := case when zero then 0 when win then 3 else 1 end;
  give := greatest(0, least(pay, 20 - s.today)); s.today := s.today + give;
  if zero then null; elsif win then s.wins := s.wins + 1; s.streak := s.streak + 1; s.best := greatest(s.best, s.streak); else s.streak := 0; end if;
  for r in select * from (values ('win1', 20, s.wins >= 1), ('win10', 30, s.wins >= 10), ('win50', 50, s.wins >= 50), ('win100', 100, s.wins >= 100), ('streak10', 50, s.best >= 10)) v(k, p, ok) loop
    if r.ok and not (r.k = any(s.goals)) then s.goals := s.goals || r.k; extra := extra + r.p; g := g || jsonb_build_array(jsonb_build_object('k', r.k, 'p', r.p)); end if;
  end loop;
  update public.mc_bstat set day = s.day, today = s.today, wins = s.wins, streak = s.streak, best = s.best, goals = s.goals where user_id = me;
  if extra > 0 then begin insert into public.econ_log(user_id, kind, amount) values (me, 'mcg', extra); exception when undefined_table then null; end; end if;
  return jsonb_build_object('ok', true, 'win', win, 'p', give, 'capped', give < pay, 'why', case when zero then 'zero' end, 'goal', extra, 'goals', g, 'wins', s.wins, 'streak', s.streak);
end $$;

create or replace function public.mc_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.mc_rooms where upd < now() - interval '1 hour';
  delete from public.mc_results where at < now() - interval '2 days';
  delete from public.mc_bpaid where at < now() - interval '2 days' $$;
revoke all on function public.mc_clean() from public, anon, authenticated;
revoke all on function public.mc_room_done() from public, anon, authenticated;
revoke all on function public.mc_battle_pay(text) from public, anon, authenticated;
grant execute on function public.mc_battle_pay(text) to authenticated;

-- ===== 2026-12-27 대기 화면 닉네임 =====
-- 대전 서버가 욕설을 걸러 둔 닉네임을 읽음 (docs/supabase_chat.sql gb_who). 회원 번호와 닉네임 두 칸만.
grant select (user_id, nick) on public.gb_who to service_role;
