-- 레스토랑 채팅방 · 쪽지 · 방명록 · 외치기 · 신고 · 정지 (2026-12-17, 방명록 12-18). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 대화·방명록·정지 기록은 지워지지 않는다.
-- 표는 아무도 직접 읽거나 쓸 수 없고(권한 없음 + RLS), 아래 함수로만 다룬다. 함수는 로그인한 회원만 부를 수 있다(비회원 불가).
-- 보관: 채팅방 대화·외치기 24시간 / 쪽지 30일 / 방명록 글은 지울 때까지 / 처리한 신고 30일 / 정지 기록은 정지가 끝날 때까지. 10분마다 자동으로 지운다.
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
create table if not exists public.dm_messages (
  id         bigint generated always as identity primary key,
  sender     uuid not null references auth.users(id) on delete cascade,
  recipient  uuid not null references auth.users(id) on delete cascade,
  nick       text not null,
  body       text not null check (char_length(body) between 1 and 200),
  created_at timestamptz not null default now(),
  read_at    timestamptz,
  hidden     boolean not null default false,    -- 신고되어 받은 사람에게 안 보임
  del_s      boolean not null default false,    -- 보낸 사람이 자기 쪽지함에서 지움
  del_r      boolean not null default false     -- 받은 사람이 자기 쪽지함에서 지움
);
create index if not exists dm_s on public.dm_messages(sender, recipient, id desc);
create index if not exists dm_r on public.dm_messages(recipient, sender, id desc);
create table if not exists public.dm_off (user_id uuid primary key references auth.users(id) on delete cascade);
-- 방명록 (2026-12-18). 주인이나 쓴 사람이 지울 때까지, 또는 탈퇴할 때까지 남음
create table if not exists public.gb_messages (
  id         bigint generated always as identity primary key,
  owner      uuid not null references auth.users(id) on delete cascade,
  writer     uuid not null references auth.users(id) on delete cascade,
  nick       text not null,
  lv         integer not null,
  look       jsonb not null default '{}',
  body       text not null check (char_length(body) between 1 and 60),
  hidden     boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists gb_o on public.gb_messages(owner, id desc);
create index if not exists gb_w on public.gb_messages(writer, created_at desc);
-- 닉네임으로 찾기 위한 목록. 게임 기록을 저장할 때 저절로 맞춰짐 (아래 gb_sync)
create table if not exists public.gb_who (
  user_id uuid primary key references auth.users(id) on delete cascade,
  tag     text not null unique,
  nick    text,                                 -- 욕설·링크가 든 닉네임은 비워 두어 찾기에 안 나옴
  off     boolean not null default false,       -- 방명록 받지 않기
  seen    bigint not null default 0             -- 주인이 마지막으로 본 글
);
create table if not exists public.chat_seen (user_id uuid primary key references auth.users(id) on delete cascade, at timestamptz not null default now());
create table if not exists public.chat_admins (user_id uuid primary key references auth.users(id) on delete cascade);
create table if not exists public.chat_salt (one boolean primary key default true check (one), salt text not null);
insert into public.chat_salt(salt) values (gen_random_uuid()::text || gen_random_uuid()::text) on conflict do nothing;

-- 외치기 (2026-12-18): 맵 위 줄에 모두에게 보이는 한마디. 하나가 15초씩, 겹치면 차례로
create table if not exists public.sh_messages (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users(id) on delete cascade,
  nick       text not null,
  lv         integer not null,
  look       jsonb not null default '{}',
  body       text not null check (char_length(body) between 1 and 40),
  hidden     boolean not null default false,
  start_at   timestamptz not null,
  created_at timestamptz not null default now()
);
create index if not exists sh_s on public.sh_messages(start_at desc);

do $$ declare t text; begin
  foreach t in array array['sh_messages','chat_messages','chat_cases','chat_reports','chat_blocks','chat_bans','chat_seen','chat_admins','chat_salt','dm_messages','dm_off','gb_messages','gb_who'] loop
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
  delete from public.sh_messages where created_at < now() - interval '24 hours';
  delete from public.dm_messages where created_at < now() - interval '30 days';
  delete from public.gb_messages g using public.chat_cases c where g.hidden and c.msg_id = 2000000000000000 + g.id and c.done_at < now() - interval '30 days';
  delete from public.chat_cases where done_at < now() - interval '30 days';
  delete from public.chat_bans where until < now();
  delete from public.chat_seen where at < now() - interval '1 hour'; $$;

-- 하루에 채팅방 말 3개가 가려졌거나, 서로 다른 3명이 쪽지를 신고했는지
create or replace function public.chat_due(p_hash text) returns boolean language sql stable security definer set search_path = '' as $$
  select (select count(*) from public.chat_cases where hash = p_hash and msg_id > 0 and hid_at > now() - interval '24 hours' and act is distinct from 'clear') >= 3
      or (select count(distinct r.reporter) from public.chat_cases c join public.chat_reports r on r.msg_id = c.msg_id where c.hash = p_hash and c.msg_id < 0 and r.at > now() - interval '24 hours' and c.act is distinct from 'clear') >= 3 $$;
create or replace function public.chat_autoban(p_hash text, p_nick text, p_reason text) returns void language sql security definer set search_path = '' as $$
  insert into public.chat_bans(hash, nick, kind, until, reason, auto) values (p_hash, p_nick, 'chat', now() + interval '24 hours', p_reason, true)
    on conflict (hash, kind) do update set until = excluded.until, reason = excluded.reason, auto = true, at = now() where chat_bans.until < excluded.until $$;

-- 모든 회원에게 여는 날. 그 전에는 운영자만 들어갈 수 있다 (개인정보 처리방침 변경 공지 7일)
create or replace function public.chat_closed(p uuid) returns boolean language sql stable security definer set search_path = '' as $$
  select now() < timestamptz '2026-12-25 00:00+09' and not public.chat_is_admin(p) $$;

-- ── 회원이 부르는 함수 ──
-- ── 쪽지 (2026-12-17) ── 회원끼리 1:1, 200자, 30일 보관. 모르는 사람에게는 첫 쪽지 1통만, 상대가 답하면 계속. 신고는 chat_cases를 같이 쓰고 msg_id가 음수면 쪽지.
-- 화면이 보내는 짧은 표시(u)로 상대를 찾음: 최근 채팅방에서 말한 사람, 쪽지를 주고받은 사람, 내 방명록에 쓴 사람, 외친 사람, 지금 맵에 있는 사람(docs/supabase_map.sql을 실행한 뒤)만
create or replace function public.dm_find(p_me uuid, p_u text) returns uuid language plpgsql stable security definer set search_path = '' as $$
declare r uuid; begin
  select x.id into r from (select user_id id from public.chat_messages where created_at > now() - interval '24 hours'
    union select sender from public.dm_messages where recipient = p_me union select recipient from public.dm_messages where sender = p_me union select writer from public.gb_messages where owner = p_me
    union select user_id from public.sh_messages where not hidden and created_at > now() - interval '24 hours') x
  where x.id <> p_me and public.chat_tag(x.id) = p_u limit 1;
  if r is null and to_regclass('public.map_here') is not null then select user_id into r from public.map_here where tag = p_u and user_id <> p_me and at > now() - interval '10 minutes'; end if;
  return r;
end $$;
-- 둘 사이에 쪽지가 한 번도 없었는지 (맵에서 처음 보내는 쪽지는 진주 3개)
create or replace function public.dm_first(p_me uuid, p_to uuid) returns boolean language sql stable security definer set search_path = '' as $$
  select not exists(select 1 from public.dm_messages where (sender = p_me and recipient = p_to) or (sender = p_to and recipient = p_me)) $$;
create or replace function public.dm_unread(p uuid) returns bigint language sql stable security definer set search_path = '' as $$
  select count(*) from public.dm_messages m where m.recipient = p and m.read_at is null and not m.hidden and not m.del_r and m.created_at > now() - interval '30 days'
    and not exists(select 1 from public.chat_blocks b where b.user_id = p and b.target = m.sender) $$;
-- 둘 사이의 앞뒤 대화 5개씩 (신고 확인용)
create or replace function public.dm_ctx(p_id bigint) returns jsonb language sql stable security definer set search_path = '' as $$
  with o as (select * from public.dm_messages where id = p_id), t as (select m.* from public.dm_messages m, o where (m.sender = o.sender and m.recipient = o.recipient) or (m.sender = o.recipient and m.recipient = o.sender))
  select coalesce(jsonb_agg(jsonb_build_object('id', -q.id, 'n', q.nick, 't', q.body, 'at', q.created_at) order by q.id), '[]') from (
    (select id, nick, body, created_at from t where id < p_id order by id desc limit 5) union all (select id, nick, body, created_at from t where id >= p_id order by id limit 6)) q $$;
-- 지금 이 사람에게 보낼 수 있는지. null = 보낼 수 있음
create or replace function public.dm_why(p_me uuid, p_to uuid) returns text language plpgsql stable security definer set search_path = '' as $$
begin
  if exists(select 1 from public.chat_blocks where user_id = p_me and target = p_to) then return 'iblk'; end if;
  if exists(select 1 from public.dm_off where user_id = p_me) then return 'myoff'; end if;
  -- 상대가 받지 않기를 켰거나 나를 차단함. 어느 쪽인지는 알려 주지 않음
  if exists(select 1 from public.dm_off where user_id = p_to) or exists(select 1 from public.chat_blocks where user_id = p_to and target = p_me) then return 'off'; end if;
  if public.chat_is_admin(p_me) or exists(select 1 from public.dm_messages where sender = p_to and recipient = p_me) then return null; end if;
  if exists(select 1 from public.dm_messages where sender = p_me and recipient = p_to) then return 'wait'; end if;
  if (select count(*) from (select recipient from public.dm_messages where sender = p_me group by recipient having min(created_at) > now() - interval '24 hours') q) >= 10 then return 'many'; end if;
  return null;
end $$;

create or replace function public.dm_send(p_u text, p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; w record; t text := btrim(regexp_replace(coalesce(p_body, ''), '\s+', ' ', 'g')); o uuid; y text; n bigint; f boolean; begin
  if me is null then return '{"e":"login"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('dm' || me::text, 0));
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('e', 'ban', 'ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if t = '' then return '{"e":"empty"}'; end if;
  if char_length(t) > 200 then return '{"e":"long2"}'; end if;
  w := public.chat_who(me);
  if w.nick is null then return '{"e":"nick"}'; end if;
  if w.lv < 6 and not public.chat_is_admin(me) then return '{"e":"level"}'; end if;
  if public.chat_bad(t) then return '{"e":"bad"}'; end if;
  if public.chat_link(t) then return '{"e":"link"}'; end if;
  o := public.dm_find(me, p_u); if o is null then return '{"e":"gone"}'; end if;
  y := public.dm_why(me, o); if y is not null then return jsonb_build_object('e', y); end if;
  if (select count(*) from public.dm_messages where sender = me and created_at > now() - interval '10 seconds') >= 5 then return '{"e":"fast"}'; end if;
  f := public.dm_first(me, o);
  insert into public.dm_messages(sender, recipient, nick, body) values (me, o, w.nick, t) returning id into n;
  return jsonb_build_object('id', n, 'first', f);
end $$;

-- 쪽지함: 상대마다 마지막 쪽지 하나
create or replace function public.dm_list() returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; begin
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  return jsonb_build_object('off', exists(select 1 from public.dm_off where user_id = me), 'list', (select coalesce(jsonb_agg(jsonb_build_object(
      'u', public.chat_tag(q.o), 'n', coalesce(w.nick, q.nick), 'lv', w.lv, 'k', w.look, 'adm', public.chat_is_admin(q.o), 't', q.body, 'me', q.mine, 'at', q.created_at,
      'c', (select count(*) from public.dm_messages c where c.sender = q.o and c.recipient = me and c.read_at is null and not c.hidden and not c.del_r)) order by q.id desc), '[]')
    from (select distinct on (o) * from (select m.id, m.body, m.nick, m.created_at, m.sender = me mine, case when m.sender = me then m.recipient else m.sender end o from public.dm_messages m
        where m.created_at > now() - interval '30 days' and ((m.sender = me and not m.del_s) or (m.recipient = me and not m.del_r and not m.hidden))) z
      where not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = z.o) order by o, id desc) q, lateral public.chat_who(q.o) w));
end $$;
-- 대화 열기·새 쪽지 받기. 열면 읽은 것으로 바뀜
create or replace function public.dm_open(p_u text, p_after bigint default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o uuid; b jsonb; w record; begin
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  o := public.dm_find(me, p_u); if o is null then return '{"e":"gone"}'; end if;
  w := public.chat_who(o);
  update public.dm_messages set read_at = now() where sender = o and recipient = me and read_at is null;
  return jsonb_build_object('n', w.nick, 'lv', w.lv, 'k', w.look, 'adm', public.chat_is_admin(o), 'why', public.dm_why(me, o), 'first', public.dm_first(me, o), 'msgs', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'me', sender = me, 't', body, 'at', created_at) order by id), '[]')
    from (select * from public.dm_messages m where m.created_at > now() - interval '30 days' and ((m.sender = me and m.recipient = o and not m.del_s) or (m.sender = o and m.recipient = me and not m.del_r and not m.hidden))
      and (m.id > coalesce(p_after, 0) or (p_after is not null and m.created_at > now() - interval '10 seconds')) order by m.id desc limit 200) q));
