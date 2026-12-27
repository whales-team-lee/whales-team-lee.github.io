-- 트리플매치 1:1 대전 (2026-12-26). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 supabase.sql → supabase_chat.sql → supabase_econ.sql 을 실행해 둔 상태여야 한다. 대전 서버는 Edge Function 'tm-match' (tools/tm-match/index.ts).
-- 마린커넥트 대전(mc_rooms·mc_results·mc_bstat)과 표를 따로 써서 서로 영향을 주지 않는다. 방 표에는 방 코드·로그인 번호·누른 순서만 있고 닉네임·대화는 없다.
-- 대표님이 정할 것(지금은 임시값): 승 3 · 패 1, 하루 대전 진주 20까지. 상대가 나가거나 끊겨서 이기면 한 묶음 이상 맞췄을 때만 3 (2026-12-26 대표님 확정). 목표 보상(첫 승 등)은 없음.
create extension if not exists pg_cron;
create table if not exists public.tm_rooms (
  code text primary key check (code ~ '^[A-Z0-9]{4,8}$'), ver integer not null default 1, state jsonb not null, upd timestamptz not null default now());
create table if not exists public.tm_results (
  tok text primary key, user_id uuid not null references auth.users(id) on delete cascade, team smallint not null, out text,
  departed boolean not null default false, paid boolean not null default false, at timestamptz not null default now(),
  quit boolean not null default false, triples integer not null default 0, result jsonb);   -- quit: 상대가 나가서 끝남, triples: 서버가 센 묶음 수, result: 처음 정한 보상(다시 물으면 그대로 돌려줌)
alter table public.tm_results add column if not exists quit boolean not null default false;
alter table public.tm_results add column if not exists triples integer not null default 0;
alter table public.tm_results add column if not exists result jsonb;
create table if not exists public.tm_bstat (
  user_id uuid primary key references auth.users(id) on delete cascade, day date, today integer not null default 0,
  wins integer not null default 0, losses integer not null default 0, streak integer not null default 0, best integer not null default 0);
do $$ declare t text; begin
  foreach t in array array['tm_rooms','tm_results','tm_bstat'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop; end $$;
grant select, insert, update, delete on public.tm_rooms to service_role;

-- 대전이 끝나는 순간 사람마다 결과를 남김 (서버 함수만 방을 바꿀 수 있음)
-- 결과 줄은 경기가 처음 끝날 때 한 번만 만듦. 끝난 방에 신호가 계속 와도 다시 만들지 않음(이틀 뒤 청소된 줄이 paid=false로 되살아나 진주를 또 받지 못하게)
-- 상대가 나가서 끝난 경기는 이긴 사람이 못 보낸 누르기가 조금 늦게 들어오므로(tmMatch.mjs LATE) 묶음 수만 더 큰 값으로 고침. 승패·받음 표시는 그대로
create or replace function public.tm_room_done() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if coalesce(old.state->>'done', '') = 'true' then
    update public.tm_results x set triples = (p->'s'->>'triples')::integer
      from jsonb_array_elements(coalesce(new.state->'players', '[]')) p
      where x.tok = p->>'tok' and not x.paid and x.triples < (p->'s'->>'triples')::integer;
    return new;
  end if;
  insert into public.tm_results(tok, user_id, team, out, departed, quit, triples)
    select p->>'tok', (p->>'uid')::uuid, (p->>'team')::smallint, new.state->>'out', coalesce((p->>'departed')::boolean, false),
           coalesce((new.state->>'quit')::boolean, false), coalesce((p->'s'->>'triples')::integer, 0)
    from jsonb_array_elements(coalesce(new.state->'players', '[]')) p
    where p->>'tok' is not null and (p->>'uid') ~ '^[0-9a-f-]{36}$' and (p->>'team') ~ '^[01]$'
      and exists (select 1 from auth.users u where u.id = (p->>'uid')::uuid)
    on conflict (tok) do nothing;
  return new;
exception when others then return new; end $$;
drop trigger if exists tm_room_done_u on public.tm_rooms;
create trigger tm_room_done_u after update on public.tm_rooms for each row
  when (new.state->>'done' = 'true' and (coalesce(old.state->>'done', '') <> 'true' or new.state->>'quit' = 'true')) execute function public.tm_room_done();

-- 보상: 게임이 경기 번호표를 보내면 서버가 그 결과로 진주를 정함. 같은 경기는 한 번만 셈, 나간 사람·무효 경기는 없음
-- 다시 물으면(답이 끊긴 때) 처음 정한 result를 그대로 돌려줌: 하루 합계·승패·연승은 다시 세지 않음. 진주를 한 번만 더하는 것은 게임(tmNet.ts settle)이 함
create or replace function public.tm_battle_pay(p_token text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); x public.tm_results; s public.tm_bstat; d date := (now() at time zone 'Asia/Seoul')::date; win boolean; zero boolean; pay integer; give integer; res jsonb; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  select * into x from public.tm_results where tok = p_token and user_id = me for update;
  if not found then return '{"e":"none"}'; end if;
  if x.paid then return coalesce(x.result, '{"e":"seen"}'); end if;
  if x.departed then return '{"e":"left"}'; end if;
  if x.out is null or x.out !~ '^[01]$' then return '{"e":"void"}'; end if;
  insert into public.tm_bstat(user_id) values (me) on conflict do nothing;
  select * into s from public.tm_bstat where user_id = me for update;
  if s.day is distinct from d then s.day := d; s.today := 0; end if;
  win := x.out::integer = x.team; zero := win and x.quit and x.triples < 1; pay := case when zero then 0 when win then 3 else 1 end;
  give := greatest(0, least(pay, 20 - s.today)); s.today := s.today + give;
  if win then s.wins := s.wins + 1; s.streak := s.streak + 1; s.best := greatest(s.best, s.streak); else s.losses := s.losses + 1; s.streak := 0; end if;
  update public.tm_bstat set day = s.day, today = s.today, wins = s.wins, losses = s.losses, streak = s.streak, best = s.best where user_id = me;
  res := jsonb_build_object('ok', true, 'win', win, 'p', give, 'capped', give < pay, 'why', case when zero then 'zero' end, 'wins', s.wins, 'losses', s.losses, 'streak', s.streak);
  update public.tm_results set paid = true, result = res where tok = p_token;
  return res;
end $$;

create or replace function public.tm_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.tm_rooms where upd < now() - interval '1 hour';
  delete from public.tm_results where at < now() - interval '2 days' $$;
revoke all on function public.tm_clean() from public, anon, authenticated;
revoke all on function public.tm_room_done() from public, anon, authenticated;
revoke all on function public.tm_battle_pay(text) from public, anon, authenticated;
grant execute on function public.tm_battle_pay(text) to authenticated;
select cron.unschedule('tm-clean') where exists (select 1 from cron.job where jobname = 'tm-clean');
select cron.schedule('tm-clean', '*/15 * * * *', 'select public.tm_clean()');
