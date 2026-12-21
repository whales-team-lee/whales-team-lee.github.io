-- 바라는 점 (2026-12-21). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다(chat_admins 표, chat_who·chat_ban·chat_bad·chat_is_admin 함수를 씀).
-- 카카오 회원만 쓸 수 있다(비회원은 쪽지·채팅처럼 쓸 수 없음, 2026-12-21 사용자). 운영자는 ☰ 운영자 칸 '바라는 점 확인'에서 본다.
-- 표는 아무도 직접 읽거나 쓸 수 없고(권한 없음 + RLS), 아래 함수로만 다룬다.
-- 보관: 쓴 날부터 1년 (하루 한 번 자동 삭제). 회원이 탈퇴하면 함께 지워진다 (개인정보 처리방침에 적은 약속).
create extension if not exists pg_cron;

create table if not exists public.wish_messages (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users(id) on delete cascade,
  nick       text not null,
  body       text not null check (char_length(body) between 2 and 500),
  done_at    timestamptz,                       -- 운영자가 확인한 시각
  created_at timestamptz not null default now()
);
create index if not exists wish_user on public.wish_messages(user_id, created_at desc);
create index if not exists wish_time on public.wish_messages(created_at desc);
alter table public.wish_messages enable row level security;
revoke all on public.wish_messages from anon, authenticated;

-- 남기기: 2~500자, 욕설 막음, 하루 5개까지, 계정 정지면 못 씀
create or replace function public.wish_send(p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); t text := btrim(coalesce(p_body, '')); n integer; w record; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  if char_length(t) < 2 then return '{"e":"short"}'; end if;
  if char_length(t) > 500 then return '{"e":"long"}'; end if;
  if public.chat_bad(t) then return '{"e":"bad"}'; end if;
  select count(*) into n from public.wish_messages where user_id = me and created_at > now() - interval '24 hours';
  if n >= 5 then return '{"e":"many"}'; end if;
  select * into w from public.chat_who(me);
  insert into public.wish_messages(user_id, nick, body) values (me, coalesce(nullif(w.nick, ''), '다이버'), t);
  return '{"ok":true}';
end $$;

-- 내가 남긴 것 (최근 20개)
create or replace function public.wish_mine() returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('t', body, 'at', created_at, 'ok', done_at is not null) order by created_at desc), '[]')
  from (select body, created_at, done_at from public.wish_messages where user_id = auth.uid() order by created_at desc limit 20) q $$;

-- 운영자: 목록 (확인 안 한 것 / 확인한 것, 최근 200개)
create or replace function public.wish_admin_list(p_done boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.chat_is_admin(auth.uid()) then return '{"e":"admin"}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'n', nick, 't', body, 'at', created_at, 'ok', done_at) order by created_at desc), '[]')
    from (select * from public.wish_messages where (done_at is not null) = coalesce(p_done, false) order by created_at desc limit 200) q),
    'wait', (select count(*) from public.wish_messages where done_at is null));
end $$;

-- 운영자: 확인함 / 다시 확인 안 함으로
create or replace function public.wish_admin_done(p_id bigint, p_ok boolean default true) returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  if not public.chat_is_admin(auth.uid()) then return '{"e":"admin"}'; end if;
  update public.wish_messages set done_at = case when p_ok then now() end where id = p_id;
  return '{"ok":true}';
end $$;

-- 1년 지난 것 지우기 (하루 한 번)
create or replace function public.wish_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.wish_messages where created_at < now() - interval '1 year' $$;
select cron.unschedule('wish-clean') where exists (select 1 from cron.job where jobname = 'wish-clean');
select cron.schedule('wish-clean', '17 4 * * *', 'select public.wish_clean()');

-- 부를 수 있는 함수만 열기 (회원만, wish_clean은 아무도 못 부름)
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'wish\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('wish_send','wish_mine','wish_admin_list','wish_admin_done') then
      execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
