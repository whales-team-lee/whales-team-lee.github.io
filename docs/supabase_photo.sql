-- 공식 단체사진 회사 보관 (2026-12-28). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 남는다.
-- 먼저 supabase_chat.sql · supabase_map.sql · supabase_unlink.sql을 실행해 둔 상태여야 한다. 게임보다 먼저 실행한다(옛 게임은 이 함수를 부르지 않아 그대로 된다).
-- 사진(그림)은 서버에 두지 않고 다시 그릴 기록만 둔다: 날짜, 오전·오후, 참여 회원, 그때 닉네임과 차림. 하루 최대 2장(08:50 · 12:50).
--  · 처음 한 번 '앨범에 남길까요?'를 묻고 답과 답한 시각을 둔다(photo_agrees). '남기기'인 회원만 적는다. 답이 없으면 '남기지 않기'와 같다
--  · 누가 적히나: '남기기'이고 안내와 3·2·1을 본 회원의 화면이 photo_official(true)을 부르고, 서버가 '남기기인가 · 지금 공식 시간인가 · 그 회원이 정말 스팟 안에 있나'를 다시 확인해 그 회원 한 명을 적는다.
--    화면이 보낸 닉네임·차림은 쓰지 않는다. 비회원과 리조트 주민은 처음부터 빠진다
--  · 찍은 뒤에 고르기: 적지 않은 회원에게는 아무것도 적지 않고 확인표(회원·회차·그때 닉네임과 차림·끝나는 시각)만 그 휴대폰에 돌려준다. 서버만 아는 값(photo_key)으로 도장을 찍어 고치거나 남에게 줄 수 없다.
--    찍고 10분 안에 사진 화면에서 '남기기'를 누르면 photo_late가 도장·회원·시각을 확인한 뒤 그 사진부터 적는다. 스팟에 없던 사람은 확인표가 없어 끼어들 수 없다
--    확인표에는 그때의 답 번호(ver)도 적는다: 확인표를 준 뒤 '남기지 않기'를 고르거나(다시 고른 것도) 사진에서 나를 빼면 번호가 올라가, 그 뒤 답이 '남기기'로 바뀌어도 그 전 확인표로는 적지 않는다
--  · 여러 명이 찍어도 한 회차에 한 사람 한 줄. 늦게 적힌 회원은 뒤에 붙는다
--  · '남기기'인 회원이 2명 이상일 때만 남긴다: 한 명뿐인 회차는 09:05 · 13:05에 지운다(photo_clean, 찍은 뒤 고르는 10분이 지난 다음)
--  · 보관 기간: 회원이 탈퇴하거나 빼 달라고 할 때까지. 그 회원의 줄만 지우면 남은 사람으로 다시 그려진다
begin;
create extension if not exists pg_cron;
create table if not exists public.photo_shots (
  day     date not null,
  slot    text not null check (slot in ('am','pm')),
  user_id uuid not null references auth.users(id) on delete cascade,   -- 탈퇴·카카오 연결 해제 뒤 삭제 때 함께 지워짐
  nick    text not null,
  look    jsonb not null default '{}',                                 -- 그때 차림 (map_here.look: 서버가 검사한 값)
  at      timestamptz not null default clock_timestamp(),              -- 줄 순서
  primary key (day, slot, user_id)
);
create index if not exists photo_shots_user on public.photo_shots(user_id, day desc, slot desc);
alter table public.photo_shots enable row level security;
revoke all on public.photo_shots from anon, authenticated;

