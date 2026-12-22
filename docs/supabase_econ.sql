-- 진주·XP 서버 검증 (2026-12-23 사용자 '한 번 보상 + 저장 검사'). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다 (player_saves 표, chat_is_admin·chat_who 함수를 씀).
--
-- ① 계정당 한 번 받는 보상(가입 축하·튜토리얼 Lv9·졸업·패널 슈트 환급·카본핀 환급)은 게임이 econ_pay로 먼저 물어보고, 처음일 때만 진주를 줌.
--    중고 판매·마린커넥트 상한 밖 보상(대전 목표·방생)도 econ_pay에 기록 (하루·평생 상한).
-- ② 저장할 때(player_saves 넣기·고치기) 서버가 검사: 하루에 늘어난 진주·XP가 하루 최대치를 넘으면 진주·XP는 저장 전 값(+남은 만큼)으로 두고 나머지만 저장.
--    하루 최대치 = 진주 250(문서 하루 최대 161의 약 1.5배) + 그날 econ_pay로 받은 것 / XP 600. XP는 튜토리얼 동안(누적 2,350 이하)은 검사하지 않음.
-- ③ 한 번 받은 표시(wr_welcome·wr_grad·wr_sprefund·wr_cfref·튜토리얼 졸업 wr_tm.done)는 지워도 되돌림.
-- 걸린 기록은 econ_flags → 운영자 ☰ '저장 검사 기록'(econ_flag_list).
-- 날짜는 한국 시각. 숫자를 바꾸면 docs/진주경제_상점.md와 게임(index.html PAYK)도 같이.
-- 막지 못하는 것: 진주를 쓰지 않고 '산 물건 목록'(wr_own2)에 물건을 넣는 것, 중고 판매할 물건을 실제로 가졌는지 (나중에 따로).

create table if not exists public.econ_log (
  id      bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null,
  amount  integer not null check (amount >= 0),
  day     date not null default (now() at time zone 'Asia/Seoul')::date,
  at      timestamptz not null default now()
);
create index if not exists econ_log_user_day on public.econ_log(user_id, day);
create unique index if not exists econ_log_once on public.econ_log(user_id, kind) where kind in ('welcome','tut9','grad','sprefund','cfref');

create table if not exists public.econ_gain (
  user_id uuid not null references auth.users(id) on delete cascade,
  day     date not null,
  p       integer not null default 0,   -- 그날 저장으로 늘어난 진주
  x       integer not null default 0,   -- 그날 저장으로 늘어난 XP
  primary key (user_id, day)
);

create table if not exists public.econ_flags (
  id      bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  what    text not null,                -- pearl · xp · flag
  tried   bigint,                       -- 저장하려던 값
  kept    bigint,                       -- 실제로 남긴 값
  at      timestamptz not null default now()
);
create index if not exists econ_flags_time on public.econ_flags(at desc);

alter table public.econ_log   enable row level security;
alter table public.econ_gain  enable row level security;
alter table public.econ_flags enable row level security;
revoke all on public.econ_log, public.econ_gain, public.econ_flags from anon, authenticated;

-- 숫자 읽기 (기록 값은 글자. 숫자가 아니면 0)
create or replace function public.econ_int(v text) returns bigint language sql immutable set search_path = '' as $$
  select case when v ~ '^-?[0-9]{1,12}$' then v::bigint else 0 end $$;

-- ① 보상 받기: 돌려주는 n = 이번에 줄 진주 (0이면 이미 받았거나 상한)
create or replace function public.econ_pay(p_kind text, p_amt integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); a integer := greatest(coalesce(p_amt, 0), 0); mx integer; d date := (now() at time zone 'Asia/Seoul')::date; used bigint; life bigint; n integer; begin
  if me is null then return '{"e":"login"}'; end if;
  mx := case p_kind when 'welcome' then 100 when 'tut9' then 50 when 'grad' then 400 when 'sprefund' then 80 when 'cfref' then 65
                    when 'sell' then 525 when 'mc' then 100 else null end;
  if mx is null then return '{"e":"kind"}'; end if;
  a := least(a, mx);
  if p_kind in ('welcome','tut9','grad','sprefund','cfref') then
    insert into public.econ_log(user_id, kind, amount) values (me, p_kind, a) on conflict do nothing;
    if not found then return '{"n":0,"dup":true}'; end if;
    return jsonb_build_object('n', a);
  end if;
  select coalesce(sum(amount), 0) into used from public.econ_log where user_id = me and kind = p_kind and day = d;
  if p_kind = 'sell' then n := least(a, greatest(0, 3000 - used)::integer);          -- 중고 판매: 하루 3,000까지
  else select coalesce(sum(amount), 0) into life from public.econ_log where user_id = me and kind = 'mc';
       n := least(a, greatest(0, 600 - used)::integer, greatest(0, 3500 - life)::integer); end if;  -- 마린커넥트 상한 밖: 하루 600·평생 3,500
  if n > 0 then insert into public.econ_log(user_id, kind, amount) values (me, p_kind, n); end if;
  return jsonb_build_object('n', n);
