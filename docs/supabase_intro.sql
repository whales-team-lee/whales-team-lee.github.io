-- 회원 한 줄 소개 (2026-12-27 대표 결정). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 소개는 지워지지 않는다.
-- 먼저 docs/supabase_chat.sql → docs/supabase_admin.sql 을 실행해 둔 상태여야 한다. 맨 아래의 신고 함수 두 개는 supabase_admin.sql에도 같은 글로 있다(고칠 때 함께).
-- 카카오 회원만, 20자까지, 안 적어도 됨. 회원 창을 열 때만 받는다(map_tick에 싣지 않음). 진주·XP 없음.
-- 신고된 소개는 chat_cases를 같이 쓰고 번호는 900조부터(채팅방 말 번호와 겹치지 않음). 저절로 가려지지 않고 운영자가 가린다.
-- 회원이 탈퇴하면 함께 지워진다. 카카오 연결을 끊으면 바로 안 보이고(intro_of), 계정이 지워질 때 함께 지워진다. 먼저 docs/supabase_unlink.sql도 실행해 둔 상태여야 한다.
-- 잠그는 차례는 언제나 그 회원의 소개 잠금('intro' + 회원 번호, 적기와 신고가 함께 씀) → chat_cases → intros (뒤의 둘은 운영자 처리 chat_admin_act와 같게: 서로 기다리다 멈추지 않도록).
create table if not exists public.intros (
  user_id uuid primary key references auth.users(id) on delete cascade,
  tag     text not null unique,                 -- 화면이 보내는 짧은 표시(chat_tag). 창을 열 때 이것으로 바로 찾음
  body    text check (char_length(body) between 1 and 20),   -- 지우면 비움(하루 횟수를 세려고 줄은 남김)
  at      timestamptz not null default now(),
  day     date not null,
  n       integer not null default 0,           -- 그날 바꾼 횟수
  hidden  boolean not null default false,       -- 운영자가 가림
  case_id bigint unique                         -- 지금 글에 대한 신고. 글을 바꾸면 비움
);
alter table public.intros enable row level security;
revoke all on public.intros from public, anon, authenticated;
create sequence if not exists public.intro_seq start 900000000000000 minvalue 900000000000000;
revoke all on sequence public.intro_seq from public, anon, authenticated;

-- 줄바꿈·안 보이는 글자(한글 채움 문자·점자 빈칸도: 이것만 적으면 빈 소개가 저장됨)를 없애고 빈칸을 하나로
create or replace function public.intro_norm(p text) returns text language sql immutable set search_path = '' as $$
  select btrim(regexp_replace(regexp_replace(normalize(coalesce(p, ''), NFC), E'[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\uffa0\ufff9-\ufffb]', '', 'g'), '[[:space:][:cntrl:]]+', ' ', 'g')) $$;
-- 다른 연락처로 부르는 말. 채팅의 링크·전화번호 규칙(chat_link)에 더해, 소개는 계속 남으므로 아이디·메신저 이름과 숫자 8개 이상도 막음
create or replace function public.intro_call(p text) returns boolean language sql immutable set search_path = '' as $$
  select regexp_replace(lower(p), '[^가-힣a-z@]', '', 'g') ~ '(카톡|카카오톡|오픈채팅|오픈톡|옾챗|텔레그램|인스타|라인아이디|아이디는|kakao|telegram|insta|whatsapp|@[a-z]{2})' or length(regexp_replace(p, '[^0-9]', '', 'g')) >= 8 $$;

-- 적을 수 없는 소개인가: 걸리면 bad·inlink, 아니면 null. 전각 글자(０１０…, ＠ａｂｃ, ｆｕｃｋ)로 피하지 못하게 보통 글자로 바꾼 것(NFKC)도 함께 검사. 원래 글을 빼면 안 됨: 바꾸면 'ㅅㅂ' 같은 낱자가 다른 글자가 되어 빠져나감
create or replace function public.intro_why(p text) returns text language sql immutable set search_path = '' as $$
  select case when bool_or(public.chat_bad(v)) then 'bad' when bool_or(public.chat_link(v) or public.intro_call(v)) then 'inlink' end from (values (p), (public.intro_norm(normalize(p, NFKC)))) q(v) $$;

