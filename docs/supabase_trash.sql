-- 작은 쓰레기 함께 보기 (2026-12-21 베타). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 괜찮다.
-- 카카오 회원은 모두 같은 작은 쓰레기를 본다: 해변(zone 0) 10개 · 리조트 길·광장(zone 1) 10개. 비회원은 지금처럼 자기 기기에서만.
-- 누가 하나를 주우면 모두에게서 사라지고, 3~8분 뒤(랜덤) 같은 구역의 랜덤 자리·랜덤 종류로 하나가 새로 나온다 (2026-12-21 사용자).
-- 시간 걸리는 쓰레기(양동이·상자·봉지·타이어)는 먼저 다 치운 사람이 가짐. 진주·XP와 하루 상한(해변 10·리조트 10·시간 15)은 게임이 계산.
-- 자리 번호 = m13/walk.json trash.sand(4214곳)·trash.resort(1689곳) 번호. 게임이 못 걷는 자리면 앞으로 넘겨 가까운 걷는 자리로 씀.
-- 종류 번호 k = 게임의 종류 목록 번호(해변 TRASH_KINDS · 리조트 TRASH_RES, 게임이 개수로 나눈 나머지를 씀).
-- 운영전고칠것: 보상(진주·XP)·하루 상한은 게임이 계산 → 서버에서 검증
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
declare me uuid := auth.uid(); begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  update public.st_slots set next = now() + make_interval(secs => 180 + floor(random() * 301)::int)
    where zone = p_zone and n = p_n and gen = p_gen and next is null;
  if found then return '{"ok":true}'; end if;
  return '{"gone":true}';
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'st\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('st_sync', 'st_pick') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