end $$;

-- ② ③ 저장 검사 (player_saves에 넣기·고치기 직전)
create or replace function public.econ_check() returns trigger language plpgsql security definer set search_path = '' as $$
declare me uuid := new.user_id; d date := (now() at time zone 'Asia/Seoul')::date;
  op bigint := 0; np bigint; ox bigint := 0; nx bigint; gp integer := 0; gx integer := 0; extra bigint; ap bigint; axl bigint; dp bigint; dx bigint; k text; ot jsonb; nt jsonb; begin
  if tg_op = 'UPDATE' then op := public.econ_int(old.data->>'wr_pearl'); ox := public.econ_int(old.data->>'wr_exp'); end if;
  np := public.econ_int(new.data->>'wr_pearl'); nx := public.econ_int(new.data->>'wr_exp');
  select coalesce(p, 0), coalesce(x, 0) into gp, gx from public.econ_gain where user_id = me and day = d;
  gp := coalesce(gp, 0); gx := coalesce(gx, 0);
  select coalesce(sum(amount), 0) into extra from public.econ_log where user_id = me and day = d;
  -- 진주
  dp := np - op;
  if dp > 0 then
    ap := greatest(0, 250 + extra - gp);
    if dp > ap then
      insert into public.econ_flags(user_id, what, tried, kept) values (me, 'pearl', np, op + ap);
      np := op + ap; dp := ap; new.data := jsonb_set(new.data, '{wr_pearl}', to_jsonb(np::text));
    end if;
    gp := gp + dp::integer;
  end if;
  -- XP (튜토리얼 동안 = 누적 2,350 이하는 검사하지 않음)
  dx := nx - ox;
  if dx > 0 then
    if nx > 2350 then
      axl := greatest(0, 600 - gx);
      if dx > axl then
        insert into public.econ_flags(user_id, what, tried, kept) values (me, 'xp', nx, greatest(ox + axl, 0));
        nx := greatest(ox + axl, 0); dx := axl; new.data := jsonb_set(new.data, '{wr_exp}', to_jsonb(nx::text));
      end if;
    end if;
    gx := gx + dx::integer;
  end if;
  insert into public.econ_gain(user_id, day, p, x) values (me, d, gp, gx)
    on conflict (user_id, day) do update set p = excluded.p, x = excluded.x;
  -- 한 번 받은 표시는 되돌릴 수 없음
  if tg_op = 'UPDATE' then
    foreach k in array array['wr_welcome','wr_grad','wr_sprefund','wr_cfref'] loop
      if old.data ? k and (new.data->>k) is distinct from (old.data->>k) then
        new.data := jsonb_set(new.data, array[k], old.data->k);
        insert into public.econ_flags(user_id, what, tried, kept) values (me, 'flag:' || k, null, null);
      end if;
    end loop;
    begin ot := (old.data->>'wr_tm')::jsonb; exception when others then ot := null; end;
    begin nt := (new.data->>'wr_tm')::jsonb; exception when others then nt := null; end;
    if ot is not null and coalesce(ot->>'done', '') = '1' and coalesce(nt->>'done', '') <> '1' then
      new.data := jsonb_set(new.data, '{wr_tm}', old.data->'wr_tm');
      insert into public.econ_flags(user_id, what, tried, kept) values (me, 'flag:wr_tm', null, null);
    end if;
  end if;
  return new;
end $$;
drop trigger if exists econ_check on public.player_saves;
create trigger econ_check before insert or update on public.player_saves for each row execute function public.econ_check();

-- 운영자: 저장 검사 기록 (최근 200개)
create or replace function public.econ_flag_list() returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.chat_is_admin(auth.uid()) then return '{"e":"admin"}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('n', coalesce(nullif(w.nick, ''), '다이버'), 'w', f.what, 't', f.tried, 'k', f.kept, 'at', f.at) order by f.at desc), '[]')
    from (select * from public.econ_flags order by at desc limit 200) f left join lateral public.chat_who(f.user_id) w on true));
end $$;

-- 90일 지난 하루 기록·검사 기록 지우기 (한 번 보상 기록은 남김)
create extension if not exists pg_cron;
create or replace function public.econ_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.econ_gain where day < (now() at time zone 'Asia/Seoul')::date - 90;
  delete from public.econ_flags where at < now() - interval '90 days';
  delete from public.econ_log where kind not in ('welcome','tut9','grad','sprefund','cfref','mc') and at < now() - interval '90 days' $$;
select cron.unschedule('econ-clean') where exists (select 1 from cron.job where jobname = 'econ-clean');
select cron.schedule('econ-clean', '27 4 * * *', 'select public.econ_clean()');

-- 부를 수 있는 함수만 열기
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'econ\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('econ_pay','econ_flag_list') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