-- 내 소개
create or replace function public.intro_me() returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce((select jsonb_build_object('t', i.body, 'hid', i.hidden) from public.intros i where i.user_id = auth.uid()), '{}') $$;
-- 적기·바꾸기·지우기. 하루(한국 날짜) 5번까지, 지우기는 언제나
create or replace function public.intro_set(p_t text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); t text := public.intro_norm(p_t); d date := (now() at time zone 'Asia/Seoul')::date; r public.intros; h text; c public.chat_cases; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me) is not null then return '{"e":"ban"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('intro' || me::text, 0));
  select * into r from public.intros where user_id = me;
  if t = '' then
    update public.intros set body = null, hidden = false, case_id = null where user_id = me;
    return '{"ok":true}'; end if;
  if char_length(t) > 20 then return '{"e":"inlong"}'; end if;
  h := public.intro_why(t);
  if h is not null then return jsonb_build_object('e', h); end if;
  if r.body = t and not r.hidden then return jsonb_build_object('ok', true, 't', t); end if;
  -- 가려진 글은 지웠다가 다시 적어도 막고(신고 기록이 남아 있는 30일), 확인을 기다리는 글이면 그 신고에 다시 이음
  h := public.chat_hash(me);
  select * into c from public.chat_cases k where k.hash = h and k.body = t and k.msg_id >= 900000000000000 and k.msg_id < 1000000000000000 order by k.msg_id desc limit 1 for share;   -- 운영자가 지금 처리하는 중이면 끝날 때까지 기다렸다가 그 결과를 봄
  if (r.hidden and r.body = t) or (c.done_at is not null and c.act <> 'clear') then return '{"e":"inhid"}'; end if;
  if r.day = d and r.n >= 5 then return '{"e":"inmany"}'; end if;
  insert into public.intros(user_id, tag, body, day, n, case_id) values (me, public.chat_tag(me), t, d, 1, c.msg_id)
    on conflict (user_id) do update set body = excluded.body, at = now(), hidden = false, case_id = excluded.case_id, day = d, n = case when intros.day = d then intros.n + 1 else 1 end;
  return jsonb_build_object('ok', true, 't', t);
end $$;
-- 회원 창에서: 그 사람의 소개. 닉네임과 같은 규칙 — 내가 차단한 사람 것은 안 보이고, 나를 차단한 사람 것은 보임(차단한 것을 알 수 없게)
create or replace function public.intro_of(p_u text) returns text language sql stable security definer set search_path = '' as $$
  select i.body from public.intros i where auth.uid() is not null and i.tag = p_u and not i.hidden
    and not exists(select 1 from public.kakao_unlinks u join auth.users a on a.id = u.user_id where u.user_id = i.user_id and coalesce(a.last_sign_in_at, '-infinity') <= u.at)   -- 카카오 연결을 끊은 회원. 다시 로그인하면 돌아옴
    and not exists(select 1 from public.chat_blocks k where k.user_id = auth.uid() and k.target = i.user_id) $$;
-- 신고: 지금 글 하나에 한 건. 하루 10번은 채팅·쪽지 신고와 함께 셈
create or replace function public.intro_report(p_u text, p_reason text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); i public.intros; nk text; c bigint; o uuid; begin
  if me is null or public.chat_ban(me) is not null then return '{"e":"ban"}'; end if;
  if p_reason is null or p_reason not in ('abuse','sex','ad','spam','etc') then return '{"e":"reason"}'; end if;
  select x.user_id into o from public.intros x where x.tag = p_u and x.user_id <> me;
  if o is null then return '{"e":"gone"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('intro' || o::text, 0));   -- 적기(intro_set)·다른 신고와 한 번에 하나씩: 아래에서 잠근 신고 번호가 끝날 때까지 안 바뀜 (2026-12-28 2차 감사: 바뀌면 운영자 처리와 서로 기다림)
  perform 1 from public.chat_cases k where k.msg_id = (select x.case_id from public.intros x where x.user_id = o) for share;   -- chat_cases부터 잠금
  select * into i from public.intros where user_id = o and body is not null and not hidden for update;
  if not found then return '{"e":"gone"}'; end if;
  c := i.case_id;
  if c is not null and exists(select 1 from public.chat_cases where msg_id = c and done_at is not null) then return '{"ok":true}'; end if;   -- 운영자가 이미 본 글
  if exists(select 1 from public.chat_reports where msg_id = c and reporter = me) then return '{"ok":true}'; end if;
  if not public.chat_is_admin(me) and (select count(*) from public.chat_reports where reporter = me and at > now() - interval '24 hours') >= 10 then return '{"e":"limit"}'; end if;
  if c is null or not exists(select 1 from public.chat_cases where msg_id = c) then
    c := nextval('public.intro_seq'); nk := coalesce((select w.nick from public.chat_who(i.user_id) w), '다이버');
    insert into public.chat_cases(msg_id, hash, nick, body, said_at, ctx) values (c, public.chat_hash(i.user_id), nk, i.body, i.at, jsonb_build_array(jsonb_build_object('id', c, 'n', nk, 't', i.body, 'at', i.at)));
    update public.intros set case_id = c where user_id = i.user_id;
  end if;
  insert into public.chat_reports(msg_id, reporter, reason) values (c, me, p_reason) on conflict do nothing;
  return '{"ok":true}';
end $$;

-- ── 운영자 '신고 확인'에 소개도 나오게 ── supabase_admin.sql의 두 함수에 소개 줄만 더한 것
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

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and (p.proname like 'intro\_%' or p.proname in ('chat_admin_list','chat_admin_act')) loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n not in ('intro_norm','intro_call','intro_why') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
notify pgrst, 'reload schema';
