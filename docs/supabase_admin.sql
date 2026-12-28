-- 운영자 메뉴 (2026-12-27): 버그 신고, 지금 접속한 회원 수, 두 운영자가 같은 확인 결과를 보기
-- Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다. 먼저 supabase_chat.sql · supabase_map.sql · supabase_wish.sql을 실행해 둔 상태여야 한다.
-- 게임보다 먼저 실행한다. 옛 게임(V200까지)도 그대로 된다: 새로 붙은 값은 옛 화면이 쓰지 않고, 옛 화면이 부르던 방식도 남겨 둠.
-- 처리한 운영자는 닉네임이 아니라 번호로만 적고, 운영자 목록 함수에서만 닉네임으로 바꿔 보여 준다. 회원에게 가는 함수(cert_me·wish_mine·bug_mine)에는 없다.
-- 보관 기간은 늘지 않는다: 신고 처리 뒤 30일 · 바라는 점 1년 · 자격 결과는 회원이 지울 때까지(사진은 확인 즉시 삭제) · 버그 신고 90일.
begin;
create extension if not exists pg_cron;

-- ── 처리한 운영자 (전에 처리한 것은 비어 있음) ──
alter table public.chat_cases    add column if not exists done_by uuid references auth.users(id) on delete set null;
alter table public.certs         add column if not exists done_by uuid references auth.users(id) on delete set null;
alter table public.certs         add column if not exists ok_by   uuid references auth.users(id) on delete set null;
alter table public.wish_messages add column if not exists done_by uuid references auth.users(id) on delete set null;

-- ── 버그 신고 ── 회원만, 2~300자, 하루 5개, 사진 한 장(긴 쪽 1000px로 줄인 것, 30만 글자 = 약 220KB까지)
create table if not exists public.bug_reports (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users(id) on delete cascade,   -- 탈퇴·카카오 연결 해제 뒤 삭제 때 함께 지워짐
  nick       text not null,
  body       text not null check (char_length(body) between 2 and 300),
  img        text check (length(img) <= 300000),
  info       jsonb not null default '{}',        -- v 버전 · s 화면 크기 · m 있던 곳 · d 기기 종류(iPhone·Android·PC). 다른 값은 받지 않음
  done_at    timestamptz,
  done_by    uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now()
);
create index if not exists bug_user on public.bug_reports(user_id, created_at desc);
create index if not exists bug_time on public.bug_reports(created_at desc);
alter table public.bug_reports enable row level security;
revoke all on public.bug_reports from anon, authenticated;

-- 운영자 닉네임 (아무도 직접 못 부름)
create or replace function public.adm_nick(p uuid) returns text language sql stable security definer set search_path = '' as $$
  select case when p is not null then coalesce((select nullif(w.nick, '') from public.chat_who(p) w), '운영자') end $$;

create or replace function public.bug_send(p_body text, p_img text default null, p_info jsonb default '{}') returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); t text := btrim(coalesce(p_body, '')); w record; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  if char_length(t) < 2 then return '{"e":"short"}'; end if;
  if char_length(t) > 300 then return '{"e":"long"}'; end if;
  if p_img is not null and (length(p_img) > 300000 or left(p_img, 23) <> 'data:image/jpeg;base64,' or substr(p_img, 24) ~ '[^A-Za-z0-9+/=]') then return '{"e":"img"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('bug' || me::text, 0));
  if (select count(*) from public.bug_reports where user_id = me and created_at > now() - interval '24 hours') >= 5 then return '{"e":"many"}'; end if;
  select * into w from public.chat_who(me);
  insert into public.bug_reports(user_id, nick, body, img, info) values (me, coalesce(nullif(w.nick, ''), '다이버'), t, p_img,
    jsonb_strip_nulls(jsonb_build_object('v', left(p_info->>'v', 8), 's', left(p_info->>'s', 12), 'm', left(p_info->>'m', 20), 'd', case when p_info->>'d' in ('iPhone','Android','PC') then p_info->>'d' end)));
  return '{"ok":true}';
end $$;
-- 내가 보낸 신고 (최근 20개, 사진은 붙였는지만)
create or replace function public.bug_mine() returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('t', body, 'at', created_at, 'p', pic, 'ok', done_at is not null) order by created_at desc), '[]')
  from (select body, created_at, done_at, img is not null as pic from public.bug_reports where user_id = auth.uid() order by created_at desc limit 20) q $$;