-- 남길지 답 (처음 한 번 묻고, 사진 스팟 › 공식 사진 보기에서 바꿈). 줄이 없으면 아직 답하지 않은 것
create table if not exists public.photo_agrees (
  user_id uuid primary key references auth.users(id) on delete cascade,
  ok      boolean not null,
  at      timestamptz not null default now(),                            -- 지금 답을 고른 때. '남기지 않기'는 다시 골라도 새 때로 바뀜
  ver     integer not null default 1,                                    -- '남기지 않기'를 고르거나 사진에서 나를 뺄 때마다 1씩 오름('남기기'는 안 올림). 확인표의 번호와 다르면 그 확인표는 못 씀
  out_at  timestamptz                                                    -- 마지막으로 사진에서 나를 뺀 때
);
alter table public.photo_agrees add column if not exists ver integer not null default 1;
alter table public.photo_agrees add column if not exists out_at timestamptz;
alter table public.photo_agrees enable row level security;
revoke all on public.photo_agrees from anon, authenticated;
-- 답 읽기(p_ok 없이) · 답하기. '남기지 않기'로 바꿔도 지난 사진은 그대로 두고, 지우는 것은 photo_out
create or replace function public.photo_agree(p_ok boolean default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); begin
  if me is null then return '{"e":"login"}'; end if;
  if p_ok is not null then
    insert into public.photo_agrees as a (user_id, ok, ver) values (me, p_ok, case when p_ok then 1 else 2 end)
      on conflict (user_id) do update set ok = excluded.ok, at = clock_timestamp(), ver = a.ver + case when excluded.ok then 0 else 1 end where a.ok <> excluded.ok or not excluded.ok;   -- '남기지 않기'를 다시 고른 것도 새 거절: 전에 준 확인표를 못 쓰게
  end if;
  return jsonb_build_object('ok', (select ok from public.photo_agrees where user_id = me));
end $$;

-- 확인표에 찍는 도장: 비밀 값은 이 문장을 처음 실행할 때 서버 안에서 만들어지고, 다시 실행해도 바뀌지 않는다. 화면·저장소에는 없고 회원은 읽을 수 없다
create table if not exists public.photo_key (one boolean primary key default true check (one), k text not null);
insert into public.photo_key(k) values (gen_random_uuid()::text || gen_random_uuid()::text) on conflict do nothing;
alter table public.photo_key enable row level security;
revoke all on public.photo_key from public, anon, authenticated;
create or replace function public.photo_mac(p text) returns text language sql stable security definer set search_path = '' as $$
  select encode(sha256(convert_to(k || encode(sha256(convert_to(k || p, 'UTF8')), 'hex'), 'UTF8')), 'hex') from public.photo_key $$;

-- 공식 시간이면 am/pm, 아니면 null (화면의 3·2·1과 시계 차이만큼 앞뒤를 조금 넉넉히)
create or replace function public.photo_slot() returns text language sql stable security definer set search_path = '' as $$
  select case when t >= time '08:49:50' and t < time '08:51:30' then 'am' when t >= time '12:49:50' and t < time '12:51:30' then 'pm' end
  from (select (now() at time zone 'Asia/Seoul')::time t) q $$;

-- 공식 시간에 찍기: 지금 스팟에 있는 사람 목록(photo_people)을 돌려주고, '남기기'면 나를 적는다 → 전에 부르던 photo_people 대신이라 요청 수는 같다
-- p_keep = 이 화면이 '남기기'로 알고 보관 안내를 보여 줬는지. 아니면 '남기기'라도 적지 않는다(다른 휴대폰에서 막 바꾼 답은 안내를 못 봤으므로). 적지 않은 회원에게는 확인표 tk
create or replace function public.photo_official(p_keep boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); s text := public.photo_slot(); r jsonb := public.photo_people(); d date := (now() at time zone 'Asia/Seoul')::date; a boolean; v integer; o timestamptz; h record; x bigint; t text; begin
  -- photo_people은 내가 스팟 안에 있을 때만 나를 목록에 넣는다
  if me is null or s is null or coalesce(jsonb_array_length(r->'l'), 0) = 0 then return r; end if;
  select g.ok, g.ver, g.out_at into a, v, o from public.photo_agrees g where g.user_id = me for share;   -- 적는 동안 다른 휴대폰이 답을 바꾸지 못하게 (바꾸는 중이면 그 답을 기다려 읽음)
  if a and p_keep and coalesce(o < now() - interval '2 minutes', true) then   -- 방금(이 촬영 시간 안에) 나를 뺐으면 저절로 다시 적지 않고 확인표를 줘 사진 화면에서 물음
    insert into public.photo_shots(day, slot, user_id, nick, look) select d, s, m.user_id, m.nick, m.look from public.map_here m where m.user_id = me on conflict do nothing;
    return r;
  end if;
  select m.nick, m.look into h from public.map_here m where m.user_id = me;
  if not found or exists(select 1 from public.photo_shots p where p.day = d and p.slot = s and p.user_id = me) then return r; end if;
  x := floor(extract(epoch from now()))::bigint + 600;
  t := jsonb_build_object('u', me, 'd', d, 's', s, 'n', h.nick, 'k', h.look, 'x', x, 'a', coalesce(v, 1))::text;
  return r || jsonb_build_object('tk', jsonb_build_object('t', t, 'm', public.photo_mac(t)), 'ok', a);