end $$;
-- 내 쪽지함에서만 지우기 (상대에게는 남음)
create or replace function public.dm_delete(p_u text) returns void language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o uuid := public.dm_find(auth.uid(), p_u); begin
  update public.dm_messages set del_s = true where sender = me and recipient = o;
  update public.dm_messages set del_r = true, read_at = coalesce(read_at, now()) where sender = o and recipient = me;
end $$;
create or replace function public.dm_block(p_u text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o uuid := public.dm_find(auth.uid(), p_u); begin
  if me is null or o is null then return '{"e":"gone"}'; end if;
  insert into public.chat_blocks(user_id, target, nick) values (me, o, coalesce((select w.nick from public.chat_who(o) w), '다이버')) on conflict do nothing;
  return '{"ok":true}';
end $$;
-- 쪽지 받지 않기 켜고 끄기
create or replace function public.dm_set_off(p_off boolean) returns void language plpgsql security definer set search_path = '' as $$
begin if p_off then insert into public.dm_off(user_id) values (auth.uid()) on conflict do nothing; else delete from public.dm_off where user_id = auth.uid(); end if; end $$;
-- 받은 쪽지만 신고. 신고한 사람에게는 바로 안 보임. 하루에 서로 다른 3명이 신고하면 24시간 정지
create or replace function public.dm_report(p_id bigint, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.dm_messages; h text; begin
  if me is null or public.chat_ban(me) is not null or public.chat_closed(me) then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  select * into m from public.dm_messages where id = p_id and recipient = me for update;
  if not found then return '{"e":"none"}'; end if;
  if exists(select 1 from public.chat_cases where msg_id = -p_id) then return '{"ok":true}'; end if;
  if (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  h := public.chat_hash(m.sender);
  insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (-m.id, h, m.nick, m.body, m.created_at, public.dm_ctx(m.id));
  insert into public.chat_reports(msg_id, reporter, reason) values (-m.id, me, p_reason);
  update public.dm_messages set hidden = true where id = m.id;
  perform pg_advisory_xact_lock(hashtextextended('case' || h, 0));
  if not public.chat_is_admin(m.sender) and public.chat_due(h) then perform public.chat_autoban(h, m.nick, p_reason); end if;
  return '{"ok":true}';
end $$;

-- 맵에서 사람 신고 (2026-12-18): 말이 없으니 닉네임만 옮겨 적음. 번호는 4000조부터라 채팅방 말과 겹치지 않음. 자동 정지는 없고 운영자가 보고 정함
create sequence if not exists public.chat_map_seq start 4000000000000000 minvalue 4000000000000000;
revoke all on sequence public.chat_map_seq from anon, authenticated;
create or replace function public.dm_report_who(p_u text, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o uuid; w record; h text; c bigint; nk text; begin
  if me is null or public.chat_ban(me) is not null or public.chat_closed(me) then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  o := public.dm_find(me, p_u); if o is null then return '{"e":"gone"}'; end if;
  h := public.chat_hash(o); w := public.chat_who(o); nk := coalesce(w.nick, '다이버');
  perform pg_advisory_xact_lock(hashtextextended('case' || h, 0));
  -- 같은 사람을 하루에 두 번 신고해도 한 번으로 봄
  if exists(select 1 from public.chat_cases k join public.chat_reports r on r.msg_id = k.msg_id where k.hash = h and k.msg_id >= 4000000000000000 and r.reporter = me and r.at > now() - interval '24 hours') then return '{"ok":true}'; end if;
  if not public.chat_is_admin(me) and (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  select msg_id into c from public.chat_cases where hash = h and msg_id >= 4000000000000000 and done_at is null and nick = nk limit 1;
  if c is null then
    c := nextval('public.chat_map_seq');
    insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (c, h, nk, '맵에서 신고된 닉네임', now(), jsonb_build_array(jsonb_build_object('id', c, 'n', nk, 't', '맵에서 신고된 닉네임', 'at', now())));
  end if;
  insert into public.chat_reports(msg_id, reporter, reason) values (c, me, p_reason) on conflict do nothing;
  return '{"ok":true}';
end $$;

-- ── 방명록 (2026-12-18) ── 회원끼리만 보고 씀. 60자, 한 사람의 방명록에 하루 3개·모두 합쳐 30개. 주인과 쓴 사람이 지울 수 있음. 여는 날·욕설·정지는 채팅방과 같음. 신고 번호는 2000조 + 글 번호
create or replace function public.gb_sync() returns trigger language plpgsql security definer set search_path = '' as $$
declare k text; begin
  if tg_op = 'UPDATE' then if new.data->'wr_prof' is not distinct from old.data->'wr_prof' then return null; end if; end if;
  begin k := nullif(btrim(left((new.data->>'wr_prof')::jsonb->>'nick', 12)), ''); exception when others then k := null; end;
  if public.chat_bad(k) or public.chat_link(k) then k := null; end if;
  insert into public.gb_who(user_id, tag, nick) values (new.user_id, public.chat_tag(new.user_id), k) on conflict (user_id) do update set nick = excluded.nick;
  return null;
exception when others then return null; end $$;                     -- 어떤 일이 있어도 게임 기록 저장은 막지 않음
drop trigger if exists gb_sync on public.player_saves;
create trigger gb_sync after insert or update of data on public.player_saves for each row execute function public.gb_sync();
-- 이미 있는 회원 채우기
insert into public.gb_who(user_id, tag, nick)
  select s.user_id, public.chat_tag(s.user_id), case when public.chat_bad(w.nick) or public.chat_link(w.nick) then null else nullif(btrim(w.nick), '') end
  from public.player_saves s, lateral public.chat_who(s.user_id) w on conflict (user_id) do update set nick = excluded.nick;

create or replace function public.gb_new(p uuid) returns bigint language sql stable security definer set search_path = '' as $$
  select count(*) from public.gb_messages g join public.gb_who w on w.user_id = p where g.owner = p and g.id > w.seen and not g.hidden
    and not exists(select 1 from public.chat_blocks b where b.user_id = p and b.target = g.writer) $$;
-- 못 쓰는 이유. null = 쓸 수 있음. 상대가 닫았는지 나를 차단했는지는 알려 주지 않음
create or replace function public.gb_why(p_me uuid, p_to uuid) returns text language plpgsql stable security definer set search_path = '' as $$
begin
  if exists(select 1 from public.chat_blocks where user_id = p_me and target = p_to) then return 'iblk'; end if;
  if exists(select 1 from public.gb_who where user_id = p_to and off) or exists(select 1 from public.chat_blocks where user_id = p_to and target = p_me) then return 'gbno'; end if;
  return null;
end $$;

create or replace function public.gb_search(p_q text) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; t text := lower(btrim(coalesce(p_q, ''))); begin
  if me is null then return '{"e":"login"}'; end if;
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if t = '' then return '{"l":[]}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('u', q.tag, 'n', q.nick, 'lv', w.lv, 'k', w.look, 'me', q.user_id = me) order by q.r, q.nick), '[]')
    from (select g.*, case when lower(g.nick) = t then 0 when starts_with(lower(g.nick), t) then 1 else 2 end r from public.gb_who g
      where position(t in lower(g.nick)) > 0 and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = g.user_id) order by r, g.nick limit 20) q, lateral public.chat_who(q.user_id) w));
end $$;

-- 방명록 열기. p_u가 없으면 내 것. 30개씩
create or replace function public.gb_open(p_u text default null, p_before bigint default null) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o uuid; b jsonb; w record; sn bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if p_u is null then o := me; else select user_id into o from public.gb_who where tag = p_u; end if;
  if o is null then return '{"e":"gone"}'; end if;
  w := public.chat_who(o);
  select seen into sn from public.gb_who where user_id = o;
  if o = me and p_before is null then
    update public.gb_who set seen = greatest(seen, coalesce((select max(id) from public.gb_messages where owner = me), 0)) where user_id = me; end if;
  return jsonb_build_object('n', case when public.chat_bad(w.nick) or public.chat_link(w.nick) then '다이버' else w.nick end, 'lv', w.lv, 'k', w.look, 'me', o = me, 'off', coalesce((select off from public.gb_who where user_id = o and user_id = me), false), 'why', case when o <> me then public.gb_why(me, o) end,
    'c', (select count(*) from public.gb_messages g where g.owner = o and not g.hidden and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = g.writer)),
    'l', (select coalesce(jsonb_agg(jsonb_build_object('id', q.id, 'u', public.chat_tag(q.writer), 'n', q.nick, 'lv', q.lv, 'k', q.look, 't', q.body, 'at', q.created_at, 'me', q.writer = me, 'new', o = me and q.id > coalesce(sn, 0)) order by q.id desc), '[]')
      from (select * from public.gb_messages g where g.owner = o and not g.hidden and (p_before is null or g.id < p_before)
        and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = g.writer)
        and not exists(select 1 from public.chat_reports r where r.reporter = me and r.msg_id = 2000000000000000 + g.id)
        order by g.id desc limit 30) q));
