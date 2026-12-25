-- 공동구매(GROUP BUY) (2026-12-19). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다(운영자 표 chat_admins, chat_who·chat_tag·chat_ban 함수를 씀).
-- 기준 문서: 공동구매 개발지침서 V01. 진주는 여기 어디에도 쓰지 않는다. 결제·배송·환불은 스마트스토어가 하고, 여기에는 주문자 이름·주소·연락처를 저장하지 않는다.
-- 표는 아무도 직접 읽거나 쓸 수 없고(권한 없음 + RLS), 아래 함수로만 다룬다.
--   누구나(비회원 포함): gbuy_list  /  회원: gbuy_code·gbuy_click·gbuy_claim·gbuy_my  /  운영자: gbuy_admin_*
-- 보관: 구매코드는 탈퇴할 때까지 / 주문번호 신청·사은품 지급 기록은 만든 날부터 1년 (하루 한 번 자동 삭제). 회원이 탈퇴하면 함께 지워진다.
-- 사진: Storage 'gbuy' 칸(누구나 볼 수 있음, 올리기·지우기는 운영자만). 사진 주소만 gbuy_images에 적는다.
create extension if not exists pg_cron;

-- 공동구매 하나 = 한 줄. 진행 칸(slot) 1~3, 끝난 것은 archived로 칸을 비운다.
create table if not exists public.gbuy_items (
  id          bigint generated always as identity primary key,
  slot        integer not null check (slot between 1 and 3),
  archived    boolean not null default false,
  title       text not null check (char_length(title) between 1 and 60),
  store_url   text not null default '' check (store_url = '' or store_url ~ '^https://[^\s]+$'),
  options     text[] not null default '{}',   -- 한 칸 = 선택지 하나, 또는 분류 하나('색상<탭>블랙<탭>블루', 2026-12-25)
  story       text not null default '' check (char_length(story) <= 2000),
  list_price  integer not null check (list_price between 0 and 100000000),
  price       integer not null check (price between 0 and 100000000),
  target_qty  integer not null check (target_qty between 1 and 100000),
  max_qty     integer check (max_qty is null or max_qty between 1 and 100000),   -- 비우면 무제한
  order_start timestamptz not null,
  order_end   timestamptz not null,
  ship_date   date not null,
  lead_text   text not null default '' check (char_length(lead_text) <= 30), -- 발주·입고 '약 2~3주'
  status      text not null default 'ready' check (status in ('ready','open','reached','closed','shipped','failed')),
  current_qty integer not null default 0 check (current_qty between 0 and 100000),
  created_at  timestamptz not null default now(),
  check (order_end > order_start),
  check (max_qty is null or max_qty >= target_qty)
);
-- 게임 사은품 있음(체크박스, 2026-12-25). 꺼져 있으면 손님 화면에 사은품이 전혀 안 보이고 지급·신청도 안 됨. 처음 더할 때만 사은품이 이미 있는 것을 켬
do $$ begin
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'gbuy_items' and column_name = 'gift_on') then
    alter table public.gbuy_items add column gift_on boolean not null default false;
    if to_regclass('public.gbuy_gifts') is not null then update public.gbuy_items g set gift_on = true where exists (select 1 from public.gbuy_gifts x where x.gbuy_id = g.id); end if;
  end if; end $$;
create unique index if not exists gbuy_items_slot on public.gbuy_items(slot) where not archived;

create table if not exists public.gbuy_images (
  id         bigint generated always as identity primary key,
  gbuy_id    bigint not null references public.gbuy_items(id) on delete cascade,
  kind       text not null check (kind in ('photo','detail')),   -- photo 1:1 최대 5장(1번 = 썸네일) / detail 세로 상세페이지
  ord        integer not null default 0,
  path       text not null check (path ~ '^[0-9]+/[A-Za-z0-9_.-]+$'),   -- Storage 'gbuy' 칸 안의 경로
  width      integer, height integer
);
create index if not exists gbuy_images_g on public.gbuy_images(gbuy_id, kind, ord);

-- 게임 사은품. tier_qty가 비면 기본 사은품, 숫자면 그 구매 수를 넘었을 때 추가. 아이템은 게임 안 아이템 이름(item_id)
create table if not exists public.gbuy_gifts (
  id        bigint generated always as identity primary key,
  gbuy_id   bigint not null references public.gbuy_items(id) on delete cascade,
  tier_qty  integer check (tier_qty is null or tier_qty between 1 and 100000),
  item_id   text not null check (item_id ~ '^[a-z0-9_]{1,30}$'),
  enabled   boolean not null default true,
  added_at  timestamptz not null default now()
);
create index if not exists gbuy_gifts_g on public.gbuy_gifts(gbuy_id);

