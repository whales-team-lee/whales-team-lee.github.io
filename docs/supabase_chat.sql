-- 레스토랑 채팅방 · 신고 · 정지 (2026-12-17). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 대화와 정지 기록은 지워지지 않는다.
-- 표는 아무도 직접 읽거나 쓸 수 없고(권한 없음 + RLS), 아래 함수로만 다룬다. 함수는 로그인한 회원만 부를 수 있다(비회원 불가).
-- 보관: 대화 24시간 / 처리한 신고 30일 / 정지 기록은 정지가 끝날 때까지. 10분마다 자동으로 지운다.
create extension if not exists pg_cron;

create table if not exists public.chat_messages (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users(id) on delete cascade,
  nick       text not null,
  lv         integer not null,
  look       jsonb not null default '{}',
  body       text not null check (char_length(body) between 1 and 100),
  hidden     boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists chat_messages_user on public.chat_messages(user_id, created_at desc);
create index if not exists chat_messages_time on public.chat_messages(created_at);

-- 신고된 말 하나 = 한 줄. 원래 대화가 지워져도 확인할 수 있게 그 말과 앞뒤 대화를 옮겨 적어 둔다.
create table if not exists public.chat_cases (
  msg_id   bigint primary key,
  hash     text not null,                       -- 말한 사람 (카카오 회원번호를 되돌릴 수 없게 바꾼 값)
  nick     text not null,
  body     text not null,
  said_at  timestamptz not null,
  ctx      jsonb not null default '[]',
  hid_at   timestamptz,                         -- 자동으로 가려진 시각
  done_at  timestamptz,
  act      text                                 -- clear / hide / chat / account
);
create index if not exists chat_cases_hash on public.chat_cases(hash);
create table if not exists public.chat_reports (
  id       bigint generated always as identity primary key,
  msg_id   bigint not null references public.chat_cases(msg_id) on delete cascade,
  reporter uuid references auth.users(id) on delete set null,
  reason   text not null check (reason in ('abuse','sex','ad','spam','etc')),
  at       timestamptz not null default now(),
  unique (msg_id, reporter)
);
create index if not exists chat_reports_who on public.chat_reports(reporter, at);
create table if not exists public.chat_blocks (
  user_id uuid not null references auth.users(id) on delete cascade,
  target  uuid not null references auth.users(id) on delete cascade,
  nick    text not null,
  at      timestamptz not null default now(),
  primary key (user_id, target)
);
create table if not exists public.chat_bans (
  id     bigint generated always as identity primary key,
  hash   text not null,
  nick   text not null,
  kind   text not null check (kind in ('chat','account')),
  until  timestamptz not null,                  -- infinity = 영구
  reason text not null,
  auto   boolean not null default false,
  at     timestamptz not null default now(),
  unique (hash, kind)
);
create table if not exists public.chat_seen (user_id uuid primary key references auth.users(id) on delete cascade, at timestamptz not null default now());
create table if not exists public.chat_admins (user_id uuid primary key references auth.users(id) on delete cascade);
create table if not exists public.chat_salt (one boolean primary key default true check (one), salt text not null);
insert into public.chat_salt(salt) values (gen_random_uuid()::text || gen_random_uuid()::text) on conflict do nothing;

do $$ declare t text; begin
  foreach t in array array['chat_messages','chat_cases','chat_reports','chat_blocks','chat_bans','chat_seen','chat_admins','chat_salt'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop; end $$;

-- ── 안에서만 쓰는 함수 ──
-- 카카오 회원번호를 되돌릴 수 없는 값으로. 탈퇴하고 다시 가입해도 같은 값이 나와 정지가 이어진다.
create or replace function public.chat_hash(p uuid) returns text language sql stable security definer set search_path = '' as $$
  select encode(sha256(convert_to(coalesce((select 'k' || i.provider_id from auth.identities i where i.user_id = p and i.provider = 'kakao' limit 1), p::text) || (select salt from public.chat_salt), 'UTF8')), 'hex') $$;
-- 다른 사람에게 보내는 짧은 표시 (진짜 회원 번호는 보내지 않음)
create or replace function public.chat_tag(p uuid) returns text language sql stable security definer set search_path = '' as $$
  select left(encode(sha256(convert_to(p::text || 'tag' || (select salt from public.chat_salt), 'UTF8')), 'hex'), 12) $$;
create or replace function public.chat_is_admin(p uuid) returns boolean language sql stable security definer set search_path = '' as $$
  select exists(select 1 from public.chat_admins where user_id = p) $$;
-- 저장된 게임 기록에서 닉네임·레벨·얼굴만
create or replace function public.chat_who(p uuid, out nick text, out lv integer, out look jsonb) language plpgsql stable security definer set search_path = '' as $$
declare d jsonb; w jsonb; x numeric; need numeric; begin
  lv := 1; look := '{}';
  select data into d from public.player_saves where user_id = p;
  if d is null then return; end if;
  begin nick := left((d->>'wr_prof')::jsonb->>'nick', 12); exception when others then nick := null; end;
  begin
    x := coalesce((d->>'wr_exp')::numeric, 0);
    while lv < 99 loop
      need := case when lv < 10 then 100 + 30 * (lv - 1) else round(370 + 0.5 * (lv - 10) ^ 2) end;
      exit when x < need; x := x - need; lv := lv + 1;
    end loop;
  exception when others then lv := 1; end;
  begin
    w := (d->>'wr_wear')::jsonb;
    select coalesce(jsonb_object_agg(k, w->>k), '{}') into look from unnest(array['g','nh','nhc','sk']) k where (w->>k) ~ '^[a-z0-9_]{1,20}$';
  exception when others then look := '{}'; end;
end $$;
create or replace function public.chat_ban(p uuid, p_kind text default null) returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('kind', b.kind, 'until', case when b.until = 'infinity' then null else b.until end, 'reason', b.reason)
  from public.chat_bans b where b.hash = public.chat_hash(p) and b.until > now() and (p_kind is null or b.kind = p_kind)
  order by (b.kind = 'account') desc, b.until desc limit 1 $$;
create or replace function public.chat_ctx(p_msg bigint) returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'n', nick, 't', body, 'at', created_at) order by id), '[]') from (
    (select id, nick, body, created_at from public.chat_messages where id <  p_msg order by id desc limit 5) union all
    (select id, nick, body, created_at from public.chat_messages where id >= p_msg order by id limit 6)) q $$;
