-- 요일 놀이 하루 한 번·단계·진주 (2026-12-27). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 괜찮다.
-- 보물찾기(chest) 수·토, 고양이 찾기(cat) 일. 한국 날짜, Lv10부터. 규칙은 docs/지침/레벨_보상_퀴즈.md '요일 퀘스트', 진주는 docs/진주경제_상점.md. 숫자를 바꾸면 게임 special.js의 MD·CM·PR·WT도 함께.
-- 게임(special.js)이 부르는 것: sp_start(시작할 때 한 번) · sp_end(끝날 때 한 번). 실행 전에는 게임이 기기에서 계산하므로 게임보다 먼저 실행해도, 나중에 실행해도 된다.
-- 숨은 자리는 서버에 없다: 서버는 씨앗(seed)만 정하고 자리는 게임이 계산한다. 이 표의 내용은 본인에게만 돌려준다.
-- 한계: 찾은 수(n)는 게임이 알려 준다. 속여도 하루 한 번, 아래 진주까지만 받는다.
create table if not exists public.sp_play (
  user_id uuid not null references auth.users(id) on delete cascade,
  day     date not null,
  kind    text not null check (kind in ('chest', 'cat')),
  lv      smallint not null check (lv between 1 and 10),   -- 그날 한 단계
  seed    integer not null,
  r       text not null default '',                        -- 보물찾기 유물 번호 3개 (special.js RI 순서)
  n       smallint check (n between 0 and 3),              -- 찾은 수
  p       smallint,                                        -- 준 진주
  tk      text,                                            -- 진주를 받은 기기의 판 표시
  at      timestamptz not null default now(),
  end_at  timestamptz,
  primary key (user_id, day)
);
alter table public.sp_play enable row level security;
revoke all on public.sp_play from anon, authenticated;

-- 유물 3개를 겹치지 않게: 보통 넷 20씩, 희귀(4 등대 랜턴) 15, 전설(5 놋쇠 잠수 헬멧) 5
create or replace function public.sp_relics() returns text language sql volatile set search_path = '' as $$
  select string_agg(i::text, '' order by k) from (
    select i, -ln(1 - random()) / w as k from (values (0, 20), (1, 20), (2, 20), (3, 20), (4, 15), (5, 5)) t(i, w) order by k limit 3) q $$;
-- 다음에 할 단계: 셋을 모두 찾은 날마다 1씩, 10까지
create or replace function public.sp_lv(p_u uuid, p_k text) returns integer language sql stable security definer set search_path = '' as $$
  select least(10, 1 + count(*))::int from public.sp_play where user_id = p_u and kind = p_k and n = 3 $$;

-- 시작: 같은 날 다시 부르면 같은 판을 돌려줌(앱을 껐다 켜도 같은 자리), 끝낸 날이면 done
create or replace function public.sp_start(p_k text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); d date := (now() at time zone 'Asia/Seoul')::date; w record; q public.sp_play; dw integer; begin
  if me is null then return '{"e":"login"}'; end if;
  dw := extract(dow from d);
  if p_k is null or not ((p_k = 'chest' and dw in (3, 6)) or (p_k = 'cat' and dw = 0)) then return '{"e":"day"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  select * into q from public.sp_play where user_id = me and day = d;
  if not found then
    w := public.chat_who(me);
    if coalesce(w.lv, 1) < 10 then return '{"e":"lv"}'; end if;
    insert into public.sp_play(user_id, day, kind, lv, seed, r)
      values (me, d, p_k, public.sp_lv(me, p_k), floor(random() * 2147483647)::int, case when p_k = 'chest' then public.sp_relics() else '' end)
      on conflict do nothing;
    select * into q from public.sp_play where user_id = me and day = d;
  end if;
  if q.end_at is not null then return jsonb_build_object('done', true, 'd', q.day, 'lv', public.sp_lv(me, q.kind), 'n', q.n, 'p', q.p); end if;
  return jsonb_build_object('d', q.day, 'lv', q.lv, 's', q.seed, 'r', q.r);
end $$;

-- 끝: 하루 한 번만 진주를 정함. 답을 못 받아 같은 기기가 다시 물으면 같은 답, 다른 기기면 dup(진주를 또 더하지 않음). 인터넷이 끊겼던 판은 7일 안에 보내면 받음
-- 진주: 보물 2·희귀 5·전설 15, 고양이 3씩, 셋 다 찾으면 단계 1~3 +1 · 4~6 +3 · 7~10 +5
create or replace function public.sp_end(p_d date, p_n integer, p_t text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); d date := (now() at time zone 'Asia/Seoul')::date; q public.sp_play; c integer; g integer := 0; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  select * into q from public.sp_play where user_id = me and day = p_d for update;
  if not found then return '{"e":"none"}'; end if;
  if q.end_at is null then
    if q.day < d - 7 then return '{"e":"old"}'; end if;
    c := least(3, greatest(0, coalesce(p_n, 0)), floor(extract(epoch from now() - q.at) / 5)::int);   -- 하나에 5초도 안 걸렸으면 인정하지 않음
    if q.kind = 'cat' then g := c * 3;
    else select coalesce(sum(case x when '5' then 15 when '4' then 5 else 2 end), 0) into g from regexp_split_to_table(left(q.r, c), '') x where x <> ''; end if;
    if c = 3 then g := g + case when q.lv <= 3 then 1 when q.lv <= 6 then 3 else 5 end; end if;
    update public.sp_play set n = c, p = g, end_at = now(), tk = left(coalesce(p_t, ''), 16) where user_id = me and day = p_d;
    q.n := c; q.p := g;
  elsif q.tk is distinct from left(coalesce(p_t, ''), 16) then
    return jsonb_build_object('dup', true, 'n', q.n, 'p', q.p, 'lv', public.sp_lv(me, q.kind));
  end if;
  return jsonb_build_object('n', q.n, 'p', q.p, 'lv', public.sp_lv(me, q.kind));
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname in ('sp_relics', 'sp_lv', 'sp_start', 'sp_end') loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('sp_start', 'sp_end') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;

-- 확인: 네 줄이 나오고 sp_start·sp_end만 authenticated가 부를 수 있으면(t) 됨
select p.proname as 이름, has_function_privilege('authenticated', p.oid, 'execute') as 회원이_부를_수_있음, has_function_privilege('anon', p.oid, 'execute') as 비회원이_부를_수_있음
  from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname in ('sp_relics', 'sp_lv', 'sp_start', 'sp_end') order by 1;