create table if not exists public.gbuy_news (
  id         bigint generated always as identity primary key,
  gbuy_id    bigint not null references public.gbuy_items(id) on delete cascade,
  body       text not null check (char_length(body) between 1 and 1000),
  created_at timestamptz not null default now()
);
-- 익명 '구매 소식': 운영자가 구매 수를 올리면 늘어난 만큼 자동으로 한 줄
create table if not exists public.gbuy_feed (
  id         bigint generated always as identity primary key,
  gbuy_id    bigint not null references public.gbuy_items(id) on delete cascade,
  n          integer not null check (n > 0),
  created_at timestamptz not null default now()
);
create index if not exists gbuy_feed_g on public.gbuy_feed(gbuy_id, created_at desc);

-- 구매코드: 회원마다 하나, 바뀌지 않음. 숫자 4자리 + 영문 대문자 1자(I·O 뺌)
create table if not exists public.gbuy_codes (
  code       text primary key check (code ~ '^[0-9]{4}[A-HJ-NP-Z]$'),
  user_id    uuid not null unique references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
-- '스토어로 가기'를 누른 기록 (2026-12-25): 관리자 '사은품 지급' 목록에 '결제 확인 전'으로 나옴. 결제했다는 뜻은 아님. 사은품을 켠 공동구매만, 한 사람에 한 줄
create table if not exists public.gbuy_clicks (
  gbuy_id    bigint not null references public.gbuy_items(id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  clicked_at timestamptz not null default now(),
  primary key (gbuy_id, user_id)
);
create index if not exists gbuy_clicks_u on public.gbuy_clicks(user_id);
-- 구매코드를 빠뜨린 사람이 주문번호로 낸 신청
create table if not exists public.gbuy_claims (
  id         bigint generated always as identity primary key,
  gbuy_id    bigint not null references public.gbuy_items(id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  order_no   text not null check (order_no ~ '^[0-9]{8,20}$'),
  status     text not null default 'wait' check (status in ('wait','ok','no')),
  created_at timestamptz not null default now(),
  done_at    timestamptz
);
create unique index if not exists gbuy_claims_wait on public.gbuy_claims(gbuy_id, user_id) where status = 'wait';
-- 사은품 지급 기록. 같은 사람·같은 공동구매·같은 사은품은 한 번만
create table if not exists public.gbuy_grants (
  id         bigint generated always as identity primary key,
  gbuy_id    bigint not null references public.gbuy_items(id) on delete cascade,
  gift_id    bigint not null references public.gbuy_gifts(id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  source     text not null check (source in ('code','order_no')),
  ref        text not null,                      -- 구매코드 또는 주문번호
  granted_at timestamptz not null default now(),
  revoked_at timestamptz,
  unique (gbuy_id, user_id, gift_id)
);
create index if not exists gbuy_grants_u on public.gbuy_grants(user_id);

do $$ declare t text; begin
  foreach t in array array['gbuy_items','gbuy_images','gbuy_gifts','gbuy_news','gbuy_feed','gbuy_codes','gbuy_claims','gbuy_grants','gbuy_clicks'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop; end $$;

-- ── 잠금: 주문이 시작되면 가격·목표·최대 수량·날짜는 못 바꾸고, 사은품은 더하기만 ──
create or replace function public.gbuy_started(p bigint) returns boolean language sql stable security definer set search_path = '' as $$
  select coalesce((select order_start <= now() from public.gbuy_items where id = p), false) $$;
create or replace function public.gbuy_lock_item() returns trigger language plpgsql set search_path = '' as $$
begin
  if old.order_start <= now() and (new.list_price, new.price, new.target_qty, new.max_qty, new.order_start, new.order_end, new.ship_date)
     is distinct from (old.list_price, old.price, old.target_qty, old.max_qty, old.order_start, old.order_end, old.ship_date) then
    raise exception 'locked' using errcode = 'P0001', hint = '주문이 시작된 뒤에는 가격·목표·최대 수량·날짜를 바꿀 수 없어요';
  end if;
  return new;
end $$;
drop trigger if exists gbuy_lock_item on public.gbuy_items;
create trigger gbuy_lock_item before update on public.gbuy_items for each row execute function public.gbuy_lock_item();
create or replace function public.gbuy_lock_gift() returns trigger language plpgsql set search_path = '' as $$
begin
  if public.gbuy_started(old.gbuy_id) then
    if tg_op = 'DELETE' or (old.enabled and not new.enabled) or new.tier_qty is distinct from old.tier_qty or new.item_id <> old.item_id or new.gbuy_id <> old.gbuy_id then
      raise exception 'locked' using errcode = 'P0001', hint = '주문이 시작된 뒤에는 사은품을 더하기만 할 수 있어요';
    end if;
  end if;
  if tg_op = 'DELETE' then return old; end if;
  return new;
end $$;
drop trigger if exists gbuy_lock_gift on public.gbuy_gifts;
create trigger gbuy_lock_gift before update or delete on public.gbuy_gifts for each row execute function public.gbuy_lock_gift();

-- ── 안에서만 쓰는 함수 ──
create or replace function public.gbuy_need_admin() returns void language plpgsql stable security definer set search_path = '' as $$
begin if not exists(select 1 from public.chat_admins where user_id = auth.uid()) then raise exception 'admin only' using errcode = '42501'; end if; end $$;
-- 손님에게 숨길 공동구매: 상태가 '준비중'이거나 상품명이 '[시험]'으로 시작하면 운영자에게만 보임 (2026-12-25 시험 공동구매)
create or replace function public.gbuy_hid(p_st text, p_title text) returns boolean language sql immutable set search_path = '' as $$
  select p_st = 'ready' or left(btrim(p_title), 4) = '[시험]' $$;
-- 한 공동구매를 화면에 보낼 모양으로 (p_all이면 운영자용: 끈 사은품·사진 id까지)
create or replace function public.gbuy_json(p bigint, p_all boolean default false) returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('id', g.id, 'slot', g.slot, 'title', g.title, 'url', g.store_url, 'opt', to_jsonb(g.options), 'story', g.story,
    'lp', g.list_price, 'p', g.price, 'tq', g.target_qty, 'mq', g.max_qty, 'os', g.order_start, 'oe', g.order_end, 'sd', g.ship_date,
    'lead', g.lead_text, 'st', g.status, 'q', g.current_qty, 'arch', g.archived, 'hid', public.gbuy_hid(g.status, g.title), 'started', g.order_start <= now(), 'gon', g.gift_on,
    'img', coalesce((select jsonb_agg(jsonb_build_object('id', i.id, 'k', i.kind, 'p', i.path, 'w', i.width, 'h', i.height) order by i.kind, i.ord, i.id) from public.gbuy_images i where i.gbuy_id = g.id), '[]'),
    'gift', coalesce((select jsonb_agg(jsonb_build_object('id', x.id, 't', x.tier_qty, 'it', x.item_id, 'on', x.enabled) order by x.tier_qty nulls first, x.id) from public.gbuy_gifts x where x.gbuy_id = g.id and (p_all or (g.gift_on and x.enabled))), '[]'),
    'news', coalesce((select jsonb_agg(jsonb_build_object('id', n.id, 'b', n.body, 'at', n.created_at) order by n.created_at desc) from (select * from public.gbuy_news where gbuy_id = g.id order by created_at desc limit 20) n), '[]'),
    'feed', coalesce((select jsonb_agg(jsonb_build_object('n', f.n, 'at', f.created_at) order by f.created_at desc) from (select * from public.gbuy_feed where gbuy_id = g.id order by created_at desc limit 30) f), '[]'))
  from public.gbuy_items g where g.id = p $$;
-- 지금 받을 수 있는 사은품(기본 + 달성한 단계)
create or replace function public.gbuy_due_gifts(p bigint) returns setof bigint language sql stable security definer set search_path = '' as $$
  select x.id from public.gbuy_gifts x join public.gbuy_items g on g.id = x.gbuy_id
  where x.gbuy_id = p and g.gift_on and x.enabled and (x.tier_qty is null or g.current_qty >= x.tier_qty) $$;
-- 한 사람에게 그 공동구매 사은품을 지급(이미 받은 것은 건너뜀, 회수했던 것은 다시 살림)
create or replace function public.gbuy_give(p_gb bigint, p_user uuid, p_src text, p_ref text) returns integer language plpgsql security definer set search_path = '' as $$
declare n integer; begin
  insert into public.gbuy_grants(gbuy_id, gift_id, user_id, source, ref)
    select p_gb, d, p_user, p_src, p_ref from public.gbuy_due_gifts(p_gb) d
    on conflict (gbuy_id, user_id, gift_id) do update set revoked_at = null, granted_at = case when gbuy_grants.revoked_at is null then gbuy_grants.granted_at else now() end
    where gbuy_grants.revoked_at is not null;
  get diagnostics n = row_count; return n;
end $$;

-- ── 누구나 (비회원 포함) ──
-- 진행 중인 공동구매(준비중·시험·보관 제외) 최대 3개. 운영자는 준비중·시험도 봄
create or replace function public.gbuy_list() returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(public.gbuy_json(g.id) order by g.slot), '[]') from public.gbuy_items g where not g.archived
    and (not public.gbuy_hid(g.status, g.title) or exists(select 1 from public.chat_admins where user_id = auth.uid())) $$;

-- ── 회원 ──
-- 내 구매코드 (처음 부르면 만듦)
create or replace function public.gbuy_code() returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); c text; i integer := 0; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  select code into c from public.gbuy_codes where user_id = me;
  while c is null and i < 50 loop
    i := i + 1;
    begin
      insert into public.gbuy_codes(code, user_id)
        values (lpad((floor(random() * 10000))::int::text, 4, '0') || substr('ABCDEFGHJKLMNPQRSTUVWXYZ', 1 + floor(random() * 24)::int, 1), me)
        returning code into c;
    exception when unique_violation then
      select code into c from public.gbuy_codes where user_id = me;   -- 두 기기에서 동시에 만든 경우
    end;
  end loop;
  if c is null then return '{"e":"full"}'; end if;
  return jsonb_build_object('code', c);
end $$;
-- 주문번호로 사은품 신청. 공동구매마다 기다리는 신청 하나, 하루 5번까지
create or replace function public.gbuy_claim(p_gb bigint, p_order text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o text := regexp_replace(coalesce(p_order, ''), '[^0-9]', '', 'g'); begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  if not exists(select 1 from public.gbuy_items where id = p_gb and not archived and gift_on
      and (not public.gbuy_hid(status, title) or exists(select 1 from public.chat_admins where user_id = me))) then return '{"e":"gone"}'; end if;
  if o !~ '^[0-9]{8,20}$' then return '{"e":"order"}'; end if;
  if exists(select 1 from public.gbuy_grants where gbuy_id = p_gb and user_id = me and revoked_at is null) then return '{"e":"have"}'; end if;
  if (select count(*) from public.gbuy_claims where user_id = me and created_at > now() - interval '1 day') >= 5 then return '{"e":"many"}'; end if;
  insert into public.gbuy_claims(gbuy_id, user_id, order_no) values (p_gb, me, o)
    on conflict (gbuy_id, user_id) where status = 'wait' do update set order_no = excluded.order_no, created_at = now();
  return '{"ok":true}';
end $$;
-- 스토어로 가기를 누름
create or replace function public.gbuy_click(p_gb bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  if not exists(select 1 from public.gbuy_items where id = p_gb and not archived and gift_on and status in ('open','reached') and now() between order_start and order_end
      and (not public.gbuy_hid(status, title) or exists(select 1 from public.chat_admins where user_id = me))) then return '{"e":"gone"}'; end if;
  insert into public.gbuy_clicks(gbuy_id, user_id) values (p_gb, me) on conflict (gbuy_id, user_id) do update set clicked_at = now();
  return '{"ok":true}';
end $$;
-- 내 사은품: have = 지금 가진 아이템, gone = 회수된 아이템(다른 공동구매로 같은 것을 가졌으면 빠짐), wait = 기다리는 신청
create or replace function public.gbuy_my() returns jsonb language sql stable security definer set search_path = '' as $$
  select case when auth.uid() is null then '{"e":"login"}'::jsonb else jsonb_build_object(
    'have', coalesce((select jsonb_agg(distinct x.item_id) from public.gbuy_grants r join public.gbuy_gifts x on x.id = r.gift_id where r.user_id = auth.uid() and r.revoked_at is null), '[]'),
    'gone', coalesce((select jsonb_agg(distinct x.item_id) from public.gbuy_grants r join public.gbuy_gifts x on x.id = r.gift_id where r.user_id = auth.uid() and r.revoked_at is not null
              and not exists(select 1 from public.gbuy_grants r2 join public.gbuy_gifts x2 on x2.id = r2.gift_id where r2.user_id = auth.uid() and r2.revoked_at is null and x2.item_id = x.item_id)), '[]'),
    'got', coalesce((select jsonb_agg(distinct r.gbuy_id) from public.gbuy_grants r where r.user_id = auth.uid() and r.revoked_at is null), '[]'),
    'wait', coalesce((select jsonb_agg(c.gbuy_id) from public.gbuy_claims c where c.user_id = auth.uid() and c.status = 'wait'), '[]')) end $$;
-- Storage 권한 확인용 (부른 사람 본인이 운영자인지만)
create or replace function public.gbuy_is_admin() returns boolean language sql stable security definer set search_path = '' as $$
  select exists(select 1 from public.chat_admins where user_id = auth.uid()) $$;

-- ── 운영자 ──
create or replace function public.gbuy_admin_all() returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  return jsonb_build_object(
    'items', coalesce((select jsonb_agg(public.gbuy_json(g.id, true) order by g.archived, g.slot, g.id desc) from (select * from public.gbuy_items order by archived, id desc limit 30) g), '[]'),
    'wait', (select count(*) from public.gbuy_claims where status = 'wait'));
end $$;
-- 새로 만들기(p_id 없음) 또는 고치기. 잠긴 칸을 바꾸면 'locked'
create or replace function public.gbuy_admin_save(p_id bigint, p jsonb) returns jsonb language plpgsql security definer set search_path = '' as $$
declare r bigint; begin perform public.gbuy_need_admin();
  if p_id is null then
    insert into public.gbuy_items(slot, title, store_url, options, story, list_price, price, target_qty, max_qty, order_start, order_end, ship_date, lead_text)
    values ((p->>'slot')::int, p->>'title', coalesce(p->>'url', ''), coalesce(array(select jsonb_array_elements_text(p->'opt')), '{}'), coalesce(p->>'story', ''),
      (p->>'lp')::int, (p->>'p')::int, (p->>'tq')::int, nullif(p->>'mq', '')::int, (p->>'os')::timestamptz, (p->>'oe')::timestamptz, (p->>'sd')::date, coalesce(p->>'lead', ''))
    returning id into r;
  else
    update public.gbuy_items set title = p->>'title', store_url = coalesce(p->>'url', ''), options = coalesce(array(select jsonb_array_elements_text(p->'opt')), '{}'), story = coalesce(p->>'story', ''),
      list_price = (p->>'lp')::int, price = (p->>'p')::int, target_qty = (p->>'tq')::int, max_qty = nullif(p->>'mq', '')::int,
      order_start = (p->>'os')::timestamptz, order_end = (p->>'oe')::timestamptz, ship_date = (p->>'sd')::date, lead_text = coalesce(p->>'lead', '')
    where id = p_id returning id into r;
    if r is null then return '{"e":"gone"}'; end if;
  end if;
  return jsonb_build_object('ok', true, 'id', r);
exception
  when unique_violation then return '{"e":"slot"}';
  when check_violation or not_null_violation or invalid_parameter_value or invalid_text_representation or invalid_datetime_format or datetime_field_overflow or numeric_value_out_of_range then return '{"e":"value"}';
  when raise_exception then if sqlerrm = 'locked' then return '{"e":"locked"}'; end if; raise;
end $$;
-- 상태 바꾸기 · 보관(칸 비우기)
create or replace function public.gbuy_admin_status(p_id bigint, p_st text, p_arch boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  update public.gbuy_items set status = p_st, archived = p_arch where id = p_id;
  if not found then return '{"e":"gone"}'; end if;
  return '{"ok":true}';
exception when check_violation then return '{"e":"value"}';
end $$;
-- 시험 공동구매([시험]) 지우기: 진짜 공동구매는 지울 수 없음. 지급한 사은품은 먼저 회수. 사진 경로를 돌려주면 화면이 Storage에서도 지움
create or replace function public.gbuy_admin_del(p_id bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare t text; ph jsonb; begin perform public.gbuy_need_admin();
  select title into t from public.gbuy_items where id = p_id for update;
  if t is null then return '{"e":"gone"}'; end if;
  if left(btrim(t), 4) <> '[시험]' then return '{"e":"real"}'; end if;
  if exists(select 1 from public.gbuy_grants where gbuy_id = p_id and revoked_at is null) then return '{"e":"given"}'; end if;
  select coalesce(jsonb_agg(path), '[]') into ph from public.gbuy_images where gbuy_id = p_id;
  delete from public.gbuy_items where id = p_id;
  return jsonb_build_object('ok', true, 'paths', ph);
end $$;
-- 지금 구매 수(취소 제외). 늘어난 만큼 익명 구매 소식이 생김
create or replace function public.gbuy_admin_qty(p_id bigint, p_q integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare o integer; begin perform public.gbuy_need_admin();
  select current_qty into o from public.gbuy_items where id = p_id for update;
  if o is null then return '{"e":"gone"}'; end if;
  if p_q is null or p_q < 0 or p_q > 100000 then return '{"e":"value"}'; end if;
  update public.gbuy_items set current_qty = p_q where id = p_id;
  if p_q > o then insert into public.gbuy_feed(gbuy_id, n) values (p_id, p_q - o); end if;
  return '{"ok":true}';
end $$;
create or replace function public.gbuy_admin_news(p_id bigint, p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  insert into public.gbuy_news(gbuy_id, body) values (p_id, btrim(p_body));
  return '{"ok":true}';
exception when check_violation or foreign_key_violation then return '{"e":"value"}';
end $$;
-- 사진: 올린 뒤 경로 적기 / 지우기 / 순서 (p_ids 순서대로 0,1,2…)
-- 공지(새소식) 고치기, 글이 비면 지우기 (2026-12-25). 올린 시각은 그대로
create or replace function public.gbuy_admin_news_set(p_news bigint, p_body text) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  if coalesce(btrim(p_body), '') = '' then delete from public.gbuy_news where id = p_news; else update public.gbuy_news set body = p_body where id = p_news; end if;
  if not found then return '{"e":"nonews"}'; end if;
  return '{"ok":true}';
exception when check_violation then return '{"e":"value"}';
end $$;
create or replace function public.gbuy_admin_img_add(p_id bigint, p_kind text, p_path text, p_w integer, p_h integer) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  if p_kind = 'photo' and (select count(*) from public.gbuy_images where gbuy_id = p_id and kind = 'photo') >= 5 then return '{"e":"five"}'; end if;
  if split_part(p_path, '/', 1) <> p_id::text then return '{"e":"value"}'; end if;
  insert into public.gbuy_images(gbuy_id, kind, ord, path, width, height)
    values (p_id, p_kind, coalesce((select max(ord) + 1 from public.gbuy_images where gbuy_id = p_id and kind = p_kind), 0), p_path, p_w, p_h);
  return '{"ok":true}';
exception when check_violation or foreign_key_violation then return '{"e":"value"}';
end $$;
create or replace function public.gbuy_admin_img_del(p_img bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare p text; begin perform public.gbuy_need_admin();
  delete from public.gbuy_images where id = p_img returning path into p;
  return jsonb_build_object('ok', p is not null, 'path', p);   -- 화면이 Storage에서도 같은 경로를 지움
end $$;
create or replace function public.gbuy_admin_img_ord(p_ids bigint[]) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  update public.gbuy_images i set ord = o.n - 1 from unnest(p_ids) with ordinality o(id, n) where i.id = o.id;
  return '{"ok":true}';
end $$;
-- 사은품: 더하기 / 켜기·끄기·지우기(주문 시작 전에만, 시작 뒤에는 켜기만)
create or replace function public.gbuy_admin_gift_add(p_id bigint, p_tier integer, p_item text) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  if p_tier is null and exists(select 1 from public.gbuy_gifts where gbuy_id = p_id and tier_qty is null) then return '{"e":"base"}'; end if;
  if p_tier is not null and (select count(*) from public.gbuy_gifts where gbuy_id = p_id and tier_qty is not null) >= 3 then return '{"e":"three"}'; end if;
  insert into public.gbuy_gifts(gbuy_id, tier_qty, item_id) values (p_id, p_tier, p_item);
  return '{"ok":true}';
exception when check_violation or foreign_key_violation then return '{"e":"value"}';
end $$;
-- '게임 사은품 있음' 체크박스. 사은품을 켜 둔 채 주문이 시작됐거나 이미 지급했으면 끌 수 없음
create or replace function public.gbuy_admin_gift_on(p_id bigint, p_on boolean) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  if not p_on and exists(select 1 from public.gbuy_grants where gbuy_id = p_id and revoked_at is null) then return '{"e":"given"}'; end if;
  if not p_on and public.gbuy_started(p_id) and exists(select 1 from public.gbuy_gifts where gbuy_id = p_id and enabled) then return '{"e":"gifted"}'; end if;
  update public.gbuy_items set gift_on = coalesce(p_on, false) where id = p_id;
  if not found then return '{"e":"gone"}'; end if;
  return '{"ok":true}';
end $$;
create or replace function public.gbuy_admin_gift_set(p_gift bigint, p_on boolean, p_del boolean default false) returns jsonb language plpgsql security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  if p_del then delete from public.gbuy_gifts where id = p_gift; else update public.gbuy_gifts set enabled = p_on where id = p_gift; end if;
  return '{"ok":true}';
exception when raise_exception then if sqlerrm = 'locked' then return '{"e":"locked"}'; end if; raise;
end $$;
-- 구매코드로 사람 찾기 (대소문자·앞뒤 빈칸 무시)
create or replace function public.gbuy_admin_find(p_code text) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare u uuid; w record; begin perform public.gbuy_need_admin();
  select user_id into u from public.gbuy_codes where code = upper(btrim(coalesce(p_code, '')));
  if u is null then return '{"e":"nocode"}'; end if;
  select * into w from public.chat_who(u);
  return jsonb_build_object('code', upper(btrim(p_code)), 'u', public.chat_tag(u), 'nick', coalesce(w.nick, '다이버'), 'lv', w.lv, 'look', w.look,
    'got', coalesce((select jsonb_agg(distinct gbuy_id) from public.gbuy_grants where user_id = u and revoked_at is null), '[]'));
end $$;
-- 구매코드로 지급 / 회수
create or replace function public.gbuy_admin_give(p_gb bigint, p_code text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare u uuid; c text := upper(btrim(coalesce(p_code, ''))); n integer; begin perform public.gbuy_need_admin();
  select user_id into u from public.gbuy_codes where code = c;
  if u is null then return '{"e":"nocode"}'; end if;
  if exists(select 1 from public.gbuy_grants where gbuy_id = p_gb and user_id = u and revoked_at is null) then return '{"e":"have"}'; end if;
  if not exists(select 1 from public.gbuy_due_gifts(p_gb)) then return '{"e":"nogift"}'; end if;
  n := public.gbuy_give(p_gb, u, 'code', c);
  return jsonb_build_object('ok', true, 'n', n);
end $$;
-- 여러 명에게 한꺼번에 지급 (p_codes = 구매코드 목록, 200명까지). n = 이번에 받은 사람 수, 이미 받은 사람은 건너뜀
create or replace function public.gbuy_admin_give_many(p_gb bigint, p_codes jsonb) returns jsonb language plpgsql security definer set search_path = '' as $$
declare r record; n integer := 0; begin perform public.gbuy_need_admin();
  if jsonb_typeof(p_codes) <> 'array' or jsonb_array_length(p_codes) not between 1 and 200 then return '{"e":"value"}'; end if;
  if not exists(select 1 from public.gbuy_due_gifts(p_gb)) then return '{"e":"nogift"}'; end if;
  for r in select k.user_id, k.code from public.gbuy_codes k where k.code in (select upper(btrim(x)) from jsonb_array_elements_text(p_codes) x)
      and not exists(select 1 from public.gbuy_grants g where g.gbuy_id = p_gb and g.user_id = k.user_id and g.revoked_at is null) loop
    if public.gbuy_give(p_gb, r.user_id, 'code', r.code) > 0 then n := n + 1; end if;
  end loop;
  return jsonb_build_object('ok', true, 'n', n);
end $$;
-- 한 공동구매의 구매자 목록: 스토어로 간 사람 + 사은품을 받았던 사람. st: wait 결제 확인 전 / on 지급함 / off 회수함
create or replace function public.gbuy_admin_buyers(p_gb bigint) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  return (select coalesce(jsonb_agg(jsonb_build_object('code', q.code, 'nick', coalesce(w.nick, '다이버'), 'lv', w.lv, 'at', q.at, 'st', q.st) order by q.st = 'wait' desc, q.at desc), '[]') from (
    select b.user_id, (select code from public.gbuy_codes where user_id = b.user_id) code, max(b.at) at,
      case when bool_or(b.k = 'on') then 'on' when bool_or(b.k = 'off') then 'off' else 'wait' end st
    from (select user_id, clicked_at at, 'wait' k from public.gbuy_clicks where gbuy_id = p_gb
      union all select user_id, granted_at, case when revoked_at is null then 'on' else 'off' end from public.gbuy_grants where gbuy_id = p_gb) b
    group by b.user_id order by max(b.at) desc limit 500) q, lateral public.chat_who(q.user_id) w where q.code is not null);
end $$;
create or replace function public.gbuy_admin_take(p_gb bigint, p_code text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare u uuid; begin perform public.gbuy_need_admin();
  select user_id into u from public.gbuy_codes where code = upper(btrim(coalesce(p_code, '')));
  if u is null then return '{"e":"nocode"}'; end if;
  update public.gbuy_grants set revoked_at = now() where gbuy_id = p_gb and user_id = u and revoked_at is null;
  if not found then return '{"e":"none"}'; end if;
  return '{"ok":true}';
end $$;
-- 주문번호 신청 목록 / 처리 (ok = 지급, no = 거절)
create or replace function public.gbuy_admin_claims(p_all boolean default false) returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  return (select coalesce(jsonb_agg(q.j order by q.st desc, q.at desc), '[]') from (
    select c.status st, c.created_at at, jsonb_build_object('id', c.id, 'gb', c.gbuy_id, 'title', g.title, 'order', c.order_no, 'st', c.status, 'at', c.created_at, 'done', c.done_at,
      'code', (select code from public.gbuy_codes where user_id = c.user_id), 'nick', coalesce(w.nick, '다이버'), 'lv', w.lv) j
    from public.gbuy_claims c join public.gbuy_items g on g.id = c.gbuy_id, lateral public.chat_who(c.user_id) w
    where p_all or c.status = 'wait' order by c.created_at desc limit 200) q);
end $$;
create or replace function public.gbuy_admin_claim_act(p_claim bigint, p_ok boolean) returns jsonb language plpgsql security definer set search_path = '' as $$
declare c public.gbuy_claims; n integer := 0; begin perform public.gbuy_need_admin();
  select * into c from public.gbuy_claims where id = p_claim and status = 'wait' for update;
  if c.id is null then return '{"e":"cold"}'; end if;
  if p_ok then
    if exists(select 1 from public.gbuy_grants where gbuy_id = c.gbuy_id and user_id = c.user_id and revoked_at is null) then
      update public.gbuy_claims set status = 'no', done_at = now() where id = c.id; return '{"e":"have"}'; end if;
    if not exists(select 1 from public.gbuy_due_gifts(c.gbuy_id)) then return '{"e":"nogift"}'; end if;
    n := public.gbuy_give(c.gbuy_id, c.user_id, 'order_no', c.order_no);
  end if;
  update public.gbuy_claims set status = case when p_ok then 'ok' else 'no' end, done_at = now() where id = c.id;
  return jsonb_build_object('ok', true, 'n', n);
end $$;
-- 지급 기록 (공동구매별, p_st: all / on 지급 중 / off 회수됨)
create or replace function public.gbuy_admin_grants(p_gb bigint default null, p_st text default 'all') returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin perform public.gbuy_need_admin();
  return (select coalesce(jsonb_agg(q.j order by q.at desc), '[]') from (
    select r.granted_at at, jsonb_build_object('gb', r.gbuy_id, 'title', g.title, 'it', x.item_id, 't', x.tier_qty, 'src', r.source, 'ref', r.ref,
      'at', r.granted_at, 'off', r.revoked_at, 'code', (select code from public.gbuy_codes where user_id = r.user_id), 'nick', coalesce(w.nick, '다이버'), 'lv', w.lv) j
    from public.gbuy_grants r join public.gbuy_items g on g.id = r.gbuy_id join public.gbuy_gifts x on x.id = r.gift_id, lateral public.chat_who(r.user_id) w
    where (p_gb is null or r.gbuy_id = p_gb) and (p_st = 'all' or (p_st = 'on' and r.revoked_at is null) or (p_st = 'off' and r.revoked_at is not null))
    order by r.granted_at desc limit 500) q);
end $$;
-- 단계 달성: 이 공동구매에서 사은품을 받고 있는 사람 모두에게 새로 받을 수 있게 된 사은품을 한꺼번에
create or replace function public.gbuy_admin_give_all(p_gb bigint) returns jsonb language plpgsql security definer set search_path = '' as $$
declare r record; n integer := 0; begin perform public.gbuy_need_admin();
  for r in select distinct on (user_id) user_id, source, ref from public.gbuy_grants where gbuy_id = p_gb and revoked_at is null order by user_id, granted_at loop
    n := n + public.gbuy_give(p_gb, r.user_id, r.source, r.ref);
  end loop;
  return jsonb_build_object('ok', true, 'n', n);
end $$;

-- 1년 지난 신청·지급 기록 지우기 (게임 안에서 받은 아이템은 회원 기록에 남음)
create or replace function public.gbuy_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.gbuy_grants where granted_at < now() - interval '1 year';
  delete from public.gbuy_claims where created_at < now() - interval '1 year';
  delete from public.gbuy_clicks where clicked_at < now() - interval '1 year';
$$;

-- 부를 수 있는 함수만 열기 (gbuy_list는 비회원도)
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'gbuy\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n = 'gbuy_list' then execute format('grant execute on function %s to anon, authenticated', f.s);
    elsif f.n in ('gbuy_code','gbuy_claim','gbuy_click','gbuy_admin_buyers','gbuy_admin_give_many','gbuy_my','gbuy_is_admin','gbuy_admin_all','gbuy_admin_save','gbuy_admin_status','gbuy_admin_del','gbuy_admin_qty','gbuy_admin_news','gbuy_admin_news_set',
      'gbuy_admin_img_add','gbuy_admin_img_del','gbuy_admin_img_ord','gbuy_admin_gift_add','gbuy_admin_gift_on','gbuy_admin_gift_set','gbuy_admin_find','gbuy_admin_give','gbuy_admin_take',
      'gbuy_admin_claims','gbuy_admin_claim_act','gbuy_admin_grants','gbuy_admin_give_all') then
      execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;

-- ── 사진 저장 공간 (Storage) ──
-- 누구나 볼 수 있음. 올리기·바꾸기·지우기는 운영자만. 한 장 2MB, jpg·webp·png만
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
  values ('gbuy', 'gbuy', true, 2097152, array['image/jpeg','image/webp','image/png'])
  on conflict (id) do update set public = true, file_size_limit = 2097152, allowed_mime_types = array['image/jpeg','image/webp','image/png'];
drop policy if exists "gbuy admin select" on storage.objects;
drop policy if exists "gbuy admin insert" on storage.objects;
drop policy if exists "gbuy admin update" on storage.objects;
drop policy if exists "gbuy admin delete" on storage.objects;
create policy "gbuy admin select" on storage.objects for select to authenticated using (bucket_id = 'gbuy' and (select public.gbuy_is_admin()));   -- 목록 보기·지우기에 필요 (사진 보기는 공개 주소로 누구나)
create policy "gbuy admin insert" on storage.objects for insert to authenticated with check (bucket_id = 'gbuy' and (select public.gbuy_is_admin()));
create policy "gbuy admin update" on storage.objects for update to authenticated using (bucket_id = 'gbuy' and (select public.gbuy_is_admin()));
create policy "gbuy admin delete" on storage.objects for delete to authenticated using (bucket_id = 'gbuy' and (select public.gbuy_is_admin()));

-- 하루 한 번(새벽 4시 10분, 한국 시각) 지난 기록 지우기
select cron.schedule('gbuy-clean', '10 19 * * *', 'select public.gbuy_clean()');