end $$;

create or replace function public.gb_write(p_u text, p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; w record; t text := btrim(regexp_replace(coalesce(p_body, ''), '\s+', ' ', 'g')); o uuid; y text; n bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('gb' || me::text, 0));
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('e', 'ban', 'ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if t = '' then return '{"e":"empty"}'; end if;
  if char_length(t) > 60 then return '{"e":"long3"}'; end if;
  w := public.chat_who(me);
  if w.nick is null then return '{"e":"nick"}'; end if;
  if w.lv < 6 and not public.chat_is_admin(me) then return '{"e":"gblv"}'; end if;
  if public.chat_bad(t) then return '{"e":"bad"}'; end if;
  if public.chat_link(t) then return '{"e":"link"}'; end if;
  select user_id into o from public.gb_who where tag = p_u and user_id <> me; if o is null then return '{"e":"gone"}'; end if;
  y := public.gb_why(me, o); if y is not null then return jsonb_build_object('e', y); end if;
  if (select count(*) from public.gb_messages where writer = me and owner = o and created_at > now() - interval '24 hours') >= 3
    or (select count(*) from public.gb_messages where writer = me and created_at > now() - interval '24 hours') >= 30 then return '{"e":"gbmany"}'; end if;
  insert into public.gb_messages(owner, writer, nick, lv, look, body) values (o, me, w.nick, w.lv, w.look, t) returning id into n;
  return jsonb_build_object('id', n);
end $$;
-- 방명록 주인과 쓴 사람만
create or replace function public.gb_delete(p_id bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); begin
  delete from public.gb_messages where id = p_id and (owner = me or writer = me);
  if not found then return '{"e":"none"}'; end if;
  return '{"ok":true}';
end $$;
create or replace function public.gb_set_off(p_off boolean) returns void language sql security definer set search_path = '' as $$
  insert into public.gb_who(user_id, tag, off) select auth.uid(), public.chat_tag(auth.uid()), coalesce(p_off, false) where auth.uid() is not null
    on conflict (user_id) do update set off = excluded.off $$;
-- 신고한 사람에게는 바로 안 보임. 주인이나 운영자가 신고하면, 또는 서로 다른 3명이 신고하면 모두에게 가림
create or replace function public.gb_report(p_id bigint, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); g public.gb_messages; c public.chat_cases; h text; k bigint := 2000000000000000 + p_id; adm boolean := public.chat_is_admin(auth.uid()); n bigint; begin
  if me is null or public.chat_ban(me) is not null or public.chat_closed(me) then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  select * into g from public.gb_messages where id = p_id and not hidden for update;
  if not found or g.writer = me then return '{"e":"none"}'; end if;
  if exists(select 1 from public.chat_reports where msg_id = k and reporter = me) then return '{"ok":true}'; end if;
  if not adm and (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  h := public.chat_hash(g.writer);
  insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (k, h, g.nick, g.body, g.created_at, jsonb_build_array(jsonb_build_object('id', k, 'n', g.nick, 't', g.body, 'at', g.created_at)))
    on conflict (msg_id) do update set ctx = excluded.ctx returning * into c;
  insert into public.chat_reports(msg_id, reporter, reason) values (k, me, p_reason);
  select count(*) into n from public.chat_reports where msg_id = k;
  -- 운영자가 문제없다고 한 글은 다시 가리지 않음 (주인은 직접 지울 수 있음)
  if c.act is null and (adm or g.owner = me or n >= 3) then
    update public.gb_messages set hidden = true where id = p_id;
    if not adm and n >= 3 then
      perform pg_advisory_xact_lock(hashtextextended('case' || h, 0));
      update public.chat_cases set hid_at = now() where msg_id = k;
      if not public.chat_is_admin(g.writer) and public.chat_due(h) then perform public.chat_autoban(h, g.nick, p_reason); end if;
    end if;
  end if;
  return '{"ok":true}';
end $$;

-- ── 외치기 ── 40자, Lv10부터, 한 사람이 5분에 한 번, 기다리는 외침은 최대 5개. 진주 5는 게임이 보내진 뒤에 뺌. 신고는 chat_cases를 같이 쓰고 msg_id는 1000조부터
create or replace function public.sh_send(p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; w record; t text := btrim(regexp_replace(coalesce(p_body, ''), '\s+', ' ', 'g')); l timestamptz; st timestamptz; n bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('shout', 0));
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('e', 'ban', 'ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if t = '' then return '{"e":"empty"}'; end if;
  if char_length(t) > 40 then return '{"e":"long4"}'; end if;
  w := public.chat_who(me);
  if w.nick is null then return '{"e":"nick"}'; end if;
  if w.lv < 10 and not public.chat_is_admin(me) then return '{"e":"shlv"}'; end if;
  if public.chat_bad(t) then return '{"e":"bad"}'; end if;
  if public.chat_link(t) then return '{"e":"link"}'; end if;
  select max(created_at) into l from public.sh_messages where user_id = me;
  if l > now() - interval '5 minutes' then return jsonb_build_object('e', 'shwait', 's', ceil(extract(epoch from l + interval '5 minutes' - now()))); end if;
  if (select count(*) from public.sh_messages where not hidden and start_at > now()) >= 5 then return '{"e":"full"}'; end if;
  st := greatest(now(), (select max(start_at) + interval '15 seconds' from public.sh_messages where not hidden));
  insert into public.sh_messages(user_id, nick, lv, look, body, start_at)
    values (me, case when public.chat_bad(w.nick) or public.chat_link(w.nick) then '다이버' else w.nick end, w.lv, w.look, t, st) returning id into n;
  return jsonb_build_object('id', n, 'in', ceil(extract(epoch from st - now())));
end $$;
-- 최근 30분 동안의 외침. g = 시작한 지 몇 밀리초(음수면 차례를 기다리는 중), gone = 가려진 것
create or replace function public.sh_poll(p_after bigint default null) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; begin
  if me is null then return '{"e":"login"}'; end if;
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('id', q.id, 'u', public.chat_tag(q.user_id), 'n', q.nick, 'lv', q.lv, 'k', q.look, 't', q.body, 'me', q.user_id = me, 'g', floor(extract(epoch from now() - q.start_at) * 1000)) order by q.id), '[]')
      from (select * from public.sh_messages m where not m.hidden and m.start_at > now() - interval '30 minutes' and m.id > coalesce(p_after, 0)
        and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = m.user_id)
        and not exists(select 1 from public.chat_reports r where r.reporter = me and r.msg_id = 1000000000000000 + m.id)
        order by m.id desc limit 20) q),
    'gone', (select coalesce(jsonb_agg(id), '[]') from public.sh_messages where hidden and start_at > now() - interval '30 minutes'));
