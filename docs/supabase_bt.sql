-- 해변 큰 쓰레기 함께 치우기 (2026-12-21 베타). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다(chat_ban 함수를 씀).
-- 카카오 회원은 모두 같은 큰 쓰레기 2개(해변 왼쪽 끝·오른쪽 끝)를 본다. 비회원은 지금처럼 자기 기기에서만 치운다.
-- 규칙 (CLAUDE.md 5장·진주경제 문서, 2026-12-21 채팅): 혼자 1배 · 2명 2배 · 3명 4배, 최대 3명, 진행률 50% 전까지만 새로 참여,
--   끝나는 순간 옆에서 치우고 있던 사람만 보상(각자 전부, 혼자/함께에 따라 다름), 치우면 1분 뒤 같은 쪽 끝에 새 쓰레기 (2026-12-29 대표, 전에는 30분).
--   2026-12-23: 보상(진주·XP)과 하루 2회(한국 날짜, 계정마다)는 서버가 정함 — bt_sync가 돌려주는 w의 p·x·n, 3번째부터 full
--   걸리는 시간: 플라스틱 더미 30분, 나머지 1시간 (혼자 기준). 게임은 4초마다 bt_sync를 부른다.
--   2026-12-25: 치우던 중 소식이 끊기면(다른 앱·화면 꺼짐·게임 닫음) 마지막 소식부터 10분(bt_hold)까지 자리를 지키고 시간도 흐른다.
--     게임 안에서 걸어서 떠나면 게임이 -1을 보내고, 마지막 소식부터 10초 뒤 빠진다.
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
-- 2026-12-25: 자리가 끝나는 시각. 지금 치우는 사람은 예전 기준(10초)으로 넣어 두고, 다음 소식 때 10분으로 늘어남
alter table public.bt_people add column if not exists until timestamptz;
update public.bt_people set until = seen + interval '10 seconds' where until is null;
alter table public.bt_people alter column until set default now(), alter column until set not null;
create table if not exists public.bt_wins (               -- 끝나는 순간 치우고 있던 사람 (받은 표시가 회원 기록에 저장되면 지움)
  slot    smallint not null,
  round   integer not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null,
  team    boolean not null,
  at      timestamptz not null default now(),
  primary key (slot, round, user_id)
);
-- 2027-01-01: 처음 보낼 때 정한 '오늘 몇 번째'(0 = 2회를 넘어 보상 없음)와 그날. 비어 있으면 아직 한 번도 안 보냄
alter table public.bt_wins add column if not exists n smallint;
alter table public.bt_wins add column if not exists day date;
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

-- 다른 앱으로 나가도 자리를 지키는 시간 (2026-12-25 사용자)
create or replace function public.bt_hold() returns interval language sql immutable set search_path = '' as $$ select interval '10 minutes' $$;

-- 시간을 흘려 진행·끝내기·새 쓰레기 (부르는 함수 안에서만)
-- 2026-12-25: 아무도 부르지 않은 동안도 맞게, 사람마다 자리가 끝나는 시각(until)에서 구간을 끊어 그때그때 인원의 속도로 계산
create or replace function public.bt_adv() returns void language plpgsql security definer set search_path = '' as $$
declare r record; n integer; t timestamptz; e timestamptz; pp double precision; need double precision; rt double precision; fin timestamptz; begin
  for r in select * from public.bt_slots order by slot for update loop
    fin := r.next;
    if not r.done then
      t := r.upd; pp := r.p; need := public.bt_need(r.kind);
      while t < now() loop
        select count(*), min(until) into n, e from public.bt_people where slot = r.slot and round = r.round and until > t;
        exit when n = 0;
        e := least(e, now()); rt := public.bt_rate(n);
        if pp + extract(epoch from e - t) * rt >= need then          -- 이 구간 안에서 끝남: 그때 자리에 있던 사람이 보상
          fin := t + make_interval(secs => greatest(0, need - pp) / rt) + interval '1 minute';
          insert into public.bt_wins(slot, round, user_id, kind, team)
            select r.slot, r.round, user_id, r.kind, n > 1 from public.bt_people where slot = r.slot and round = r.round and until > t
            on conflict do nothing;
          update public.bt_slots set p = need, upd = greatest(r.upd, now()), done = true, next = fin where slot = r.slot;
          r.done := true;
          exit;
        end if;
        pp := pp + extract(epoch from e - t) * rt; t := e;
      end loop;
      if not r.done then update public.bt_slots set p = pp, upd = greatest(r.upd, now()) where slot = r.slot; end if;
    end if;
    if r.done and fin is not null and fin <= now() then
      update public.bt_slots set round = r.round + 1, done = false, next = null, p = 0, upd = greatest(r.upd, now()),
        kind = (array['foam','plastic','net','drum'])[1 + floor(random() * 4)::int], spot = floor(random() * public.bt_spots(r.slot))::int where slot = r.slot;
    end if;
  end loop;
end $$;