end $$;

-- 찍은 뒤 '남기기': 확인표가 맞으면 그 사진부터 적고 답도 '남기기'로 둔다. 답을 잃어 다시 불러도 한 줄. 회원 번호와 끝나는 시각은 모두 서버가 봄
create or replace function public.photo_late(p_t text, p_m text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); j jsonb; v_ok boolean; v integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if p_t is null or p_m is null or octet_length(p_t) > 9000 or public.photo_mac(p_t) is distinct from p_m then return '{"e":"none"}'; end if;   -- 도장이 맞은 뒤에만 내용을 읽음
  j := p_t::jsonb;
  if (j->>'u')::uuid is distinct from me then return '{"e":"none"}'; end if;
  if extract(epoch from now()) > (j->>'x')::bigint then return '{"e":"late"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  -- 탈퇴했거나 카카오 연결을 끊은 회원
  if not exists(select 1 from auth.users a left join public.kakao_unlinks k on k.user_id = a.id where a.id = me and (k.user_id is null or a.last_sign_in_at > k.at)) then return '{"e":"none"}'; end if;
  insert into public.photo_agrees (user_id, ok, at) values (me, true, clock_timestamp()) on conflict (user_id) do nothing;   -- 처음 고르는 회원
  select g.ok, g.ver into v_ok, v from public.photo_agrees g where g.user_id = me for update;
  if v is distinct from (j->>'a')::integer then return jsonb_build_object('e', 'no', 'ok', v_ok); end if;   -- 확인표를 준 뒤에 '남기지 않기'를 골랐거나 나를 뺐음 (지금 답이 '남기기'여도)
  if not v_ok then update public.photo_agrees g set ok = true, at = clock_timestamp() where g.user_id = me; end if;   -- 번호는 그대로: 답을 잃고 다시 불러도 같은 확인표로 됨
  insert into public.photo_shots(day, slot, user_id, nick, look) values ((j->>'d')::date, j->>'s', me, j->>'n', coalesce(j->'k', '{}')) on conflict do nothing;
  return '{"ok":true}';
end $$;

-- 한 회차의 사람들. 카카오 연결을 끊은 회원은 보관 기간(30일) 중에도 바로 빠지고, 다시 로그인하면 돌아온다. 차단한 사람은 나에게 안 보임(운영자 화면은 모두)
create or replace function public.photo_rows(p_day date, p_slot text, p_me uuid) returns setof public.photo_shots language sql stable security definer set search_path = '' as $$
  select p.* from public.photo_shots p where p.day = p_day and p.slot = p_slot
    and not exists(select 1 from public.kakao_unlinks k join auth.users a on a.id = k.user_id where k.user_id = p.user_id and coalesce(a.last_sign_in_at, '-infinity') <= k.at)
    and (p_me is null or not exists(select 1 from public.chat_blocks b where b.user_id = p_me and b.target = p.user_id))
  order by p.at, p.user_id $$;

-- 사진을 볼 수 없는 회원: 정지된 회원 · 카카오 연결을 끊은 뒤 다시 로그인하지 않은 회원 (방명록·쪽지·한 줄 소개와 같은 기준). 나를 빼는 것(photo_out)은 막지 않음
create or replace function public.photo_no(p uuid) returns jsonb language sql stable security definer set search_path = '' as $$
  select case when p is null then '{"e":"login"}'::jsonb when public.chat_ban(p, 'account') is not null then '{"e":"ban"}'::jsonb
    when exists(select 1 from public.kakao_unlinks k join auth.users a on a.id = k.user_id where k.user_id = p and coalesce(a.last_sign_in_at, '-infinity') <= k.at) then '{"e":"login"}'::jsonb end $$;

-- 내가 나온 공식 사진 목록 (30개씩, p_day·p_slot보다 앞의 것)과 내 답(ok)
create or replace function public.photo_mine(p_day date default null, p_slot text default null) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); bad jsonb := public.photo_no(auth.uid()); begin
  if bad is not null then return bad; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('d', q.day, 's', q.slot, 'n', (select count(*) from public.photo_rows(q.day, q.slot, me))) order by q.day desc, q.slot desc), '[]')
    from (select m.day, m.slot from public.photo_shots m where m.user_id = me and (p_day is null or (m.day, m.slot) < (p_day, p_slot))
      order by m.day desc, m.slot desc limit 30) q),
    'ok', (select ok from public.photo_agrees where user_id = me));
