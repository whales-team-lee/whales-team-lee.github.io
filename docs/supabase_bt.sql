-- 해변 큰 쓰레기 함께 치우기 (2026-12-21 베타). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다(chat_ban 함수를 씀).
-- 카카오 회원은 모두 같은 큰 쓰레기 2개(해변 왼쪽 끝·오른쪽 끝)를 본다. 비회원은 지금처럼 자기 기기에서만 치운다.
-- 규칙 (CLAUDE.md 5장·진주경제 문서, 2026-12-21 채팅): 혼자 1배 · 2명 2배 · 3명 4배, 최대 3명, 진행률 50% 전까지만 새로 참여,
--   끝나는 순간 옆에서 치우고 있던 사람만 보상(각자 전부, 혼자/함께에 따라 다름), 치우면 30분 뒤 새 쓰레기.
--   2026-12-23: 보상(진주·XP)과 하루 2회(한국 날짜, 계정마다)는 서버가 정함 — bt_sync가 돌려주는 w의 p·x·n, 3번째부터 full
--   걸리는 시간: 플라스틱 더미 30분, 나머지 1시간 (혼자 기준). 게임은 4초마다 bt_sync를 부르고, 10초 넘게 소식이 없으면 빠진 것으로 본다.
-- 자리 번호는 m13/walk.json 의 bigTrash[쪽] 목록 번호(왼쪽 751곳·오른쪽 803곳). 목록을 다시 만들면 아래 bt_spots 숫자도 고칠 것.
-- 표는 아무도 직접 읽거나 쓸 수 없고(권한 없음 + RLS), 아래 함수로만 다룬다.
create extension if not exists pg_cron;

