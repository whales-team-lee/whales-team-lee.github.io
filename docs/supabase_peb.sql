-- 조약돌·조개껍질 함께 옮기기 (2026-12-23 사용자). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 옮긴 자리는 그대로 남는다.
-- 카카오 회원은 모두 같은 자리의 돌 127개(조약돌 79 · 조개껍질 48, 처음 자리는 WHALES 글자 — tools/build_peb_text.py)를 본다. 비회원도 같은 자리를 보기만 한다(peb_view, 2026-12-25).
-- 한 사람이 든 돌은 다른 사람이 못 든다. 든 채 30초 동안 소식이 없으면 원래 있던 자리로 돌아간다. 자동 초기화는 없고 운영자만 '처음 배치로'(peb_reset).
-- 돌 번호 = m13/walk.json pebbles 번호. x·y가 null이면 walk.json 처음 자리. 돌을 더하거나 빼면 아래 목록도 고치고 다시 실행할 것.
-- v = 바뀐 순서 번호. 게임은 마지막에 받은 번호 뒤로 바뀐 돌만 받는다(전송량 줄이기). 번호가 저장 순서와 어긋나지 않게 바꾸는 일은 peb_lock 하나씩.
create sequence if not exists public.peb_seq;
create table if not exists public.peb_pos (
  id      text primary key,
  x       real, y real,
  v       bigint not null default 0,
  holder  uuid references auth.users(id) on delete set null,   -- 들고 있는 사람 (내려놓으면 지움, 누가 옮겼는지는 남기지 않음)
  held_at timestamptz
);
alter table public.peb_pos enable row level security;
revoke all on public.peb_pos from anon, authenticated;
revoke all on sequence public.peb_seq from anon, authenticated;
insert into public.peb_pos(id) select unnest(array['100','101','102','103','104','105','106','107','108','109','110','111','112','113','114','115','116','117','118','119','120','121','122','123','124','125','126','127','128','129','130','131','132','133','134','135','d01','d02','d03','d04','d05','d06','d07','d08','d09','d10','d11','d12','d13','d14','d15','d16','d17','d18','d19','d20','d21','d22','d23','d24','d25','d26','d27','d28','d29','d30','d31','d32','d33','d34','d35','d36','d37','d38','d39','d40','d41','d42','d43','s01','s02','s03','s04','s05','s06','s07','s08','s09','s10','s11','s12','s13','s14','s15','s16','s17','s18','s19','s20','s21','s22','s23','s24','s25','s26','s27','s28','s29','s30','s31','s32','s33','s34','s35','s36','s37','s38','s39','s40','s41','s42','s43','s44','s45','s46','s47','s48']) on conflict do nothing;

create or replace function public.peb_lock(p_wait boolean) returns boolean language plpgsql set search_path = '' as $$
begin
  if p_wait then perform pg_advisory_xact_lock(20261223, 1); return true; end if;
  return pg_try_advisory_xact_lock(20261223, 1);
end $$;

-- 바뀐 돌 받기. p.after = 마지막에 받은 번호(-1이면 처음부터), p.h = 내가 들고 있는 돌
create or replace function public.peb_sync(p jsonb) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); a bigint; r jsonb; begin
  if me is null then return '{"e":"login"}'; end if;
  a := case when p->>'after' ~ '^-?[0-9]{1,15}$' then (p->>'after')::bigint else -1 end;
  if p->>'h' is not null then update public.peb_pos set held_at = now() where id = p->>'h' and holder = me; end if;
  if exists (select 1 from public.peb_pos where held_at < now() - interval '30 seconds') and public.peb_lock(false) then
    update public.peb_pos set holder = null, held_at = null, v = nextval('public.peb_seq') where held_at < now() - interval '30 seconds';
  end if;
  select jsonb_build_object('v', coalesce(max(v), 0), 's', coalesce(jsonb_agg(jsonb_build_array(id, x, y, v,
      case when held_at is null or holder is null then null when holder = me then '1' else public.chat_tag(holder) end) order by id) filter (where v > a), '[]')) into r from public.peb_pos;
  return r;
end $$;

-- 비회원이 보기: 돌 자리만. 누가 들고 있는지는 보내지 않음 (2026-12-25)
create or replace function public.peb_view(p_after bigint) returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('v', coalesce(max(v), 0), 's', coalesce(jsonb_agg(jsonb_build_array(id, x, y, v) order by id) filter (where v > coalesce(p_after, -1)), '[]')) from public.peb_pos;
$$;

-- 들기: 다른 사람이 들고 있으면 held
create or replace function public.peb_take(p_id text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); n bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  perform public.peb_lock(true);
  update public.peb_pos set holder = null, held_at = null, v = nextval('public.peb_seq') where holder = me and id <> p_id;   -- 한 번에 하나만
  update public.peb_pos set holder = me, held_at = now(), v = nextval('public.peb_seq')
    where id = p_id and (holder is null or holder = me or held_at is null or held_at < now() - interval '30 seconds') returning v into n;
  if not found then return '{"e":"held"}'; end if;
  return jsonb_build_object('ok', true, 'v', n);
end $$;

-- 내려놓기: 내가 들고 있을 때만, 해변 범위 안만 (자세한 해변 모양·걷는 자리는 게임이 봄)
create or replace function public.peb_put(p_id text, p_x real, p_y real) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); n bigint; begin
  if me is null then return '{"e":"login"}'; end if;
  if p_x is null or p_y is null or not (p_x between 12 and 348 and p_y between 137 and 221) then return '{"e":"pos"}'; end if;
  perform public.peb_lock(true);
  update public.peb_pos set x = p_x, y = p_y, holder = null, held_at = null, v = nextval('public.peb_seq') where id = p_id and holder = me returning v into n;
  if not found then return '{"e":"lost"}'; end if;
  return jsonb_build_object('ok', true, 'v', n);
end $$;

-- 운영자: 모두 처음 배치로
create or replace function public.peb_reset() returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null or not public.chat_is_admin(auth.uid()) then return '{"e":"admin"}'; end if;
  perform public.peb_lock(true);
  update public.peb_pos set x = null, y = null, holder = null, held_at = null, v = nextval('public.peb_seq') where x is not null or held_at is not null;
  return '{"ok":true}';
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'peb\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('peb_sync', 'peb_take', 'peb_put', 'peb_reset') then execute format('grant execute on function %s to authenticated', f.s); end if;
    if f.n = 'peb_view' then execute format('grant execute on function %s to anon, authenticated', f.s); end if;
  end loop; end $$;