create or replace function public.chat_bad(p text) returns boolean language sql immutable set search_path = '' as $$
  select regexp_replace(lower(p), '[^가-힣ㄱ-ㅎㅏ-ㅣa-z ]', '', 'g') ~
   '((^|[^다])시발($|[^점])|씨발|씨빨|시빨|씨팔|쉬발|ㅅㅂ|ㅆㅂ|병신|븅신|ㅂㅅ|ㅄ|개새|좆|존나|지랄|ㅈㄹ|씹새|씹년|씹놈|씹할|썅|쌍년|쌍놈|창녀|섹스|니애미|니에미|느금마|엠창|미친놈|미친년|fuck|shit|bitch)' $$;
create or replace function public.chat_link(p text) returns boolean language sql immutable set search_path = '' as $$
  select lower(p) ~ '(https?:|www\.|[a-z0-9가-힣-]\.(com|net|org|kr|io|me|gg|ly|co|shop|xyz|link|site|app|info|biz|top|tv)($|[^a-z])|01[016789][^0-9가-힣a-z]{0,3}[0-9]{3,4}[^0-9가-힣a-z]{0,3}[0-9]{4})' $$;
create or replace function public.chat_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.chat_messages where created_at < now() - interval '24 hours';
  delete from public.chat_cases where done_at < now() - interval '30 days';
  delete from public.chat_bans where until < now();
  delete from public.chat_seen where at < now() - interval '1 hour'; $$;