-- 운영자: 목록 (사진은 누를 때만 따로 받음)
create or replace function public.bug_admin_list(p_done boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'n', nick, 't', body, 'at', created_at, 'i', info, 'p', pic, 'ok', done_at, 'by', public.adm_nick(done_by)) order by case when p_done then done_at end desc nulls last, created_at desc), '[]')
    from (select id, nick, body, created_at, info, img is not null as pic, done_at, done_by from public.bug_reports where (done_at is not null) = coalesce(p_done, false)
      order by case when p_done then done_at end desc nulls last, created_at desc limit 200) q),
    'wait', (select count(*) from public.bug_reports where done_at is null));
end $$;
create or replace function public.bug_admin_img(p_id bigint) returns text language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select img from public.bug_reports where id = p_id); end $$;
-- 확인함 / 다시 확인 안 함으로. 다른 운영자가 먼저 확인했으면 그대로 두고 알려 줌
create or replace function public.bug_admin_done(p_id bigint, p_ok boolean default true) returns jsonb language plpgsql security definer set search_path = '' as $$
declare r public.bug_reports; begin
  perform public.chat_need_admin();
  if not coalesce(p_ok, true) then update public.bug_reports set done_at = null, done_by = null where id = p_id; return '{"ok":true}'; end if;
  update public.bug_reports set done_at = now(), done_by = auth.uid() where id = p_id and done_at is null;
  if found then return '{"ok":true}'; end if;
  select * into r from public.bug_reports where id = p_id;
  if not found then return '{"e":"none"}'; end if;
  return jsonb_build_object('e', 'done', 'by', public.adm_nick(r.done_by), 'at', r.done_at);
end $$;
create or replace function public.bug_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.bug_reports where created_at < now() - interval '90 days' $$;
select cron.unschedule('bug-clean') where exists (select 1 from cron.job where jobname = 'bug-clean');
select cron.schedule('bug-clean', '37 4 * * *', 'select public.bug_clean()');

-- ── 지금 접속한 회원 수 ── 운영자에게만 숫자 하나. 맵에 자리를 알리는 회원(20초 안): 메인 맵과 그 위에 연 오락실·훈련·채팅 화면.
-- 클럽스트리트에 있는 회원과 비회원은 자리를 알리지 않아 빠진다. 리조트 주민은 각자의 기기에만 있어 처음부터 안 셈
create or replace function public.adm_online() returns integer language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select count(*) from public.map_here where at > now() - interval '20 seconds'); end $$;

-- ── 알림 숫자 ── 운영자에게만 ws(바라는 점)·bg(버그 신고) 확인 안 한 수를 더함
create or replace function public.chat_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('ban', public.chat_ban(auth.uid()), 'adm', public.chat_is_admin(auth.uid()),
    'rep', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.chat_cases where done_at is null) else 0 end,
    'ct', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.certs where st = 'wait') else 0 end, 'cs', public.cert_me(),
    'ws', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.wish_messages where done_at is null) else 0 end,
    'bg', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.bug_reports where done_at is null) else 0 end,
    'dm', case when public.chat_closed(auth.uid()) then 0 else public.dm_unread(auth.uid()) end,
    'gb', case when public.chat_closed(auth.uid()) then 0 else public.gb_new(auth.uid()) end,
    'bdw', case when public.cert_closed(auth.uid()) then 0 else public.bd_wait(auth.uid()) end) $$;

-- ── 신고 ── p_done: 처리한 것(30일 안, 최근 100개)
drop function if exists public.chat_admin_list();
create or replace function public.chat_admin_list(p_done boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select coalesce(jsonb_agg(q.j order by case when p_done then -extract(epoch from q.done_at) end, q.n desc, q.msg_id), '[]') from (
  select c.msg_id, c.done_at, (select count(*) from public.chat_reports r where r.msg_id = c.msg_id) n, jsonb_build_object('id', c.msg_id, 'n', c.nick, 't', c.body, 'at', c.said_at, 'done', c.done_at, 'act', c.act, 'by', public.adm_nick(c.done_by),
    'dm', c.msg_id < 0, 'map', c.msg_id >= 4000000000000000, 'sh', c.msg_id >= 1000000000000000 and c.msg_id < 2000000000000000, 'gb', c.msg_id >= 2000000000000000 and c.msg_id < 3000000000000000, 'bd', c.msg_id >= 3000000000000000 and c.msg_id < 4000000000000000, 'in', c.msg_id >= 900000000000000 and c.msg_id < 1000000000000000,
    'hid', c.msg_id < 0 or c.hid_at is not null or coalesce((select hidden from public.bd_posts p where p.id = c.msg_id - 3000000000000000), false) or coalesce((select hidden from public.gb_messages g where g.id = c.msg_id - 2000000000000000), false) or coalesce((select hidden from public.sh_messages m where m.id = c.msg_id - 1000000000000000), false) or coalesce((select hidden from public.chat_messages m where m.id = c.msg_id), false) or coalesce((select i.hidden from public.intros i where i.case_id = c.msg_id), false),
    'ctx', case when exists(select 1 from public.chat_messages m where m.id = c.msg_id) then public.chat_ctx(c.msg_id) else c.ctx end,
    'past', (select count(*) from public.chat_cases o where o.hash = c.hash and o.msg_id <> c.msg_id and o.act is distinct from 'clear'),
    'ban', (select jsonb_build_object('kind', b.kind, 'auto', b.auto, 'until', case when b.until = 'infinity' then null else b.until end) from public.chat_bans b where b.hash = c.hash and b.until > now() order by (b.kind = 'account') desc limit 1),
    'rep', (select jsonb_agg(jsonb_build_object('r', r.reason, 'n', coalesce((select w.nick from public.chat_who(r.reporter) w), '탈퇴한 회원'), 'at', r.at) order by r.id) from public.chat_reports r where r.msg_id = c.msg_id)) j
  from public.chat_cases c where (c.done_at is not null) = coalesce(p_done, false) order by c.done_at desc nulls last, c.msg_id limit case when p_done then 100 end) q); end $$;
