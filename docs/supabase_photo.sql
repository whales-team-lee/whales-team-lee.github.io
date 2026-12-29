-- 사진 스팟 공식 사진 (2026-12-29 대표). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 사진은 남는다.
-- 먼저 supabase_chat.sql · supabase_map.sql을 실행해 둔 상태여야 한다. 게임보다 먼저 실행한다.
-- 매일 08:50 · 12:50(한국 시각)에 존 안에 있는 회원이 한 장으로 남고, 누구나(비회원도) 본다. 그림은 두지 않고 다시 그릴 것만 둔다.
--  · photo_pics : 날짜, 오전·오후, 혼자였나, 사람마다 차림(k)과 고른 포즈(q). **닉네임과 회원 번호는 두지 않는다.** 그래서 누구의 모습인지 서버도 모르고, 탈퇴해도 남는다(본인이 이메일로 알리면 운영자가 그 자리를 내림)
--  · photo_hits : 찍힌 회원에게 '찍혔어요'를 알리는 표시(회원 번호와 회차). 08:55 · 12:55에 모두 지운다
--  · 한 회차는 한 번만 정한다: 숫자가 끝나고 가장 먼저 온 부름(photo_take)이 그때 존 안의 모두(8초 안에 자리를 알린 회원, 100명까지)를 적고, 뒤에 온 부름은 같은 것을 받기만 한다. 나중에 바뀌지 않는다
--  · 차단한 회원도 함께 나온다(이름이 없음). 게임·채팅·훈련 화면을 연 회원도 존 안이면 나온다
begin;
create extension if not exists pg_cron;
create table if not exists public.photo_pics (
  day  date not null,
  slot text not null check (slot in ('am','pm')),
  solo boolean not null default false,          -- 처음부터 한 명이었나 (다시 그릴 때 리조트 주민 넷을 함께)
  l    jsonb not null,                          -- [{k: 차림, q: 포즈}, …] 줄 서는 순서
  primary key (day, slot)
);
create table if not exists public.photo_hits (
  user_id uuid not null references auth.users(id) on delete cascade,
  day date not null, slot text not null,
  primary key (user_id, day, slot)
);
alter table public.photo_pics enable row level security;
alter table public.photo_hits enable row level security;
revoke all on public.photo_pics, public.photo_hits from public, anon, authenticated;

-- 공식 시간에 부름. p_new = 이 화면이 존 안에서 숫자를 끝까지 봄(아니면 이미 찍힌 사진을 받기만). 새로 정하는 것은 08:50:00~08:51:30, 받는 것은 08:55까지
create or replace function public.photo_take(p_new boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); n timestamp := now() at time zone 'Asia/Seoul'; t time := n::time; v_d date := n::date; v_s text; r record; v_l jsonb; ids uuid[]; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  v_s := case when t >= '08:50' and t < '08:55' then 'am' when t >= '12:50' and t < '12:55' then 'pm' end;
  if v_s is null then return case when (t >= '08:49' and t < '08:50') or (t >= '12:49' and t < '12:50') then '{"e":"early"}'::jsonb else '{"e":"none"}'::jsonb end; end if;
  select * into r from public.photo_pics p where p.day = v_d and p.slot = v_s;
  if not found and p_new and extract(minute from t) * 60 + extract(second from t) < 3090 then
    -- 부른 회원도 지금 존 안이어야 함 (반지름 4.5 = m13/walk.json photo.r, map_sync와 같게)
    if not exists(select 1 from public.map_here m where m.user_id = me and m.at > now() - interval '8 seconds' and (m.x - 169) ^ 2 + (m.y - 145) ^ 2 < 20.25) then return '{"e":"out"}'; end if;
    -- 줄 순서는 표시(tag) 순 (게임 미리보기와 같게). 100명이 넘으면 깃발에 가까운 100명, 부른 회원은 늘 들어감
    select jsonb_agg(jsonb_strip_nulls(jsonb_build_object('k', q.look, 'q', q.st->>'q')) order by q.tag collate "C"), array_agg(q.user_id) into v_l, ids
      from (select m.user_id, m.tag, m.look, m.st from public.map_here m where m.at > now() - interval '8 seconds' and (m.x - 169) ^ 2 + (m.y - 145) ^ 2 < 20.25
        order by (m.user_id = me) desc, (m.x - 169) ^ 2 + (m.y - 145) ^ 2 limit 100) q;
    insert into public.photo_pics(day, slot, solo, l) values (v_d, v_s, jsonb_array_length(v_l) = 1, v_l) on conflict do nothing;   -- 먼저 온 부름이 적는 중이면 끝나기를 기다림
    if found then insert into public.photo_hits(user_id, day, slot) select u, v_d, v_s from unnest(ids) u on conflict do nothing;
      delete from public.photo_hits x where (x.day, x.slot) <> (v_d, v_s); end if;   -- 지우기 예약이 한 번 빠졌어도 지난 회차 표시가 남지 않게
    select * into r from public.photo_pics p where p.day = v_d and p.slot = v_s;
  end if;
  if r.day is null then return '{"e":"none"}'; end if;
  return jsonb_build_object('d', r.day, 's', r.slot, 'l', r.l, 'solo', r.solo, 'me', exists(select 1 from public.photo_hits x where x.user_id = me and x.day = v_d and x.slot = v_s));
