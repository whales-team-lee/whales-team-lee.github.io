-- 레스토랑 채팅방 · 쪽지 · 방명록 · 외치기 · 자격 인증 · 버디 게시판 · 신고 · 정지 (2026-12-17, 방명록 12-18). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 대화·방명록·정지 기록은 지워지지 않는다.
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

-- 자격 인증 (2026-12-18): 회원이 올린 자격증 사진을 운영자가 보고 승인. 사진은 확인하면 바로, 늦어도 30일 뒤 지우고 단체·레벨만 남김
create table if not exists public.certs (
  user_id uuid primary key references auth.users(id) on delete cascade,
  st      text not null check (st in ('wait','ok','no')),   -- 마지막 신청: 확인 중 / 승인 / 돌려보냄
  org     text not null, lvl integer not null,              -- 신청한 단체·레벨
  img     text check (length(img) <= 1000000),              -- 확인 중일 때만 있음
  at      timestamptz not null default now(),
  why     text,
  done_at timestamptz,
  ok_org  text, ok_lvl integer, ok_at timestamptz,          -- 승인된 것. 새로 신청해도 확인 전까지 그대로 보임
  n       integer not null default 1, day date not null default current_date
);
create index if not exists certs_w on public.certs(at) where st = 'wait';

-- 버디 게시판 (2026-12-18): 풀장·바다 모임. 마감한 글은 '마감'으로 남고, 모임 날짜가 지나거나 내린 글은 하루 안에 지움
create table if not exists public.bd_posts (
  id      bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null check (kind in ('pool','sea')),
  day     date not null,
  tm      time not null,                                                -- 시작
  te      time not null,                                                -- 종료 (같은 날)
  region  text not null check (region in ('capital','gangwon','chung','jeolla','gyeong','jeju','abroad')),
  place   text not null check (char_length(place) between 1 and 30),   -- 풀장 이름 / 바다 장소
  cur     integer not null default 1 check (cur >= 1),                -- 모인 사람(올린 사람 포함)
  ppl     integer not null check (ppl between 2 and 10),               -- 모두 몇 명
  closed  boolean not null default false,
  min_lv  integer not null check (min_lv between 2 and 5),             -- 이 자격 레벨부터 (5 = 강사)
  check (cur <= ppl), check (te > tm),
  body    text not null check (char_length(body) between 1 and 60),
  at      timestamptz not null default now(),
  done_at timestamptz,
  hidden  boolean not null default false
);
create index if not exists bd_posts_d on public.bd_posts(day, id) where done_at is null;
create index if not exists bd_posts_u on public.bd_posts(user_id);
-- 2026-12-19 지역 11개 (서울·경기·인천 나눔, 대구·경북 / 부산·울산·경남, 울릉). 옛 값(capital·gyeong)은 남은 글을 위해 받아 두지만 새 글은 못 씀
alter table public.bd_posts drop constraint if exists bd_posts_region_check;
alter table public.bd_posts add constraint bd_posts_region_check check (region in ('seoul','gyeonggi','incheon','gangwon','chung','jeolla','daegu','busan','jeju','ulleung','abroad','capital','gyeong'));
-- 2026-12-19 참여 신청: 신청(wait) → 올린 사람이 수락(ok)·거절(no). 글이 지워지거나 탈퇴하면 함께 지움
create table if not exists public.bd_joins (
  post_id bigint not null references public.bd_posts(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  st      text not null default 'wait' check (st in ('wait','ok','no')),
  at      timestamptz not null default now(),
  primary key (post_id, user_id)
);
create index if not exists bd_joins_u on public.bd_joins(user_id);
-- 2026-12-21 버디 안내 동의 기록: 글을 올리거나 참여를 신청할 때 안내에 동의한 시각. 글이 지워져도 남고, 1년 뒤나 탈퇴할 때 지움
create table if not exists public.bd_agrees (
  id      bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null check (kind in ('post','join')),
  post_id bigint not null,
  ver     text not null default '2026-12-21',                          -- 안내글을 바꾸면 이 날짜도 바꿀 것
  at      timestamptz not null default now()
);
create index if not exists bd_agrees_u on public.bd_agrees(user_id);

do $$ declare t text; begin
  foreach t in array array['bd_posts','bd_joins','bd_agrees','certs','sh_messages','chat_messages','chat_cases','chat_reports','chat_blocks','chat_bans','chat_seen','chat_admins','chat_salt','dm_messages','dm_off','gb_messages','gb_who'] loop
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
  select now() < timestamptz '2026-12-21 00:00+09' and not public.chat_is_admin(p) $$;

-- ── 회원이 부르는 함수 ──
-- ── 쪽지 (2026-12-17) ── 회원끼리 1:1, 200자, 30일 보관. 모르는 사람에게는 첫 쪽지 1통만, 상대가 답하면 계속. 신고는 chat_cases를 같이 쓰고 msg_id가 음수면 쪽지.
-- 화면이 보내는 짧은 표시(u)로 상대를 찾음: 최근 채팅방에서 말한 사람, 쪽지를 주고받은 사람, 내 방명록에 쓴 사람, 외친 사람, 지금 맵에 있는 사람(docs/supabase_map.sql을 실행한 뒤)만
create or replace function public.dm_find(p_me uuid, p_u text) returns uuid language plpgsql stable security definer set search_path = '' as $$
declare r uuid; begin
  select x.id into r from (select user_id id from public.chat_messages where created_at > now() - interval '24 hours'
    union select sender from public.dm_messages where recipient = p_me union select recipient from public.dm_messages where sender = p_me union select writer from public.gb_messages where owner = p_me
    union select user_id from public.sh_messages where not hidden and created_at > now() - interval '24 hours'
    union select user_id from public.bd_posts where done_at is null and not hidden
    union select j.user_id from public.bd_joins j join public.bd_posts p on p.id = j.post_id where p.user_id = p_me) x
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

-- 2026-12-23: p_map = 맵에서 캐릭터를 눌러 보낸 쪽지. 첫 쪽지면 진주 3을 쓴 것으로 서버가 직접 기록(econ_log fee, 하루 진주 검사에 들어감)
drop function if exists public.dm_send(text, text);
create or replace function public.dm_send(p_u text, p_body text, p_map boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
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
  if p_map and f then
    begin insert into public.econ_log(user_id, kind, amount) values (me, 'fee', 3); exception when undefined_table then null; end;
    return jsonb_build_object('id', n, 'first', f, 'fee', 3);
  end if;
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

-- ── 자격 인증 ──
-- 모든 회원에게 여는 날 (처리방침의 중요한 변경은 30일 전 공지). 그 전에는 운영자만
create or replace function public.cert_closed(p uuid) returns boolean language sql stable security definer set search_path = '' as $$
  select now() < timestamptz '2026-12-21 00:00+09' and not public.chat_is_admin(p) $$;/* 2026-12-21 베타: 지금 엶 (전에는 2027-01-18) */
create or replace function public.cert_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select case when auth.uid() is null or public.cert_closed(auth.uid()) then '{"shut":true}'::jsonb else coalesce((select jsonb_build_object('st', c.st, 'o', c.org, 'l', c.lvl, 'why', c.why, 'done', c.done_at,
    'ok', case when c.ok_org is not null then jsonb_build_object('o', c.ok_org, 'l', c.ok_lvl, 'at', c.ok_at) end) from public.certs c where c.user_id = auth.uid()), '{}') end $$;
-- 단체마다 레벨 수 (화면의 CERT와 같은 순서, 마지막은 강사)
create or replace function public.cert_max(p_org text) returns integer language sql immutable set search_path = '' as $$
  select case p_org when 'aida' then 5 when 'ssi' then 5 when 'padi' then 5 when 'molchanovs' then 4 when 'psa' then 5 when 'cmas' then 5 end $$;
create or replace function public.cert_send(p_org text, p_lvl integer, p_img text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); c public.certs; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  if public.cert_closed(me) then return '{"e":"soon"}'; end if;
  if public.cert_max(p_org) is null or p_lvl is null or p_lvl < 1 or p_lvl > public.cert_max(p_org) then return '{"e":"cpick"}'; end if;
  if p_img is null or length(p_img) > 1000000 or length(p_img) < 1000 or left(p_img, 23) <> 'data:image/jpeg;base64,' or substr(p_img, 24) ~ '[^A-Za-z0-9+/=]' then return '{"e":"cimg"}'; end if;
  select * into c from public.certs where user_id = me for update;
  if c.day = current_date and c.n >= 5 then return '{"e":"cmany"}'; end if;
  insert into public.certs(user_id, st, org, lvl, img) values (me, 'wait', p_org, p_lvl, p_img)
    on conflict (user_id) do update set st = 'wait', org = excluded.org, lvl = excluded.lvl, img = excluded.img, at = now(), why = null, done_at = null,
      n = case when certs.day = current_date then certs.n + 1 else 1 end, day = current_date;
  return '{"ok":true}';
end $$;
-- 신청만 취소(사진 지움) / p_all이면 인증까지 모두 지움
create or replace function public.cert_del(p_all boolean) returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_all then delete from public.certs where user_id = auth.uid(); return; end if;
  delete from public.certs where user_id = auth.uid() and st = 'wait' and ok_org is null;
  update public.certs set st = 'ok', org = ok_org, lvl = ok_lvl, img = null, done_at = ok_at where user_id = auth.uid() and st = 'wait';
end $$;
-- 얼굴 팝업에서: 그 사람의 승인된 자격만
create or replace function public.cert_of(p_u text) returns jsonb language sql stable security definer set search_path = '' as $$
  select case when auth.uid() is null or public.cert_closed(auth.uid()) then null else (select jsonb_build_object('o', c.ok_org, 'l', c.ok_lvl) from public.gb_who g join public.certs c on c.user_id = g.user_id where g.tag = p_u and c.ok_org is not null) end $$;
create or replace function public.cert_clean() returns void language sql security definer set search_path = '' as $$
  update public.certs set st = 'no', why = 'late', img = null, done_at = now() where st = 'wait' and at < now() - interval '30 days' $$;

-- ── 버디 게시판 ── 글 60자, Lv10부터, 한 사람이 모집 중인 글 2개·하루 5개, 오늘부터 90일 안. 자격 인증을 한 레벨 2 이상만 올림. 글마다 레벨 제한(min_lv). 연락은 쪽지(dm_*).
-- 인원은 올린 사람이 고침. 다 차거나 마감하면 '마감'
-- 여는 날은 자격 인증과 같음(cert_closed). 신고는 chat_cases를 같이 쓰고 msg_id는 3000조부터
create or replace function public.bd_today() returns date language sql stable set search_path = '' as $$ select (now() at time zone 'Asia/Seoul')::date $$;
create or replace function public.bd_now() returns timestamp language sql stable set search_path = '' as $$ select now() at time zone 'Asia/Seoul' $$;
-- 단체가 달라도 견줄 수 있게 맞춘 자격 레벨 1~5 (5 = 강사). Molchanovs Wave 1은 레벨 2로 봄. 화면의 bdLv와 같게
create or replace function public.cert_lv(p_org text, p_lvl integer) returns integer language sql immutable set search_path = '' as $$
  select case when p_org is null then 0 else p_lvl + case when p_org = 'molchanovs' then 1 else 0 end end $$;
create or replace function public.bd_open(p uuid, p_not bigint) returns bigint language sql stable security definer set search_path = '' as $$
  select count(*) from public.bd_posts where user_id = p and id <> p_not and done_at is null and not closed and cur < ppl and day + tm > public.bd_now() $$;
create or replace function public.bd_list(p_kind text default null, p_region text default null) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; begin
  if me is null then return '{"e":"login"}'; end if;
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('ban', b); end if;
  if public.cert_closed(me) then return '{"e":"bdsoon"}'; end if;
  return jsonb_build_object('today', public.bd_today(), 'my', coalesce((select public.cert_lv(ok_org, ok_lvl) from public.certs where user_id = me), 0),
    'l', (select coalesce(jsonb_agg(q.j order by q.x, q.day, q.tm, q.id), '[]') from (
      select p.closed or p.cur >= p.ppl x, p.day, p.tm, p.id, jsonb_build_object('id', p.id, 'g', p.kind, 'd', p.day, 'h', to_char(p.tm, 'HH24:MI'), 'h2', to_char(p.te, 'HH24:MI'), 'r', p.region, 'p', p.place, 'c', p.cur, 'm', p.ppl, 'q', p.min_lv, 'x', p.closed or p.cur >= p.ppl, 't', p.body, 'me', p.user_id = me, 'u', public.chat_tag(p.user_id),
        'n', case when w.nick is null or public.chat_bad(w.nick) or public.chat_link(w.nick) then '다이버' else w.nick end, 'lv', w.lv, 'k', w.look, 'ct', jsonb_build_object('o', c.ok_org, 'l', c.ok_lvl))
        || jsonb_build_object('j', (select st from public.bd_joins where post_id = p.id and user_id = me),
             'w', case when p.user_id = me then (select count(*) from public.bd_joins where post_id = p.id and st = 'wait') else 0 end) j
      from public.bd_posts p join public.certs c on c.user_id = p.user_id and c.ok_org is not null, lateral public.chat_who(p.user_id) w
      where p.done_at is null and not p.hidden and p.day + p.tm > public.bd_now()
        and (p_kind is null or p.kind = p_kind) and (p_region is null or p.region = p_region)
        and public.chat_ban(p.user_id) is null
        and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = p.user_id)
        and not exists(select 1 from public.chat_reports r where r.reporter = me and r.msg_id = 3000000000000000 + p.id)
      order by 1, p.day, p.tm, p.id limit 100) q));
end $$;
drop function if exists public.bd_post(text, date, time, time, text, text, integer, integer, text);
create or replace function public.bd_post(p_kind text, p_day date, p_time time, p_end time, p_region text, p_place text, p_ppl integer, p_min integer, p_body text, p_agree boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); b jsonb; w record; t text := btrim(regexp_replace(coalesce(p_body, ''), '\s+', ' ', 'g')); pl text := btrim(regexp_replace(coalesce(p_place, ''), '\s+', ' ', 'g')); n bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('bd' || me::text, 0));
  b := public.chat_ban(me); if b is not null then return jsonb_build_object('e', 'ban', 'ban', b); end if;
  if public.cert_closed(me) then return '{"e":"bdsoon"}'; end if;
  if p_kind is null or p_kind not in ('pool','sea') then return '{"e":"bdkind"}'; end if;
  if p_day is null or p_day < public.bd_today() or p_day > public.bd_today() + 90 then return '{"e":"bdday"}'; end if;
  if p_time is null or p_day + p_time <= public.bd_now() then return '{"e":"bdtime"}'; end if;
  if p_end is null or date_trunc('minute', p_end) <= date_trunc('minute', p_time) then return '{"e":"bdend"}'; end if;
  if p_region is null or p_region not in ('seoul','gyeonggi','incheon','gangwon','chung','jeolla','daegu','busan','jeju','ulleung','abroad') then return '{"e":"bdreg"}'; end if;
  if pl = '' or char_length(pl) > 30 then return '{"e":"bdpl"}'; end if;
  if p_ppl is null or p_ppl not between 2 and 10 then return '{"e":"bdppl"}'; end if;
  if p_min is null or p_min not between 2 and 5 then return '{"e":"bdmin"}'; end if;
  if t = '' then return '{"e":"bdbody"}'; end if;
  if char_length(t) > 60 then return '{"e":"long3"}'; end if;
  w := public.chat_who(me);
  if w.nick is null then return '{"e":"nick"}'; end if;
  if w.lv < 10 and not public.chat_is_admin(me) then return '{"e":"bdlv"}'; end if;
  if not exists(select 1 from public.certs where user_id = me and ok_org is not null) then return '{"e":"bdcert"}'; end if;
  if (select public.cert_lv(ok_org, ok_lvl) from public.certs where user_id = me) < 2 then return '{"e":"bdlow"}'; end if;
  if public.chat_bad(t) or public.chat_bad(pl) then return '{"e":"bad"}'; end if;
  if public.chat_link(t) or public.chat_link(pl) then return '{"e":"link"}'; end if;
  if public.bd_open(me, 0) >= 2 then return '{"e":"bdtwo"}'; end if;
  if (select count(*) from public.bd_posts where user_id = me and at > now() - interval '24 hours') >= 5 then return '{"e":"bdmany"}'; end if;
  insert into public.bd_posts(user_id, kind, day, tm, te, region, place, ppl, min_lv, body) values (me, p_kind, p_day, date_trunc('minute', p_time), date_trunc('minute', p_end), p_region, pl, p_ppl, p_min, t) returning id into n;
  if p_agree then insert into public.bd_agrees(user_id, kind, post_id) values (me, 'post', n); end if;
  return jsonb_build_object('id', n);