-- 게임이 4초마다: p_slot = 지금 치우는 쓰레기(0·1) · -1 걸어서 떠남 · -2 보기만(자리는 그대로). 예전 게임은 안 치울 때 늘 -1
-- 두 쓰레기 상태를 돌려줌. 끝난 쓰레기의 내 보상은 w
-- 2027-01-01: p_keep = 받은 표시를 남기는 화면. 회원 기록(player_saves)의 wr_btgot에 그 번호(i = 쪽-번호)가 저장될 때까지 같은 보상을 다시 보냄 → 답을 잃어도 다음에 받음.
--   게임은 표시가 있으면 더하지 않음. 옛 화면(p_keep 없음)은 전처럼 보내고 바로 지우되, 새 화면에 이미 보낸 것은 건드리지 않음
-- 2026-12-29: p_round = 게임이 보고 있던 쓰레기 번호. 나가 있는 동안 새 쓰레기로 바뀌었으면(1분 뒤 나옴) 멀리서 참여되지 않게. 옛 화면은 안 보냄(전처럼)
drop function if exists public.bt_sync(integer);
drop function if exists public.bt_sync(integer, integer);
create or replace function public.bt_sync(p_slot integer default -1, p_round integer default null, p_keep boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); s record; n integer; used smallint[]; free smallint; deny text := null; q integer := coalesce(p_slot, -2); w jsonb := '[]'; r2 record; c smallint; pay integer[]; got text := null; i text;
  d date := (now() at time zone 'Asia/Seoul')::date; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  perform 1 from public.bt_slots order by slot for update;   -- 늘 쓰레기를 먼저 잠금 (같은 사람이 두 기기로 불러도 서로 기다리지 않게)
  -- 걸어서 떠난 자리는 마지막 소식 + 10초까지만. 시간을 계산하기 전에 줄여야 떠난 뒤 시간이 더해지지 않음
  if q >= -1 then update public.bt_people set until = seen + interval '10 seconds' where user_id = me and slot <> q and until > seen + interval '10 seconds'; end if;
  perform public.bt_adv();
  if q in (0, 1) then
    select * into s from public.bt_slots where slot = q;
    if p_round is not null and p_round <> s.round then s.done := true; end if;
    -- 나가 있는 동안 끝나고 새 쓰레기로 바뀜: 새 자리는 멀리 있으므로 이번에는 참여시키지 않음
    update public.bt_people set until = seen + interval '10 seconds' where user_id = me and slot = q and round < s.round and until > seen + interval '10 seconds';
    if found then s.done := true; end if;
    if not s.done then
      select count(*), array_agg(seat) into n, used from public.bt_people where slot = s.slot and round = s.round and user_id <> me and until > now();
      select min(x) into free from generate_series(0, 2) x where not (x = any(coalesce(used, '{}')));
      if exists (select 1 from public.bt_people where slot = s.slot and round = s.round and user_id = me) then   -- 하던 사람: 자리가 그대로면 그대로, 그사이 찼으면 빈자리로
        if n >= 3 then deny := 'full';
        else update public.bt_people set seen = now(), until = now() + public.bt_hold(), seat = case when seat = any(coalesce(used, '{}')) then free else seat end where slot = s.slot and round = s.round and user_id = me; end if;
      else
        if s.p >= public.bt_need(s.kind) / 2 then deny := 'half';
        elsif n >= 3 then deny := 'full';
        else insert into public.bt_people(slot, round, user_id, seat, until) values (s.slot, s.round, me, free, now() + public.bt_hold()); end if;
      end if;
    end if;
  end if;
  -- 끝난 쓰레기의 내 보상: 하루 2회까지 p(진주)·x(XP)·n(오늘 몇 번째), 넘으면 full
  for r2 in select b.* from public.bt_wins b where b.user_id = me and (coalesce(p_keep, false) or b.n is null) order by b.at, b.slot loop
    i := r2.slot || '-' || r2.round;
    if r2.n is null then                                       -- 처음 보냄: 오늘 몇 번째인지 한 번만 정함
      c := null;
      insert into public.bt_paid as bp(user_id, day, n) values (me, d, 1)
        on conflict (user_id, day) do update set n = bp.n + 1 where bp.n < 2
        returning bp.n into c;
      r2.n := coalesce(c, 0); r2.day := d;
      if coalesce(p_keep, false) then update public.bt_wins set n = r2.n, day = d where slot = r2.slot and round = r2.round and user_id = me;
      else delete from public.bt_wins where slot = r2.slot and round = r2.round and user_id = me; end if;
    else                                                       -- 이미 보냄: 회원 기록에 받은 표시가 저장됐으면 끝, 아니면 같은 보상을 다시
      if got is null then got := coalesce((select data->>'wr_btgot' from public.player_saves where user_id = me), ''); end if;
      if position('"' || i || '|' in got) > 0 then delete from public.bt_wins where slot = r2.slot and round = r2.round and user_id = me; continue; end if;
    end if;
    pay := public.bt_pay(r2.kind, r2.team);
    w := w || jsonb_build_array(jsonb_build_object('slot', r2.slot, 'k', r2.kind, 'team', r2.team)
      || case when coalesce(p_keep, false) then jsonb_build_object('i', i, 'd', r2.day) else '{}' end
      || case when r2.n = 0 then '{"full":true}' else jsonb_build_object('x', pay[1], 'p', pay[2], 'n', r2.n) end);
  end loop;
  return jsonb_build_object('deny', deny, 'w', w, 's', (select jsonb_agg(jsonb_build_object(
      'slot', b.slot, 'round', b.round, 'k', b.kind, 'spot', b.spot, 'p', b.p, 'done', b.done,
      'next', case when b.next is null then null else greatest(0, extract(epoch from b.next - now()) * 1000)::bigint end,
      'n', (select count(*) from public.bt_people x where x.slot = b.slot and x.round = b.round and x.until > now()),
      'seat', (select x.seat from public.bt_people x where x.slot = b.slot and x.round = b.round and x.user_id = me),
      'me', exists (select 1 from public.bt_people x where x.slot = b.slot and x.round = b.round and x.user_id = me and x.until > now())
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