-- 모든 회원에게 여는 날. 그 전에는 운영자만 들어갈 수 있다 (개인정보 처리방침 변경 공지 7일)
create or replace function public.chat_closed(p uuid) returns boolean language sql stable security definer set search_path = '' as $$
  select now() < timestamptz '2026-12-25 00:00+09' and not public.chat_is_admin(p) $$;

-- ── 회원이 부르는 함수 ──
-- 내 상태: 정지, 운영자인지, 처리 안 한 신고 수
create or replace function public.chat_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('ban', public.chat_ban(auth.uid()), 'adm', public.chat_is_admin(auth.uid()),
    'rep', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.chat_cases where done_at is null) else 0 end) $$;

create or replace function public.chat_list(p_me uuid, p_after bigint, p_before bigint, p_n integer) returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'u', public.chat_tag(user_id), 'me', user_id = p_me, 'n', nick, 'lv', lv, 'k', look, 't', body, 'at', created_at, 'adm', public.chat_is_admin(user_id)) order by id), '[]')
  from (select * from public.chat_messages m
    where not m.hidden and m.created_at > now() - interval '24 hours' and (m.id > coalesce(p_after, 0) or (p_after is not null and m.created_at > now() - interval '10 seconds')) and (p_before is null or m.id < p_before)
      and not exists(select 1 from public.chat_blocks b where b.user_id = p_me and b.target = m.user_id)
      and not exists(select 1 from public.chat_reports r where r.reporter = p_me and r.msg_id = m.id)
    order by m.id desc limit p_n) q $$;