end $$;

-- 한 장 다시 그리기: 내가 나온 회차만
create or replace function public.photo_shot(p_day date, p_slot text) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); bad jsonb := public.photo_no(auth.uid()); begin
  if bad is not null then return bad; end if;
  if not exists(select 1 from public.photo_shots where day = p_day and slot = p_slot and user_id = me) then return '{"e":"none"}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('n', r.nick, 'k', r.look) order by r.at, r.user_id), '[]') from public.photo_rows(p_day, p_slot, me) r));
end $$;

-- 나를 빼기: 닉네임·차림·회원 번호가 바로 지워지고, 답(남기기·남기지 않기)은 그대로 둔 채 번호만 올려 전에 준 확인표로 다시 적히지 않는다. 잠그는 순서는 늘 답 줄 → 사진 줄. 날짜를 비우면 모든 공식 사진에서
create or replace function public.photo_out(p_day date default null, p_slot text default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); n integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if (p_day is null) <> (p_slot is null) then return '{"e":"none"}'; end if;
  update public.photo_agrees g set ver = g.ver + 1, out_at = clock_timestamp() where g.user_id = me;
  delete from public.photo_shots where user_id = me and (p_day is null or (day = p_day and slot = p_slot));
  get diagnostics n = row_count;
  return jsonb_build_object('ok', true, 'n', n);
end $$;

-- 운영자: 한 달 목록 · 한 장 · 본인이 이메일로 부탁했을 때 빼기 (u = chat_tag, 회원 번호는 보내지 않음)
create or replace function public.photo_admin_list(p_month date) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  return (select coalesce(jsonb_agg(jsonb_build_object('d', q.day, 's', q.slot, 'n', (select count(*) from public.photo_rows(q.day, q.slot, null))) order by q.day desc, q.slot desc), '[]')
    from (select distinct day, slot from public.photo_shots where day >= date_trunc('month', p_month)::date and day < (date_trunc('month', p_month) + interval '1 month')::date) q);
end $$;
create or replace function public.photo_admin_shot(p_day date, p_slot text) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('n', r.nick, 'k', r.look, 'u', public.chat_tag(r.user_id)) order by r.at, r.user_id), '[]') from public.photo_rows(p_day, p_slot, null) r));
end $$;
create or replace function public.photo_admin_out(p_day date, p_slot text, p_u text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare o uuid; begin
  perform public.chat_need_admin();
  select p.user_id into o from public.photo_shots p where p.day = p_day and p.slot = p_slot and public.chat_tag(p.user_id) = p_u;
  if o is null then return '{"e":"none"}'; end if;
  update public.photo_agrees g set ver = g.ver + 1, out_at = clock_timestamp() where g.user_id = o;
  delete from public.photo_shots p where p.day = p_day and p.slot = p_slot and p.user_id = o;
  return case when found then '{"ok":true}'::jsonb else '{"e":"none"}'::jsonb end;
end $$;

-- 한 명뿐인 회차 지우기: 방금 찍은 것만 봄(나중에 여럿이 빠져 한 명 남은 옛 사진은 지우지 않음). 찍은 뒤 고르는 10분(늦어도 09:01:30)이 지난 09:05 · 13:05 (한국 시각)
create or replace function public.photo_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.photo_shots p where p.at > now() - interval '25 minutes' and not exists(select 1 from public.photo_shots o where o.day = p.day and o.slot = p.slot and o.user_id <> p.user_id) $$;
-- 이름이 photo-clean인 예약을 모두 지우고 하나만 다시 둔다(옛 시각이 함께 남지 않게)
select cron.unschedule(jobid) from cron.job where jobname = 'photo-clean';
select cron.schedule('photo-clean', '5 0,4 * * *', 'select public.photo_clean()');

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace
      and p.proname in ('photo_slot','photo_rows','photo_mac','photo_no','photo_agree','photo_official','photo_late','photo_mine','photo_shot','photo_out','photo_admin_list','photo_admin_shot','photo_admin_out','photo_clean') loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n not in ('photo_slot','photo_rows','photo_mac','photo_no','photo_clean') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
notify pgrst, 'reload schema';
commit;
