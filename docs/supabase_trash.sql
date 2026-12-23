-- 작은 쓰레기 함께 보기 (2026-12-21 베타). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 괜찮다.
-- 카카오 회원은 모두 같은 작은 쓰레기를 본다: 해변(zone 0) 10개 · 리조트 길·광장(zone 1) 10개. 비회원은 지금처럼 자기 기기에서만.
-- 누가 하나를 주우면 모두에게서 사라지고, 3~8분 뒤(랜덤) 같은 구역의 랜덤 자리·랜덤 종류로 하나가 새로 나온다 (2026-12-21 사용자).
-- 시간 걸리는 쓰레기(양동이·상자·봉지·타이어)는 먼저 다 치운 사람이 가짐.
-- 2026-12-23: 진주·XP와 하루 상한(해변 10·리조트 10·시간 15, 한국 날짜·계정마다)은 서버가 정함 — st_pick이 p(진주)·x(XP)·u(그 칸 오늘 받은 진주)·c(그 구역 오늘 주운 개수)를 돌려줌
-- 자리 번호 = m13/walk.json trash.sand(4214곳)·trash.resort(1689곳) 번호. 게임이 못 걷는 자리면 앞으로 넘겨 가까운 걷는 자리로 씀.
-- 종류 번호 k = 게임의 종류 목록 번호(해변 TRASH_KINDS · 리조트 TRASH_RES, 게임이 개수로 나눈 나머지를 씀).
-- 해변 종류 번호(k를 5로 나눈 나머지)는 m13/walk.json trash.kinds 순서에서 리조트 전용 둘을 뺀 것: 0 상자 2 · 1 양동이 1 · 2 페트병 1(바로 줍기) · 3 검은 봉지 3 · 4 폐타이어 6.
--   walk.json 종류 순서나 게임 TT13 진주를 바꾸면 아래 st_val도 고칠 것. 리조트(zone 1)는 모두 바로 줍기 진주 1.
create extension if not exists pg_cron;
create table if not exists public.st_slots (
  zone  smallint not null check (zone in (0, 1)),
  n     smallint not null check (n between 0 and 9),
  gen   integer not null default 1,
  spot  integer not null,
  k     smallint not null,
  next  timestamptz,               -- null = 지금 맵에 있음, 값 = 이 시각에 새로 나옴
  primary key (zone, n)
);
alter table public.st_slots enable row level security;
revoke all on public.st_slots from anon, authenticated;

-- 2026-12-23: 하루에 받은 진주(pn 해변·pr 리조트·pt 시간 쓰레기)와 주운 개수(cn 해변·cr 리조트)
create table if not exists public.st_paid (
  user_id uuid not null references auth.users(id) on delete cascade,
  day     date not null,
  pn smallint not null default 0, pr smallint not null default 0, pt smallint not null default 0,
  cn smallint not null default 0, cr smallint not null default 0,
  primary key (user_id, day)
);
alter table public.st_paid enable row level security;
revoke all on public.st_paid from anon, authenticated;
-- 쓰레기 하나의 [진주, 시간 쓰레기면 1]
create or replace function public.st_val(z integer, k integer) returns integer[] language sql immutable set search_path = '' as $$
  select case when z = 1 then array[1, 0] else (case k % 5 when 0 then array[2, 1] when 1 then array[1, 1] when 2 then array[1, 0] when 3 then array[3, 1] else array[6, 1] end) end $$;

create or replace function public.st_spots(z smallint) returns integer language sql immutable set search_path = '' as $$
  select case when z = 0 then 4214 else 1689 end $$;

insert into public.st_slots(zone, n, spot, k)
  select z, n, floor(random() * public.st_spots(z::smallint))::int, floor(random() * 16)::int from (values (0), (1)) a(z), generate_series(0, 9) n
  on conflict do nothing;

-- 지금 맵에 있는 쓰레기 (때가 된 자리는 새로 나오게 하고)
create or replace function public.st_sync() returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then return '{"e":"login"}'; end if;
  update public.st_slots set gen = gen + 1, next = null, spot = floor(random() * public.st_spots(zone))::int, k = floor(random() * 16)::int
    where next is not null and next <= now();
  return jsonb_build_object('s', (select coalesce(jsonb_agg(jsonb_build_object('z', zone, 'n', n, 'g', gen, 's', spot, 'k', k) order by zone, n), '[]')
    from public.st_slots where next is null));
end $$;

-- 줍기: 아직 있으면 내 것(ok), 누가 먼저 주웠으면 gone
create or replace function public.st_pick(p_zone integer, p_n integer, p_gen integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); kk smallint; v integer[]; d date := (now() at time zone 'Asia/Seoul')::date; q public.st_paid; used integer; cap integer; gem integer; c integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  update public.st_slots set next = now() + make_interval(secs => 180 + floor(random() * 301)::int)
    where zone = p_zone and n = p_n and gen = p_gen and next is null returning k into kk;
  if not found then return '{"gone":true}'; end if;
  v := public.st_val(p_zone, kk);
  insert into public.st_paid(user_id, day) values (me, d) on conflict do nothing;
  select * into q from public.st_paid where user_id = me and day = d for update;
  used := case when v[2] = 1 then q.pt when p_zone = 1 then q.pr else q.pn end;
  cap := case when v[2] = 1 then 15 else 10 end;
  gem := greatest(0, least(v[1], cap - used));
  if v[2] = 1 then update public.st_paid set pt = pt + gem where user_id = me and day = d;
  elsif p_zone = 1 then update public.st_paid set pr = pr + gem where user_id = me and day = d;
  else update public.st_paid set pn = pn + gem where user_id = me and day = d; end if;
  if p_zone = 1 then update public.st_paid set cr = cr + 1 where user_id = me and day = d returning cr into c;
  else update public.st_paid set cn = cn + 1 where user_id = me and day = d returning cn into c; end if;
  return jsonb_build_object('ok', true, 'p', gem, 'x', gem * 2, 'u', used + gem, 'cap', cap, 'c', c);
end $$;
-- 지난 기록 지우기 (하루 한 번)
create or replace function public.st_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.st_paid where day < (now() at time zone 'Asia/Seoul')::date - 2 $$;
select cron.unschedule('st-clean') where exists (select 1 from cron.job where jobname = 'st-clean');
select cron.schedule('st-clean', '41 4 * * *', 'select public.st_clean()');

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'st\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('st_sync', 'st_pick') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