-- 새 말 받기. 몇 초마다 부른다. p_after가 없으면 최근 100개
create or replace function public.chat_poll(p_after bigint default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; begin
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  insert into public.chat_seen(user_id) values (me) on conflict (user_id) do update set at = now();
  return jsonb_build_object('msgs', public.chat_list(me, p_after, null, 100),
    'gone', (select coalesce(jsonb_agg(id), '[]') from public.chat_messages where hidden and created_at > now() - interval '24 hours'),
    'on', (select count(*) from public.chat_seen where at > now() - interval '20 seconds'),
    'now', now(),
    'rep', case when public.chat_is_admin(me) then (select count(*) from public.chat_cases where done_at is null) end);
end $$;
create or replace function public.chat_old(p_before bigint) returns jsonb language sql stable security definer set search_path = '' as $$
  select case when public.chat_ban(auth.uid()) is null and not public.chat_closed(auth.uid()) then public.chat_list(auth.uid(), null, p_before, 50) else '[]' end $$;

create or replace function public.chat_send(p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; w record; t text := btrim(regexp_replace(coalesce(p_body, ''), '\s+', ' ', 'g')); n bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('chat' || me::text, 0));
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('e', 'ban', 'ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if t = '' then return '{"e":"empty"}'; end if;
  if char_length(t) > 100 then return '{"e":"long"}'; end if;
  w := public.chat_who(me);
  if w.nick is null then return '{"e":"nick"}'; end if;
  if w.lv < 6 and not public.chat_is_admin(me) then return '{"e":"level"}'; end if;
  if public.chat_bad(t) then return '{"e":"bad"}'; end if;
  if public.chat_link(t) then return '{"e":"link"}'; end if;
  if exists(select 1 from public.chat_messages where user_id = me and created_at > now() - interval '1 minute' and lower(body) = lower(t)) then return '{"e":"dup"}'; end if;
  if (select count(*) from public.chat_messages where user_id = me and created_at > now() - interval '10 seconds') >= 5 then return '{"e":"fast"}'; end if;
  insert into public.chat_messages(user_id, nick, lv, look, body) values (me, w.nick, w.lv, w.look, t) returning id into n;
  return jsonb_build_object('id', n);
end $$;

create or replace function public.chat_report(p_msg bigint, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.chat_messages; c public.chat_cases; h text; adm boolean := public.chat_is_admin(me); begin
  if me is null or public.chat_ban(me) is not null or public.chat_closed(me) then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  select * into m from public.chat_messages where id = p_msg for update;
  if not found or m.user_id = me then return '{"e":"none"}'; end if;
  if exists(select 1 from public.chat_reports where msg_id = p_msg and reporter = me) then return '{"ok":true}'; end if;
  if not adm and (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  h := public.chat_hash(m.user_id);
  insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (m.id, h, m.nick, m.body, m.created_at, public.chat_ctx(m.id))
    on conflict (msg_id) do update set ctx = excluded.ctx returning * into c;
  insert into public.chat_reports(msg_id, reporter, reason) values (m.id, me, p_reason);
  -- 서로 다른 3명(운영자는 혼자서도)이 신고하면 가림. 운영자가 문제없다고 한 말은 다시 가리지 않음
  if c.act is null and not m.hidden and (adm or (select count(*) from public.chat_reports where msg_id = m.id) >= 3) then
    update public.chat_messages set hidden = true where id = m.id;
    if not adm then
      perform pg_advisory_xact_lock(hashtextextended('case' || h, 0));
      update public.chat_cases set hid_at = now() where msg_id = m.id;
      -- 하루에 3개가 가려지면 24시간 채팅 정지
      if not public.chat_is_admin(m.user_id) and (select count(*) from public.chat_cases where hash = h and hid_at > now() - interval '24 hours' and act is distinct from 'clear') >= 3 then
        insert into public.chat_bans(hash, nick, kind, until, reason, auto) values (h, m.nick, 'chat', now() + interval '24 hours', p_reason, true)
          on conflict (hash, kind) do update set until = excluded.until, reason = excluded.reason, auto = true, at = now() where chat_bans.until < excluded.until;
      end if;
    end if;
  end if;
  return '{"ok":true}';
end $$;

create or replace function public.chat_block(p_msg bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.chat_messages; begin
  select * into m from public.chat_messages where id = p_msg;
  if not found or m.user_id = me then return '{"e":"none"}'; end if;
  insert into public.chat_blocks(user_id, target, nick) values (me, m.user_id, m.nick) on conflict do nothing;
  return jsonb_build_object('u', public.chat_tag(m.user_id));
end $$;
create or replace function public.chat_blocked() returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('u', public.chat_tag(target), 'n', nick) order by at desc), '[]') from public.chat_blocks where user_id = auth.uid() $$;
create or replace function public.chat_unblock(p_u text) returns void language sql security definer set search_path = '' as $$
  delete from public.chat_blocks where user_id = auth.uid() and public.chat_tag(target) = p_u $$;

-- ── 운영자만 ── (아닌 사람이 부르면 오류)
create or replace function public.chat_need_admin() returns void language plpgsql stable security definer set search_path = '' as $$
begin if not coalesce(public.chat_is_admin(auth.uid()), false) then raise exception 'admin only' using errcode = '42501'; end if; end $$;
create or replace function public.chat_admin_list() returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select coalesce(jsonb_agg(q.j order by q.n desc, q.msg_id), '[]') from (
  select c.msg_id, (select count(*) from public.chat_reports r where r.msg_id = c.msg_id) n, jsonb_build_object('id', c.msg_id, 'n', c.nick, 't', c.body, 'at', c.said_at,
    'hid', c.hid_at is not null or coalesce((select hidden from public.chat_messages m where m.id = c.msg_id), false),
    'ctx', case when exists(select 1 from public.chat_messages m where m.id = c.msg_id) then public.chat_ctx(c.msg_id) else c.ctx end,
    'past', (select count(*) from public.chat_cases o where o.hash = c.hash and o.msg_id <> c.msg_id and o.act is distinct from 'clear'),
    'ban', (select jsonb_build_object('kind', b.kind, 'auto', b.auto, 'until', case when b.until = 'infinity' then null else b.until end) from public.chat_bans b where b.hash = c.hash and b.until > now() order by (b.kind = 'account') desc limit 1),
    'rep', (select jsonb_agg(jsonb_build_object('r', r.reason, 'n', coalesce((select w.nick from public.chat_who(r.reporter) w), '탈퇴한 회원'), 'at', r.at) order by r.id) from public.chat_reports r where r.msg_id = c.msg_id)) j
  from public.chat_cases c where c.done_at is null) q); end $$;
-- p_act: clear 문제없음 / hide 말만 가리기 / chat 채팅 정지 / account 계정 정지. p_days 0 = 영구
create or replace function public.chat_admin_act(p_msg bigint, p_act text, p_days integer default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare c public.chat_cases; rs text; u timestamptz; begin
  perform public.chat_need_admin();
  if p_act is null or p_act not in ('clear','hide','chat','account') or (p_act in ('chat','account') and (p_days is null or p_days not in (0,1,7,30))) then return '{"e":"act"}'; end if;
  select * into c from public.chat_cases where msg_id = p_msg and done_at is null for update;
  if not found then return '{"e":"none"}'; end if;
  if p_act in ('chat','account') then
    if exists(select 1 from public.chat_admins a where public.chat_hash(a.user_id) = c.hash) then return '{"e":"admin"}'; end if;
    select reason into rs from public.chat_reports where msg_id = p_msg group by reason order by count(*) desc, min(id) limit 1;
    u := case when p_days = 0 then 'infinity'::timestamptz else now() + make_interval(days => p_days) end;
    insert into public.chat_bans(hash, nick, kind, until, reason) values (c.hash, c.nick, p_act, u, coalesce(rs, 'etc'))
      on conflict (hash, kind) do update set until = excluded.until, reason = excluded.reason, auto = false, at = now();
  end if;
  update public.chat_messages set hidden = (p_act <> 'clear') where id = p_msg;
  update public.chat_cases set done_at = now(), act = p_act where msg_id = p_msg;
  -- 문제없음으로 바뀌어 가려진 말이 3개가 안 되면 자동 정지도 풀림
  if p_act = 'clear' and (select count(*) from public.chat_cases where hash = c.hash and hid_at > now() - interval '24 hours' and act is distinct from 'clear') < 3 then
    delete from public.chat_bans where hash = c.hash and auto; end if;
  return '{"ok":true}';
end $$;
create or replace function public.chat_admin_bans() returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'n', nick, 'kind', kind, 'until', case when until = 'infinity' then null else until end, 'reason', reason, 'auto', auto, 'at', at) order by at desc), '[]') from public.chat_bans where until > now()); end $$;
create or replace function public.chat_admin_unban(p_id bigint) returns void language plpgsql security definer set search_path = '' as $$
begin perform public.chat_need_admin(); delete from public.chat_bans where id = p_id; end $$;

-- 계정이 정지된 동안에는 게임 기록도 저장할 수 없게 (본인 것만 묻는 함수)
create or replace function public.account_ok() returns boolean language sql stable security definer set search_path = '' as $$
  select public.chat_ban(auth.uid(), 'account') is null $$;
drop policy if exists "account ok insert" on public.player_saves;
drop policy if exists "account ok update" on public.player_saves;
create policy "account ok insert" on public.player_saves as restrictive for insert to authenticated with check ((select public.account_ok()));
create policy "account ok update" on public.player_saves as restrictive for update to authenticated using ((select public.account_ok()));

-- 부를 수 있는 함수만 회원에게 열기
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and (p.proname like 'chat\_%' or p.proname = 'account_ok') loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('chat_me','chat_poll','chat_old','chat_send','chat_report','chat_block','chat_blocked','chat_unblock','chat_admin_list','chat_admin_act','chat_admin_bans','chat_admin_unban','account_ok') then
      execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;

-- 10분마다 지난 것 지우기
select cron.schedule('chat-clean', '*/10 * * * *', 'select public.chat_clean()');