end $$;
-- 올린 사람이 모인 사람 수를 고치거나 마감·다시 모집
create or replace function public.bd_set(p_id bigint, p_cur integer, p_closed boolean) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.bd_posts; begin
  if me is null then return '{"e":"login"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('bd' || me::text, 0));
  if public.chat_ban(me) is not null then return '{"e":"ban"}'; end if;
  select * into m from public.bd_posts where id = p_id and user_id = me and done_at is null and not hidden and day + tm > public.bd_now() for update;
  if not found then return '{"e":"bdgone"}'; end if;
  if p_cur is null or p_closed is null or p_cur < 1 or p_cur > m.ppl then return '{"e":"bdppl"}'; end if;
  if p_cur < 1 + (select count(*) from public.bd_joins where post_id = p_id and st = 'ok') then return '{"e":"bdjok"}'; end if;
  if not p_closed and p_cur < m.ppl and public.bd_open(me, p_id) >= 2 then return '{"e":"bdtwo"}'; end if;
  update public.bd_posts set cur = p_cur, closed = p_closed where id = p_id;
  return jsonb_build_object('c', p_cur, 'x', p_closed or p_cur >= m.ppl);
end $$;
create or replace function public.bd_done(p_id bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  update public.bd_posts set done_at = now() where id = p_id and user_id = auth.uid() and done_at is null;
  return case when found then '{"ok":true}'::jsonb else '{"e":"bdgone"}'::jsonb end;
end $$;
-- 신고한 사람에게는 바로 안 보임. 서로 다른 3명(운영자는 혼자서도)이 신고하면 모두에게 가림
create or replace function public.bd_report(p_id bigint, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.bd_posts; c public.chat_cases; h text; nk text; tx text; k bigint := 3000000000000000 + p_id; adm boolean := public.chat_is_admin(auth.uid()); begin
  if me is null or public.chat_ban(me) is not null or public.cert_closed(me) then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  select * into m from public.bd_posts where id = p_id for update;
  if not found or m.user_id = me then return '{"e":"bdgone"}'; end if;
  if exists(select 1 from public.chat_reports where msg_id = k and reporter = me) then return '{"ok":true}'; end if;
  if not adm and (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  h := public.chat_hash(m.user_id);
  nk := coalesce((select w.nick from public.chat_who(m.user_id) w), '다이버');
  tx := '[' || case m.kind when 'pool' then '풀장' else '바다' end || ' ' || to_char(m.day + m.tm, 'MM.DD HH24:MI') || '] ' || concat_ws(' · ', nullif(m.place, ''), nullif(m.body, ''));
  insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (k, h, nk, tx, m.at, jsonb_build_array(jsonb_build_object('id', k, 'n', nk, 't', tx, 'at', m.at)))
    on conflict (msg_id) do update set ctx = excluded.ctx returning * into c;
  insert into public.chat_reports(msg_id, reporter, reason) values (k, me, p_reason);
  if c.act is null and not m.hidden and (adm or (select count(*) from public.chat_reports where msg_id = k) >= 3) then
    update public.bd_posts set hidden = true where id = p_id;
    if not adm then
      perform pg_advisory_xact_lock(hashtextextended('case' || h, 0));
      update public.chat_cases set hid_at = now() where msg_id = k;
      if not public.chat_is_admin(m.user_id) and public.chat_due(h) then perform public.chat_autoban(h, nk, p_reason); end if;
    end if;
  end if;
  return '{"ok":true}';
end $$;
create or replace function public.bd_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.bd_posts where day < public.bd_today() or done_at < now() - interval '24 hours';
  delete from public.bd_agrees where at < now() - interval '1 year' $$;
-- ── 참여 신청 (2026-12-19) ── 남의 글에 신청 → 올린 사람이 수락하면 인원 +1(다 차면 마감), 수락을 거두면 −1.
-- 자격 레벨이 글의 레벨 제한보다 낮거나, 마감·다 찬 글, 서로 차단한 사이면 못 함. 하루 20번까지. 거절된 글에는 다시 신청 못 함
drop function if exists public.bd_join(bigint);
create or replace function public.bd_join(p_id bigint, p_agree boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.bd_posts; w record; s text; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me) is not null then return '{"e":"ban"}'; end if;
  if public.cert_closed(me) then return '{"e":"bdsoon"}'; end if;
  select * into m from public.bd_posts where id = p_id and done_at is null and not hidden and day + tm > public.bd_now() for update;
  if not found or m.user_id = me then return '{"e":"bdgone"}'; end if;
  if exists(select 1 from public.chat_blocks k where (k.user_id = me and k.target = m.user_id) or (k.user_id = m.user_id and k.target = me)) then return '{"e":"bdno"}'; end if;
  select st into s from public.bd_joins where post_id = p_id and user_id = me;
  if s is not null then return jsonb_build_object('j', s); end if;
  if m.closed or m.cur >= m.ppl then return '{"e":"bdfull"}'; end if;
  w := public.chat_who(me);
  if w.nick is null then return '{"e":"nick"}'; end if;
  if w.lv < 10 and not public.chat_is_admin(me) then return '{"e":"bdjlv"}'; end if;
  if coalesce((select public.cert_lv(ok_org, ok_lvl) from public.certs where user_id = me and ok_org is not null), 0) < m.min_lv then return '{"e":"bdq"}'; end if;
  if (select count(*) from public.bd_joins where user_id = me and at > now() - interval '24 hours') >= 20 then return '{"e":"bdjmany"}'; end if;
  insert into public.bd_joins(post_id, user_id) values (p_id, me);
  if p_agree then insert into public.bd_agrees(user_id, kind, post_id) values (me, 'join', p_id); end if;
  return '{"j":"wait"}';
end $$;
-- 신청 취소 (수락된 뒤 취소하면 인원 −1). 거절된 신청은 그대로 남음
create or replace function public.bd_unjoin(p_id bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); s text; begin
  if me is null then return '{"e":"login"}'; end if;
  perform 1 from public.bd_posts where id = p_id for update;
  delete from public.bd_joins where post_id = p_id and user_id = me and st <> 'no' returning st into s;
  if s = 'ok' then update public.bd_posts set cur = greatest(1, cur - 1) where id = p_id; end if;
  return '{"ok":true}';
end $$;
-- 올린 사람만: 신청한 사람 목록 (닉네임·게임 레벨·얼굴·자격)
create or replace function public.bd_jlist(p_id bigint) returns jsonb language sql stable security definer set search_path = '' as $$
  select case when not exists(select 1 from public.bd_posts where id = p_id and user_id = auth.uid()) then '{"e":"bdgone"}'::jsonb else
    (select coalesce(jsonb_agg(jsonb_build_object('u', public.chat_tag(j.user_id), 'st', j.st, 'lv', w.lv, 'k', w.look, 'ct', jsonb_build_object('o', c.ok_org, 'l', c.ok_lvl),
       'n', case when w.nick is null or public.chat_bad(w.nick) or public.chat_link(w.nick) then '다이버' else w.nick end) order by j.at), '[]'::jsonb)
     from public.bd_joins j cross join lateral public.chat_who(j.user_id) w left join public.certs c on c.user_id = j.user_id
     where j.post_id = p_id and not exists(select 1 from public.chat_blocks k where k.user_id = auth.uid() and k.target = j.user_id)) end $$;
-- 올린 사람만: 수락(true)·거절(false). 수락하면 +1, 이미 수락한 사람을 거절하면 −1
create or replace function public.bd_jact(p_id bigint, p_u text, p_ok boolean) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.bd_posts; o uuid; s text; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me) is not null then return '{"e":"ban"}'; end if;
  select * into m from public.bd_posts where id = p_id and user_id = me and done_at is null and not hidden and day + tm > public.bd_now() for update;
  if not found then return '{"e":"bdgone"}'; end if;
  select j.user_id, j.st into o, s from public.bd_joins j where j.post_id = p_id and public.chat_tag(j.user_id) = p_u;
  if o is null then return '{"e":"gone"}'; end if;
  if p_ok then
    if s = 'ok' then return jsonb_build_object('c', m.cur, 'x', m.closed or m.cur >= m.ppl); end if;
    if m.cur >= m.ppl then return '{"e":"bdfull"}'; end if;
    update public.bd_joins set st = 'ok' where post_id = p_id and user_id = o;
    update public.bd_posts set cur = cur + 1 where id = p_id returning * into m;
  else
    update public.bd_joins set st = 'no' where post_id = p_id and user_id = o;
    if s = 'ok' then update public.bd_posts set cur = greatest(1, cur - 1) where id = p_id returning * into m; end if;
  end if;
  return jsonb_build_object('c', m.cur, 'x', m.closed or m.cur >= m.ppl);
end $$;
-- 내 글에 기다리는 신청 수 (chat_me의 bdw)
create or replace function public.bd_wait(p uuid) returns bigint language sql stable security definer set search_path = '' as $$
  select count(*) from public.bd_joins j join public.bd_posts b on b.id = j.post_id
  where b.user_id = p and j.st = 'wait' and b.done_at is null and not b.hidden and b.day + b.tm > public.bd_now() $$;

-- 내 상태: 정지, 운영자인지, 처리 안 한 신고 수, 안 읽은 쪽지 수
create or replace function public.chat_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('ban', public.chat_ban(auth.uid()), 'adm', public.chat_is_admin(auth.uid()),
    'rep', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.chat_cases where done_at is null) else 0 end,
    'ct', case when public.chat_is_admin(auth.uid()) then (select count(*) from public.certs where st = 'wait') else 0 end, 'cs', public.cert_me(),
    'dm', case when public.chat_closed(auth.uid()) then 0 else public.dm_unread(auth.uid()) end,
    'gb', case when public.chat_closed(auth.uid()) then 0 else public.gb_new(auth.uid()) end,
    'bdw', case when public.cert_closed(auth.uid()) then 0 else public.bd_wait(auth.uid()) end) $$;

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
    'dm', c.msg_id < 0, 'map', c.msg_id >= 4000000000000000, 'sh', c.msg_id >= 1000000000000000 and c.msg_id < 2000000000000000, 'gb', c.msg_id >= 2000000000000000 and c.msg_id < 3000000000000000, 'bd', c.msg_id >= 3000000000000000 and c.msg_id < 4000000000000000,
    'hid', c.msg_id < 0 or c.hid_at is not null or coalesce((select hidden from public.bd_posts p where p.id = c.msg_id - 3000000000000000), false) or coalesce((select hidden from public.gb_messages g where g.id = c.msg_id - 2000000000000000), false) or coalesce((select hidden from public.sh_messages m where m.id = c.msg_id - 1000000000000000), false) or coalesce((select hidden from public.chat_messages m where m.id = c.msg_id), false),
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
  update public.bd_posts set hidden = (p_act <> 'clear') where id = p_msg - 3000000000000000;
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

create or replace function public.cert_admin_list(p_ok boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select coalesce(jsonb_agg(q.j order by q.o), '[]') from (
  select case when p_ok then -extract(epoch from c.ok_at) else extract(epoch from c.at) end o, jsonb_build_object('u', public.chat_tag(c.user_id), 'n', coalesce(w.nick, '다이버'), 'lv', w.lv, 'k', w.look, 'o', c.org, 'l', c.lvl, 'at', c.at,
    'ok', case when c.ok_org is not null then jsonb_build_object('o', c.ok_org, 'l', c.ok_lvl, 'at', c.ok_at) end) j
  from public.certs c, lateral public.chat_who(c.user_id) w where case when p_ok then c.ok_org is not null else c.st = 'wait' end order by 1 limit 100) q); end $$;
create or replace function public.cert_admin_img(p_u text) returns text language plpgsql stable security definer set search_path = '' as $$
begin perform public.chat_need_admin(); return (select img from public.certs where st = 'wait' and public.chat_tag(user_id) = p_u); end $$;
-- p_act: ok 승인 / no 돌려보내기 / cancel 승인 취소. p_at = 화면에서 본 신청 시각(그사이 사진을 바꿨으면 처리하지 않음). 처리하면 사진을 바로 지움
create or replace function public.cert_admin_act(p_u text, p_act text, p_at timestamptz default null, p_why text default null) returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  perform public.chat_need_admin();
  if p_act = 'ok' then
    update public.certs set st = 'ok', ok_org = org, ok_lvl = lvl, ok_at = now(), done_at = now(), img = null, why = null where st = 'wait' and at = p_at and public.chat_tag(user_id) = p_u;
  elsif p_act = 'no' and p_why in ('blur','name','level','card','etc') then
    update public.certs set st = 'no', why = p_why, done_at = now(), img = null where st = 'wait' and at = p_at and public.chat_tag(user_id) = p_u;
  elsif p_act = 'cancel' then
    update public.certs set st = case when st = 'wait' then 'wait' else 'no' end, why = case when st = 'wait' then null else 'cancel' end, done_at = case when st = 'wait' then null else now() end, ok_org = null, ok_lvl = null, ok_at = null where ok_org is not null and public.chat_tag(user_id) = p_u;
  else return '{"e":"act"}'; end if;
  if not found then return '{"e":"cold"}'; end if;
  return '{"ok":true}';
end $$;

-- 계정이 정지된 동안에는 게임 기록도 저장할 수 없게 (본인 것만 묻는 함수)
create or replace function public.account_ok() returns boolean language sql stable security definer set search_path = '' as $$
  select public.chat_ban(auth.uid(), 'account') is null $$;
drop policy if exists "account ok insert" on public.player_saves;
drop policy if exists "account ok update" on public.player_saves;
create policy "account ok insert" on public.player_saves as restrictive for insert to authenticated with check ((select public.account_ok()));
create policy "account ok update" on public.player_saves as restrictive for update to authenticated using ((select public.account_ok()));

-- 부를 수 있는 함수만 회원에게 열기
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and (p.proname like 'chat\_%' or p.proname like 'dm\_%' or p.proname like 'gb\_%' or p.proname like 'sh\_%' or p.proname like 'cert\_%' or p.proname like 'bd\_%' or p.proname = 'account_ok') loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('chat_me','chat_poll','chat_old','chat_send','chat_report','chat_block','chat_blocked','chat_unblock','chat_admin_list','chat_admin_act','chat_admin_bans','chat_admin_unban','account_ok',
      'dm_send','dm_list','dm_open','dm_delete','dm_block','dm_set_off','dm_report','dm_report_who',
      'gb_search','gb_open','gb_write','gb_delete','gb_report','gb_set_off','sh_send','sh_poll','sh_report',
      'bd_list','bd_post','bd_set','bd_done','bd_report','bd_join','bd_unjoin','bd_jlist','bd_jact',
      'cert_me','cert_send','cert_del','cert_of','cert_admin_list','cert_admin_img','cert_admin_act') then
      execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;

-- 10분마다 지난 것 지우기
select cron.schedule('chat-clean', '*/10 * * * *', 'select public.chat_clean(); select public.cert_clean(); select public.bd_clean()');