-- p_act: clear 문제없음 / hide 말만 가리기 / chat 채팅 정지 / account 계정 정지. p_days 0 = 영구
create or replace function public.chat_admin_act(p_msg bigint, p_act text, p_days integer default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare c public.chat_cases; rs text; u timestamptz; begin
  perform public.chat_need_admin();
  if p_act is null or p_act not in ('clear','hide','chat','account') or (p_act in ('chat','account') and (p_days is null or p_days not in (0,1,7,30))) then return '{"e":"act"}'; end if;
  select * into c from public.chat_cases where msg_id = p_msg and done_at is null for update;
  if not found then   -- 다른 운영자가 먼저 처리함
    select * into c from public.chat_cases where msg_id = p_msg;
    if found then return jsonb_build_object('e', 'done', 'by', public.adm_nick(c.done_by), 'act', c.act, 'at', c.done_at); end if;
    return '{"e":"none"}'; end if;
  if p_act in ('chat','account') then
    if exists(select 1 from public.chat_admins a where public.chat_hash(a.user_id) = c.hash) then return '{"e":"admin"}'; end if;
    select reason into rs from public.chat_reports where msg_id = p_msg group by reason order by count(*) desc, min(id) limit 1;
    u := case when p_days = 0 then 'infinity'::timestamptz else now() + make_interval(days => p_days) end;
    insert into public.chat_bans(hash, nick, kind, until, reason) values (c.hash, c.nick, p_act, u, coalesce(rs, 'etc'))
      on conflict (hash, kind) do update set until = excluded.until, reason = excluded.reason, auto = false, at = now();
  end if;
  update public.chat_messages set hidden = (p_act <> 'clear') where id = p_msg;
  update public.gb_messages set hidden = (p_act <> 'clear') where id = p_msg - 2000000000000000;
  update public.sh_messages set hidden = (p_act <> 'clear') where id = p_msg - 1000000000000000;
  update public.bd_posts set hidden = (p_act <> 'clear') where id = p_msg - 3000000000000000;
  update public.intros set hidden = (p_act <> 'clear') where case_id = p_msg;   -- 한 줄 소개 (docs/supabase_intro.sql). 그사이 글을 바꿨으면 새 글은 그대로
  update public.chat_cases set done_at = now(), act = p_act, done_by = auth.uid() where msg_id = p_msg;
  -- 문제없음으로 바뀌어 자동 정지 기준에 안 맞으면 자동 정지도 풀림
  if p_act = 'clear' and not public.chat_due(c.hash) then
    delete from public.chat_bans where hash = c.hash and auto; end if;
  return '{"ok":true}';
end $$;

-- ── 자격 ── p_ok 인증한 사람 / p_done 처리한 것(최근 100개, 사진은 이미 지워져 결과만)
drop function if exists public.cert_admin_list(boolean);
create or replace function public.cert_admin_list(p_ok boolean default false, p_done boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select coalesce(jsonb_agg(q.j order by q.o), '[]') from (
  select case when p_done then -extract(epoch from c.done_at) when p_ok then -extract(epoch from c.ok_at) else extract(epoch from c.at) end o, jsonb_build_object('u', public.chat_tag(c.user_id), 'n', coalesce(w.nick, '다이버'), 'lv', w.lv, 'k', w.look, 'o', c.org, 'l', c.lvl, 'at', c.at,
    'st', c.st, 'why', c.why, 'done', c.done_at, 'by', public.adm_nick(case when p_ok then c.ok_by else c.done_by end),
    'ok', case when c.ok_org is not null then jsonb_build_object('o', c.ok_org, 'l', c.ok_lvl, 'at', c.ok_at) end) j
  from public.certs c, lateral public.chat_who(c.user_id) w where case when p_done then c.done_at is not null and c.st <> 'wait' when p_ok then c.ok_org is not null else c.st = 'wait' end order by 1 limit 100) q); end $$;
-- p_act: ok 승인 / no 돌려보내기 / cancel 승인 취소. p_at = 화면에서 본 신청 시각. 처리하면 사진을 바로 지움
create or replace function public.cert_admin_act(p_u text, p_act text, p_at timestamptz default null, p_why text default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare c public.certs; begin
  perform public.chat_need_admin();
  if p_act = 'ok' then
    update public.certs set st = 'ok', ok_org = org, ok_lvl = lvl, ok_at = now(), ok_by = auth.uid(), done_at = now(), done_by = auth.uid(), img = null, why = null where st = 'wait' and at = p_at and public.chat_tag(user_id) = p_u;
  elsif p_act = 'no' and p_why in ('blur','name','level','card','etc') then
    update public.certs set st = 'no', why = p_why, done_at = now(), done_by = auth.uid(), img = null where st = 'wait' and at = p_at and public.chat_tag(user_id) = p_u;
  elsif p_act = 'cancel' then
    update public.certs set st = case when st = 'wait' then 'wait' else 'no' end, why = case when st = 'wait' then null else 'cancel' end, done_at = case when st = 'wait' then null else now() end, done_by = auth.uid(), ok_org = null, ok_lvl = null, ok_at = null, ok_by = null where ok_org is not null and public.chat_tag(user_id) = p_u;
  else return '{"e":"act"}'; end if;
  if not found then   -- 다른 운영자가 먼저 처리했거나, 회원이 신청을 바꾸거나 지움
    select * into c from public.certs where public.chat_tag(user_id) = p_u and st <> 'wait' and done_at is not null and (p_act = 'cancel' or at = p_at);
    if found then return jsonb_build_object('e', 'done', 'by', public.adm_nick(c.done_by), 'st', c.st, 'at', c.done_at); end if;
    return '{"e":"cold"}'; end if;
  return '{"ok":true}';
end $$;
-- 신청만 취소(사진 지움) / p_all이면 인증까지 모두 지움
create or replace function public.cert_del(p_all boolean) returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_all then delete from public.certs where user_id = auth.uid(); return; end if;
  delete from public.certs where user_id = auth.uid() and st = 'wait' and ok_org is null;
  update public.certs set st = 'ok', org = ok_org, lvl = ok_lvl, img = null, done_at = ok_at, done_by = ok_by where user_id = auth.uid() and st = 'wait';
end $$;
create or replace function public.cert_clean() returns void language sql security definer set search_path = '' as $$
  update public.certs set st = 'no', why = 'late', img = null, done_at = now(), done_by = null where st = 'wait' and at < now() - interval '30 days' $$;

-- ── 바라는 점 ──
create or replace function public.wish_admin_list(p_done boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'n', nick, 't', body, 'at', created_at, 'ok', done_at, 'by', public.adm_nick(done_by)) order by case when p_done then done_at end desc nulls last, created_at desc), '[]')
    from (select * from public.wish_messages where (done_at is not null) = coalesce(p_done, false) order by case when p_done then done_at end desc nulls last, created_at desc limit 200) q),
    'wait', (select count(*) from public.wish_messages where done_at is null));
end $$;
create or replace function public.wish_admin_done(p_id bigint, p_ok boolean default true) returns jsonb language plpgsql security definer set search_path = '' as $$
declare r public.wish_messages; begin
  perform public.chat_need_admin();
  if not coalesce(p_ok, true) then update public.wish_messages set done_at = null, done_by = null where id = p_id; return '{"ok":true}'; end if;
  update public.wish_messages set done_at = now(), done_by = auth.uid() where id = p_id and done_at is null;
  if found then return '{"ok":true}'; end if;
  select * into r from public.wish_messages where id = p_id;
  if not found then return '{"e":"none"}'; end if;
  return jsonb_build_object('e', 'done', 'by', public.adm_nick(r.done_by), 'at', r.done_at);
end $$;

-- 부를 수 있는 함수만 회원에게 열기 (운영자 함수는 안에서 운영자인지 확인하고 아니면 거절)
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and (p.proname like 'bug\_%' or p.proname like 'adm\_%' or p.proname in ('chat_me','chat_admin_list','chat_admin_act','cert_admin_list','cert_admin_act','cert_del','cert_clean','wish_admin_list','wish_admin_done')) loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n not in ('adm_nick','bug_clean','cert_clean') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
notify pgrst, 'reload schema';
commit;
