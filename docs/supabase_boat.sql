-- 배 타고 이동 (2026-12-22). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 된다.
-- docs/supabase_chat.sql, docs/supabase_map.sql을 먼저 실행해 둔 상태여야 한다(chat_who·chat_ban·chat_closed·map_look을 씀).
-- 보트 2척(0 파랑·1 주황), 한 척 8자리(2026-12-23, 전에는 6). 첫 사람이 타면 20초 뒤 출발, 8명이 차면 3초 뒤 출발. 파랑부터 태우고 차거나 나가 있으면 주황.
-- 출발 뒤 11초에 부이 도착 → 13초에 돌아오기 시작 → 24초에 선착장. 이 숫자는 index.html의 BOT와 같아야 한다.
-- 누가 탔는지는 배가 돌아오면 지운다. 표는 아무도 직접 못 읽고 boat_sync로만 다룬다.
create extension if not exists pg_cron;
create table if not exists public.boat_slots (slot smallint primary key check (slot in (0, 1)), dep timestamptz);   -- dep: 출발 시각, 기다리는 사람이 없으면 비어 있음
insert into public.boat_slots(slot) values (0), (1) on conflict do nothing;
create table if not exists public.boat_people (
  user_id uuid primary key references auth.users(id) on delete cascade,
  slot    smallint not null references public.boat_slots(slot),
  seat    smallint not null check (seat between 0 and 7),
  tag     text not null, nick text not null, lv integer not null, look jsonb not null default '{}',
  act     text, act_n integer not null default 0, act_at timestamptz not null default now(),
  seen    timestamptz not null default now(),
  unique (slot, seat)
);
-- 2026-12-23 8자리: 이미 만든 표의 자리 번호 제한도 0~7로
alter table public.boat_people drop constraint if exists boat_people_seat_check;
alter table public.boat_people add constraint boat_people_seat_check check (seat between 0 and 7);
do $$ declare t text; begin
  foreach t in array array['boat_slots','boat_people'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop; end $$;

-- 돌아온 배 비우기, 기다리다 앱을 끈 사람 내리기 (바뀔 것이 있을 때만 씀)
create or replace function public.boat_adv() returns void language plpgsql security definer set search_path = '' as $$
declare n timestamptz := clock_timestamp(); begin
  delete from public.boat_people p using public.boat_slots s where s.slot = p.slot and (s.dep is null or s.dep < n - interval '24 seconds' or (s.dep > n and p.seen < n - interval '10 seconds'));
  update public.boat_slots s set dep = null where dep is not null and (dep < n - interval '24 seconds' or (dep > n and not exists (select 1 from public.boat_people p where p.slot = s.slot)));
end $$;

-- p.op: 'on' 타기 · 'off' 내리기(출발 전만) · 없으면 상태만. p.a/p.n: 배 안에서 하는 손동작과 그 번호
create or replace function public.boat_sync(p jsonb default '{}') returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); n timestamptz; w record; m public.boat_people; b smallint; f smallint; c integer; e text; op text := p->>'op'; an integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if op in ('on', 'off') then perform 1 from public.boat_slots order by slot for update; end if;   -- 동시에 눌러도 한 자리에 한 사람
  perform public.boat_adv(); n := clock_timestamp();
  if op = 'on' then
    if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
    if not exists (select 1 from public.boat_people x join public.boat_slots s using (slot) where x.user_id = me and s.dep > n) then
      select s.slot into b from public.boat_slots s where (s.dep is null or s.dep > n + interval '1 second') and (select count(*) from public.boat_people x where x.slot = s.slot and x.user_id <> me) < 8 order by s.slot limit 1;
      if b is null then e := 'full';
      else
        w := public.chat_who(me); if w.nick is null then return '{"e":"nick"}'; end if;
        delete from public.boat_people where user_id = me;
        select min(x) into f from generate_series(0, 7) x where not exists (select 1 from public.boat_people q where q.slot = b and q.seat = x);
        insert into public.boat_people(user_id, slot, seat, tag, nick, lv, look) values (me, b, f, public.chat_tag(me), case when public.chat_bad(w.nick) or public.chat_link(w.nick) then '다이버' else w.nick end, w.lv, public.map_look(me));
        select count(*) into c from public.boat_people where slot = b;
        update public.boat_slots set dep = case when c >= 8 then least(dep, n + interval '3 seconds') else coalesce(dep, n + interval '20 seconds') end where slot = b;
      end if;
    end if;
  elsif op = 'off' then
    delete from public.boat_people x using public.boat_slots s where x.user_id = me and s.slot = x.slot and s.dep > n;
    perform public.boat_adv();
  end if;
  select * into m from public.boat_people where user_id = me;
  if m.user_id is not null and op is distinct from 'off' then
    an := coalesce(public.map_num(p->'n', 0, 1000000), 0)::integer;
    update public.boat_people set seen = n, act = case when p->>'a' in ('wave','ok','v','heart') then p->>'a' end, act_at = case when act_n = an then act_at else n end, act_n = an where user_id = me;
  end if;
  return jsonb_strip_nulls(jsonb_build_object('e', e,
    'w', case when e = 'full' then (select ceil(min(extract(epoch from dep + interval '24 seconds' - n))) from public.boat_slots) end,
    'me', case when m.user_id is not null then jsonb_build_array(m.slot, m.seat) end,
    's', (select jsonb_agg(jsonb_build_object('t', floor(extract(epoch from n - s.dep) * 1000), 'c', (select count(*) from public.boat_people x where x.slot = s.slot),
      'r', (select coalesce(jsonb_agg(jsonb_build_object('u', x.tag, 'n', x.nick, 'lv', x.lv, 'k', x.look, 's', x.seat, 'a', x.act, 'c', x.act_n, 'g', floor(extract(epoch from n - x.act_at) * 1000)) order by x.seat), '[]')
        from public.boat_people x where x.slot = s.slot and x.user_id <> me and not exists (select 1 from public.chat_blocks k where k.user_id = me and k.target = x.user_id))) order by s.slot) from public.boat_slots s)));
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'boat\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n = 'boat_sync' then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
select cron.schedule('boat-clean', '*/10 * * * *', 'select public.boat_adv()');