end $$;

-- 게시판: 여섯 장씩(p_day·p_slot보다 앞의 것), p_one이면 그 한 장. 비회원도 봄
create or replace function public.photo_board(p_day date default null, p_slot text default null, p_one boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('d', q.day, 's', q.slot, 'solo', q.solo, 'l', q.l) order by q.day desc, q.slot desc), '[]')
    from (select * from public.photo_pics p where p_day is null or (p_one and p.day = p_day and p.slot = p_slot) or (not p_one and (p.day, p.slot) < (p_day, p_slot))
      order by p.day desc, p.slot desc limit 6) q));
end $$;

-- 전에 '남기지 않기'를 고른 회원에게 바뀐 규칙을 한 번 알림. 봤다고 하면(p_seen) 그 답을 지움
create or replace function public.photo_note(p_seen boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b boolean := false; begin
  if me is null then return '{"e":"login"}'; end if;
  if to_regclass('public.photo_agrees') is null then return '{"no":false}'; end if;
  if p_seen then delete from public.photo_agrees g where g.user_id = me and not g.ok;
  else b := exists(select 1 from public.photo_agrees g where g.user_id = me and not g.ok); end if;
  return jsonb_build_object('no', b);
end $$;

-- 운영자: 한 달 목록 · 한 사람 내리기(p_i = 0부터, p_n = 화면이 본 사람 수. 그사이 바뀌었으면 old) · 통째로 내리기
create or replace function public.photo_admin_list(p_month date) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  return (select coalesce(jsonb_agg(jsonb_build_object('d', p.day, 's', p.slot, 'n', jsonb_array_length(p.l)) order by p.day desc, p.slot desc), '[]') from public.photo_pics p
    where p.day >= date_trunc('month', p_month)::date and p.day < (date_trunc('month', p_month) + interval '1 month')::date);
end $$;
create or replace function public.photo_admin_pick(p_day date, p_slot text, p_i integer, p_n integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_l jsonb; begin
  perform public.chat_need_admin();
  select p.l into v_l from public.photo_pics p where p.day = p_day and p.slot = p_slot for update;
  if not found then return '{"e":"none"}'; end if;
  if jsonb_array_length(v_l) is distinct from p_n or p_i is null or p_i < 0 or p_i >= p_n then return '{"e":"old"}'; end if;
  if p_n = 1 then delete from public.photo_pics p where p.day = p_day and p.slot = p_slot;
  else update public.photo_pics p set l = v_l - p_i, solo = false where p.day = p_day and p.slot = p_slot; end if;
  return '{"ok":true}';
end $$;
create or replace function public.photo_admin_drop(p_day date, p_slot text) returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  delete from public.photo_pics p where p.day = p_day and p.slot = p_slot;
  return case when found then '{"ok":true}'::jsonb else '{"e":"none"}'::jsonb end;
end $$;

-- 2026-12-29 전의 옛 화면이 부르는 함수: 오류 없이 사진은 찍히지만 아무것도 새로 적지 않음
create or replace function public.photo_official(p_keep boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
begin return public.photo_people();
end $$;
create or replace function public.photo_agree(p_ok boolean default null) returns jsonb language plpgsql security definer set search_path = '' as $$
begin return '{"ok":false}';
end $$;
create or replace function public.photo_late(p_t text, p_m text) returns jsonb language plpgsql security definer set search_path = '' as $$
begin return '{"e":"none"}';
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace
      and p.proname in ('photo_take','photo_board','photo_note','photo_admin_list','photo_admin_pick','photo_admin_drop','photo_official','photo_agree','photo_late') loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    execute format('grant execute on function %s to authenticated', f.s);
    if f.n = 'photo_board' then execute format('grant execute on function %s to anon', f.s); end if;
  end loop; end $$;
-- 08:55 · 12:55 (한국 시각) '찍힌 회원' 표시를 모두 지움
select cron.schedule('photo-hits', '55 3,23 * * *', $$delete from public.photo_hits$$);
notify pgrst, 'reload schema';
commit;