create table if not exists public.bt_slots (
  slot   smallint primary key check (slot in (0, 1)),   -- 0 왼쪽 끝 · 1 오른쪽 끝
  round  integer not null default 1,
  kind   text not null,                                -- foam · plastic · net · drum
  spot   integer not null,
  p      double precision not null default 0,          -- 치운 정도(초, 혼자 기준)
  upd    timestamptz not null default now(),
  done   boolean not null default false,
  next   timestamptz                                   -- 다 치운 뒤 새 쓰레기가 나오는 시각
);
create table if not exists public.bt_people (
  slot    smallint not null,
  round   integer not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  joined  timestamptz not null default now(),
  seen    timestamptz not null default now(),
  primary key (slot, round, user_id)
);
-- 2026-12-21: 치우는 자리 0 가운데 · 1 왼쪽 · 2 오른쪽 (캐릭터가 겹치지 않게). 떠나도 남은 사람 자리는 그대로, 새로 온 사람이 빈자리에
alter table public.bt_people add column if not exists seat smallint not null default 0;
create table if not exists public.bt_wins (               -- 끝나는 순간 치우고 있던 사람 (게임이 받아 가면 지움)
  slot    smallint not null,
  round   integer not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null,
  team    boolean not null,
  at      timestamptz not null default now(),
  primary key (slot, round, user_id)
);
-- 2026-12-23: 하루에 보상 받은 횟수 (한국 날짜, 2회까지)
create table if not exists public.bt_paid (
  user_id uuid not null references auth.users(id) on delete cascade,
  day     date not null,
  n       smallint not null default 0,
  primary key (user_id, day)
);
do $$ declare t text; begin
  foreach t in array array['bt_slots','bt_people','bt_wins','bt_paid'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop; end $$;

create or replace function public.bt_spots(p_slot smallint) returns integer language sql immutable set search_path = '' as $$
  select case when p_slot = 0 then 751 else 803 end $$;
create or replace function public.bt_need(p_kind text) returns double precision language sql immutable set search_path = '' as $$
  select case when p_kind = 'plastic' then 1800.0 else 3600.0 end $$;
create or replace function public.bt_rate(n integer) returns double precision language sql immutable set search_path = '' as $$
  select case when n <= 0 then 0.0 else power(2, least(n, 3) - 1)::double precision end $$;

-- 보상 [XP, 진주]: 혼자 30·15 / 함께 20·10, 플라스틱 혼자 15·8 / 함께 10·5 (2026-12-21 채팅, 게임 BT_PAY와 같음)
create or replace function public.bt_pay(p_kind text, p_team boolean) returns integer[] language sql immutable set search_path = '' as $$
  select case when p_kind = 'plastic' then (case when p_team then array[10, 5] else array[15, 8] end)
              else (case when p_team then array[20, 10] else array[30, 15] end) end $$;

-- 처음 한 번: 쓰레기 2개 놓기
insert into public.bt_slots(slot, kind, spot)
  select s, (array['foam','plastic','net','drum'])[1 + floor(random() * 4)::int], floor(random() * public.bt_spots(s::smallint))::int from (values (0), (1)) v(s)
  on conflict (slot) do nothing;

-- 시간을 흘려 진행·끝내기·새 쓰레기 (부르는 함수 안에서만)
create or replace function public.bt_adv() returns void language plpgsql security definer set search_path = '' as $$
declare r record; n integer; dt double precision; begin
  for r in select * from public.bt_slots order by slot for update loop
    if r.done then
      if r.next is not null and r.next <= now() then
        update public.bt_slots set round = r.round + 1, done = false, next = null, p = 0, upd = now(),
          kind = (array['foam','plastic','net','drum'])[1 + floor(random() * 4)::int], spot = floor(random() * public.bt_spots(r.slot))::int where slot = r.slot;
      end if;
      continue;
    end if;
    select count(*) into n from public.bt_people where slot = r.slot and round = r.round and seen > now() - interval '10 seconds';
    dt := greatest(0, extract(epoch from now() - r.upd));
    if r.p + dt * public.bt_rate(n) >= public.bt_need(r.kind) then
      update public.bt_slots set p = public.bt_need(r.kind), upd = now(), done = true, next = now() + interval '30 minutes' where slot = r.slot;
      insert into public.bt_wins(slot, round, user_id, kind, team)
        select r.slot, r.round, user_id, r.kind, n > 1 from public.bt_people where slot = r.slot and round = r.round and seen > now() - interval '10 seconds'
        on conflict do nothing;
    else
      update public.bt_slots set p = r.p + dt * public.bt_rate(n), upd = now() where slot = r.slot;
    end if;
  end loop;
end $$;

-- 게임이 4초마다: 지금 치우는 쓰레기(p_slot, 없으면 -1)를 알리고 두 쓰레기 상태를 받음. 끝난 쓰레기의 내 보상(w)은 한 번만 돌려줌
create or replace function public.bt_sync(p_slot integer default -1) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); s record; n integer; used smallint[]; free smallint; deny text := null; w jsonb := '[]'; r2 record; c smallint; pay integer[];
  d date := (now() at time zone 'Asia/Seoul')::date; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  perform public.bt_adv();
  if p_slot in (0, 1) then
    select * into s from public.bt_slots where slot = p_slot;
    if not s.done then
      select count(*), array_agg(seat) into n, used from public.bt_people where slot = s.slot and round = s.round and user_id <> me and seen > now() - interval '10 seconds';
      select min(x) into free from generate_series(0, 2) x where not (x = any(coalesce(used, '{}')));
      if exists (select 1 from public.bt_people where slot = s.slot and round = s.round and user_id = me) then   -- 하던 사람: 자리가 그대로면 그대로, 그사이 찼으면 빈자리로
        if n >= 3 then deny := 'full';
        else update public.bt_people set seen = now(), seat = case when seat = any(coalesce(used, '{}')) then free else seat end where slot = s.slot and round = s.round and user_id = me; end if;
      else
        if s.p >= public.bt_need(s.kind) / 2 then deny := 'half';
        elsif n >= 3 then deny := 'full';
        else insert into public.bt_people(slot, round, user_id, seat) values (s.slot, s.round, me, free); end if;
      end if;
    end if;
  end if;
  -- 끝난 쓰레기의 내 보상: 하루 2회까지 p(진주)·x(XP)·n(오늘 몇 번째), 넘으면 full
  for r2 in delete from public.bt_wins where user_id = me returning slot, kind, team loop
    c := null;
    insert into public.bt_paid as bp(user_id, day, n) values (me, d, 1)
      on conflict (user_id, day) do update set n = bp.n + 1 where bp.n < 2
      returning bp.n into c;
    if c is null then
      w := w || jsonb_build_array(jsonb_build_object('slot', r2.slot, 'k', r2.kind, 'team', r2.team, 'full', true));
    else
      pay := public.bt_pay(r2.kind, r2.team);
      w := w || jsonb_build_array(jsonb_build_object('slot', r2.slot, 'k', r2.kind, 'team', r2.team, 'x', pay[1], 'p', pay[2], 'n', c));
    end if;
  end loop;
  return jsonb_build_object('deny', deny, 'w', w, 's', (select jsonb_agg(jsonb_build_object(
      'slot', b.slot, 'round', b.round, 'k', b.kind, 'spot', b.spot, 'p', b.p, 'done', b.done,
      'next', case when b.next is null then null else greatest(0, extract(epoch from b.next - now()) * 1000)::bigint end,
      'n', (select count(*) from public.bt_people x where x.slot = b.slot and x.round = b.round and x.seen > now() - interval '10 seconds'),
      'seat', (select x.seat from public.bt_people x where x.slot = b.slot and x.round = b.round and x.user_id = me),
      'me', exists (select 1 from public.bt_people x where x.slot = b.slot and x.round = b.round and x.user_id = me and x.seen > now() - interval '10 seconds')
    ) order by b.slot) from public.bt_slots b));
end $$;

-- 지난 참여 기록·안 받아 간 보상 지우기 (하루 한 번)
create or replace function public.bt_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.bt_people p using public.bt_slots s where p.slot = s.slot and p.round < s.round - 1;
  delete from public.bt_wins where at < now() - interval '1 day';
  delete from public.bt_paid where day < (now() at time zone 'Asia/Seoul')::date - 2 $$;
select cron.unschedule('bt-clean') where exists (select 1 from cron.job where jobname = 'bt-clean');
select cron.schedule('bt-clean', '37 4 * * *', 'select public.bt_clean()');

-- 부를 수 있는 함수만 열기 (bt_sync만 회원에게)
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'bt\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n = 'bt_sync' then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