end $$;
-- 신고한 사람에게는 바로 안 보임. 서로 다른 3명(운영자는 혼자서도)이 신고하면 모두에게 가림
create or replace function public.sh_report(p_id bigint, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.sh_messages; c public.chat_cases; h text; k bigint := 1000000000000000 + p_id; adm boolean := public.chat_is_admin(auth.uid()); begin
  if me is null or public.chat_ban(me) is not null or public.chat_closed(me) then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  select * into m from public.sh_messages where id = p_id for update;
  if not found or m.user_id = me then return '{"e":"none"}'; end if;
  if exists(select 1 from public.chat_reports where msg_id = k and reporter = me) then return '{"ok":true}'; end if;
  if not adm and (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  h := public.chat_hash(m.user_id);
  insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (k, h, m.nick, m.body, m.created_at, jsonb_build_array(jsonb_build_object('id', k, 'n', m.nick, 't', m.body, 'at', m.created_at)))
    on conflict (msg_id) do update set ctx = excluded.ctx returning * into c;
  insert into public.chat_reports(msg_id, reporter, reason) values (k, me, p_reason);
  if c.act is null and not m.hidden and (adm or (select count(*) from public.chat_reports where msg_id = k) >= 3) then
    update public.sh_messages set hidden = true where id = p_id;
    if not adm then
      perform pg_advisory_xact_lock(hashtextextended('case' || h, 0));
      update public.chat_cases set hid_at = now() where msg_id = k;
      if not public.chat_is_admin(m.user_id) and public.chat_due(h) then perform public.chat_autoban(h, m.nick, p_reason); end if;
    end if;
  end if;
  return '{"ok":true}';
end $$;

-- 내 상태: 정지, 운영자인지, 처리 안 한 신고 수, 안 읽은 쪽지 수
create or replace function public.chat_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('ban', public.chat_ban(auth.uid()), 'adm', public.chat_is_admin(auth.uid()),
    'rep', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.chat_cases where done_at is null) else 0 end,
    'dm', case when public.chat_closed(auth.uid()) then 0 else public.dm_unread(auth.uid()) end,
    'gb', case when public.chat_closed(auth.uid()) then 0 else public.gb_new(auth.uid()) end) $$;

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
      if not public.chat_is_admin(m.user_id) and public.chat_due(h) then perform public.chat_autoban(h, m.nick, p_reason); end if;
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
    'dm', c.msg_id < 0, 'map', c.msg_id >= 4000000000000000, 'sh', c.msg_id >= 1000000000000000 and c.msg_id < 2000000000000000, 'gb', c.msg_id >= 2000000000000000 and c.msg_id < 4000000000000000,
    'hid', c.msg_id < 0 or c.hid_at is not null or coalesce((select hidden from public.gb_messages g where g.id = c.msg_id - 2000000000000000), false) or coalesce((select hidden from public.sh_messages m where m.id = c.msg_id - 1000000000000000), false) or coalesce((select hidden from public.chat_messages m where m.id = c.msg_id), false),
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
  update public.gb_messages set hidden = (p_act <> 'clear') where id = p_msg - 2000000000000000;
  update public.sh_messages set hidden = (p_act <> 'clear') where id = p_msg - 1000000000000000;
  update public.chat_cases set done_at = now(), act = p_act where msg_id = p_msg;
  -- 문제없음으로 바뀌어 자동 정지 기준에 안 맞으면 자동 정지도 풀림
  if p_act = 'clear' and not public.chat_due(c.hash) then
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
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and (p.proname like 'chat\_%' or p.proname like 'dm\_%' or p.proname like 'gb\_%' or p.proname like 'sh\_%' or p.proname = 'account_ok') loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('chat_me','chat_poll','chat_old','chat_send','chat_report','chat_block','chat_blocked','chat_unblock','chat_admin_list','chat_admin_act','chat_admin_bans','chat_admin_unban','account_ok',
      'dm_send','dm_list','dm_open','dm_delete','dm_block','dm_set_off','dm_report','dm_report_who',
      'gb_search','gb_open','gb_write','gb_delete','gb_report','gb_set_off','sh_send','sh_poll','sh_report') then
      execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;

-- 10분마다 지난 것 지우기
select cron.schedule('chat-clean', '*/10 * * * *', 'select public.chat_clean()');
