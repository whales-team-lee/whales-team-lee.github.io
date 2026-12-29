-- 이 파일을 다시 실행했으면 docs/supabase_buy.sql도 그 뒤에 다시 실행할 것 (econ_buy·econ_sell·econ_check가 옛것으로 돌아감)
-- 진주·XP 서버 검증 (2026-12-23 사용자 '한 번 보상 + 저장 검사'). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → docs/supabase_chat.sql 을 실행해 둔 상태여야 한다 (player_saves 표, chat_is_admin·chat_who 함수를 씀).
--
-- ① 계정당 한 번 받는 보상(가입 축하·튜토리얼 Lv9·졸업·패널 슈트 환급·카본핀 환급)은 게임이 econ_pay로 먼저 물어보고, 처음일 때만 진주를 줌.
--    중고 판매·마린커넥트 상한 밖 보상(대전 목표·방생)도 econ_pay에 기록 (하루·평생 상한).
-- ② 저장할 때(player_saves 넣기·고치기) 서버가 검사: 하루에 늘어난 진주·XP가 하루 최대치를 넘으면 진주·XP는 저장 전 값(+남은 만큼)으로 두고 나머지만 저장.
--    하루 최대치 = 진주 250(문서 하루 최대 161의 약 1.5배) + 그날 econ_pay로 받은 것 / XP 600. XP는 튜토리얼 동안(누적 2,350 이하)은 검사하지 않음.
-- ③ 한 번 받은 표시(wr_welcome·wr_grad·wr_sprefund·wr_cfref·튜토리얼 졸업 wr_tm.done)는 지워도 되돌림.
-- 걸린 기록은 econ_flags → 운영자 ☰ '저장 검사 기록'(econ_flag_list).
-- 날짜는 한국 시각. 숫자를 바꾸면 docs/진주경제_상점.md와 게임(index.html PAYK)도 같이.
-- 2026-12-23 2차 (V150): ④ 산 물건 — 회원이 사면 econ_buy(서버 가격표 econ_items)로 기록(econ_own), 팔면 econ_sell(가진 것인지 확인, 값의 70%까지).
--    저장할 때 새로 생긴 물건은 서버 기록(econ_own)·공동구매 선물(gbuy_grants)이 있어야 남음. 판 물건(econ_sold)을 그대로 두면 뺌.
--    진주 하루 계산은 '늘어난 만큼 − 쓴 만큼(산 값·외치기·쪽지)'으로: 산 뒤 진주를 되돌려 놓으면 걸림.
-- ⑤ OX 퀴즈 정답은 서버 표 quiz_key에만 (정답 넣기는 원본보관/퀴즈/quiz_answers.sql — 공개 저장소에 없음), quiz_check는 비회원도 부름.
-- ⑥ 외치기 진주(첫 외치기 무료, 그다음 5)는 외침이 올라갈 때 서버가 쓴 것으로 기록, 맵 첫 쪽지 3은 게임이 econ_fee로 알림. econ_now = 서버 시각(공식 요가).

create table if not exists public.econ_log (
  id      bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null,
  amount  integer not null check (amount >= 0),
  day     date not null default (now() at time zone 'Asia/Seoul')::date,
  at      timestamptz not null default now()
);
create index if not exists econ_log_user_day on public.econ_log(user_id, day);
drop index if exists public.econ_log_once;  -- 2026-12-23 2차: 'shout1'을 더해 다시 만듦
create unique index if not exists econ_log_once on public.econ_log(user_id, kind) where kind in ('welcome','tut9','grad','sprefund','cfref','shout1');

create table if not exists public.econ_gain (
  user_id uuid not null references auth.users(id) on delete cascade,
  day     date not null,
  p       integer not null default 0,   -- 그날 저장으로 늘어난 진주
  x       integer not null default 0,   -- 그날 저장으로 늘어난 XP
  primary key (user_id, day)
);

create table if not exists public.econ_flags (
  id      bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  what    text not null,                -- pearl · xp · flag
  tried   bigint,                       -- 저장하려던 값
  kept    bigint,                       -- 실제로 남긴 값
  at      timestamptz not null default now()
);
create index if not exists econ_flags_time on public.econ_flags(at desc);

alter table public.econ_log   enable row level security;
alter table public.econ_gain  enable row level security;
alter table public.econ_flags enable row level security;
revoke all on public.econ_log, public.econ_gain, public.econ_flags from anon, authenticated;

-- 숫자 읽기 (기록 값은 글자. 숫자가 아니면 0)
create or replace function public.econ_int(v text) returns bigint language sql immutable set search_path = '' as $$
  select case when v ~ '^-?[0-9]{1,12}$' then v::bigint else 0 end $$;

-- ① 보상 받기: 돌려주는 n = 이번에 줄 진주 (0이면 이미 받았거나 상한)
create or replace function public.econ_pay(p_kind text, p_amt integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); a integer := greatest(coalesce(p_amt, 0), 0); mx integer; d date := (now() at time zone 'Asia/Seoul')::date; used bigint; life bigint; n integer; begin
  if me is null then return '{"e":"login"}'; end if;
  mx := case p_kind when 'welcome' then 100 when 'tut9' then 50 when 'grad' then 400 when 'sprefund' then 80 when 'cfref' then 65
                    when 'mc' then 100 else null end;
  if mx is null then return '{"e":"kind"}'; end if;
  a := least(a, mx);
  if p_kind in ('welcome','tut9','grad','sprefund','cfref') then
    insert into public.econ_log(user_id, kind, amount) values (me, p_kind, a) on conflict do nothing;
    if not found then return '{"n":0,"dup":true}'; end if;
    return jsonb_build_object('n', a);
  end if;
  select coalesce(sum(amount), 0) into used from public.econ_log where user_id = me and kind = p_kind and day = d;
  select coalesce(sum(amount), 0) into life from public.econ_log where user_id = me and kind = 'mc';
  n := least(a, greatest(0, 600 - used)::integer, greatest(0, 3500 - life)::integer);  -- 마린커넥트 상한 밖: 하루 600·평생 3,500 (중고 판매는 econ_sell)
  if n > 0 then insert into public.econ_log(user_id, kind, amount) values (me, p_kind, n); end if;
  return jsonb_build_object('n', n);
end $$;

-- ④ 산 물건 (2026-12-23 2차)
create table if not exists public.econ_items (item text primary key, price integer not null check (price > 0));
create table if not exists public.econ_own (
  user_id uuid not null references auth.users(id) on delete cascade, item text not null, price integer not null, at timestamptz not null default now(),
  primary key (user_id, item));
create table if not exists public.econ_sold (
  user_id uuid not null references auth.users(id) on delete cascade, item text not null, at timestamptz not null default now(),
  primary key (user_id, item));
alter table public.econ_items enable row level security;
alter table public.econ_own   enable row level security;
alter table public.econ_sold  enable row level security;
revoke all on public.econ_items, public.econ_own, public.econ_sold from anon, authenticated;
-- 가격표: 게임 ECON_CAT()와 같게 (새 상품을 넣으면 시험본 콘솔에서 ECON_CAT()을 뽑아 여기를 고치고 다시 실행)
insert into public.econ_items(item, price) values
  ('g_belt', 50),
  ('g_dc_black', 550),
  ('g_dc_white', 550),
  ('g_fin_aurora_cool', 300),
  ('g_fin_aurora_warm', 300),
  ('g_fin_basic', 350),
  ('g_fin_bi2', 450),
  ('g_fin_ice_black', 200),
  ('g_fin_ice_white', 200),
  ('g_fin_mermaid_blue', 250),
  ('g_fin_mermaid_mint', 250),
  ('g_fin_mermaid_orange', 250),
  ('g_fin_mermaid_pink', 250),
  ('g_fin_mermaid_purple', 250),
  ('g_fin_mono1', 650),
  ('g_fin_night_carbon', 750),
  ('g_hcase_black', 100),
  ('g_hcase_blue', 100),
  ('g_hcase_desert_tan', 100),
  ('g_hcase_orange', 100),
  ('g_hcase_silver', 100),
  ('g_hcase_yellow', 100),
  ('g_bag_bk', 110),
  ('g_bag_lv', 110),
  ('g_bag_sk', 110),
  ('g_bag_lm', 110),
  ('g_bag_mt', 110),
  ('g_bag_pk', 110),
  ('g_bag_s_lm', 60),
  ('g_bag_s_mt', 60),
  ('g_bag_s_sk', 60),
  ('g_bag_s_lv', 60),
  ('g_bag_s_pk', 60),
  ('g_mask_black', 30),
  ('g_mask_haenyeo_black', 40),
  ('g_mask_haenyeo_white', 40),
  ('g_mask_jjapollo_black', 40),
  ('g_mask_jjapollo_black_blue', 40),
  ('g_mask_jjapollo_black_pink', 40),
  ('g_mask_jjapollo_black_purple', 40),
  ('g_mask_jjapollo_white', 40),
  ('g_mask_jjapollo_white_gold', 40),
  ('g_mask_jjapollo_white_pink', 40),
  ('g_mask_jjapollo_white_purple', 40),
  ('g_mask_mirror_black', 50),
  ('g_mask_mirror_white', 50),
  ('g_mask_white', 30),
  ('g_nclip_aqua', 30),
  ('g_nclip_azure', 30),
  ('g_nclip_black', 30),
  ('g_nclip_clear', 30),
  ('g_nclip_lime', 30),
  ('g_nclip_navy', 30),
  ('g_nclip_orange', 30),
  ('g_nclip_ruby', 30),
  ('g_robe_a', 150),
  ('g_robe_bb', 150),
  ('g_robe_nv', 150),
  ('g_robe_ol', 150),
  ('g_robe_or', 150),
  ('g_robe_pl', 150),
  ('g_robe_rd', 150),
  ('g_robe_sk', 150),
  ('g_robe_tl', 150),
  ('g_shoe_clog_black', 40),
  ('g_shoe_clog_lavender', 40),
  ('g_shoe_clog_lemon', 40),
  ('g_shoe_clog_mint', 40),
  ('g_shoe_clog_pink', 40),
  ('g_shoe_clog_sky', 40),
  ('g_shoe_flipflop_black', 20),
  ('g_shoe_flipflop_lavender', 20),
  ('g_shoe_flipflop_lemon', 20),
  ('g_shoe_flipflop_mint', 20),
  ('g_shoe_flipflop_pink', 20),
  ('g_shoe_flipflop_sky', 20),
  ('g_w1', 15),
  ('g_w2', 15),
  ('g_w3', 15),
  ('g_w4', 15),
  ('g_w5', 15),
  ('hair_allback', 50),
  ('hair_buzz_cut', 50),
  ('hair_cathood_pink', 50),
  ('hair_cathood_white', 50),
  ('hair_curly_bob', 50),
  ('hair_dread', 50),
  ('hair_high_bun', 50),
  ('hair_hush', 50),
  ('hair_long_sleek', 50),
  ('hair_long_wavy', 50),
  ('hair_meshhat', 50),
  ('hair_mushroom', 50),
  ('hair_perm', 50),
  ('hair_pixie_cut', 50),
  ('hair_pomade', 50),
  ('hair_ponytail', 50),
  ('hair_side_pony', 50),
  ('hair_soft_mohawk', 50),
  ('hair_space_buns', 50),
  ('hair_spike', 50),
  ('hair_twin_braids', 50),
  ('hair_wet_slick', 50),
  ('hair_wolf', 50),
  ('suit_basic', 400),
  ('suit_camo', 350),
  ('suit_mh_black', 650),
  ('suit_mh_blue', 650),
  ('suit_mh_purple', 650),
  ('suit_mh_red', 650),
  ('suit_redcamo', 350),
  ('suit_ss01_bk', 250),
  ('suit_ss01_mt', 250),
  ('suit_ss01_pk', 250),
  ('suit_ss01_pu', 250),
  ('suit_ss01_wh', 250),
  ('suit_ss01_ye', 250),
  ('suit_ss02_bl', 300),
  ('suit_ss02_gd', 300),
  ('suit_ss02_pu', 300),
  ('suit_ss02_rd', 300),
  ('suit_tank', 50),
  ('suit_tux', 400)
on conflict (item) do update set price = excluded.price;

-- 사기: 서버 가격으로 기록. 이미 산 것이면 had (진주를 다시 빼지 않음)
create or replace function public.econ_buy(p_item text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); pr integer; begin
  if me is null then return '{"e":"login"}'; end if;
  select price into pr from public.econ_items where item = p_item;
  if pr is null then return '{"e":"item"}'; end if;
  if exists (select 1 from public.econ_own where user_id = me and item = p_item) then return '{"ok":true,"had":true}'; end if;
  insert into public.econ_own(user_id, item, price) values (me, p_item, pr);
  delete from public.econ_sold where user_id = me and item = p_item;
  insert into public.econ_log(user_id, kind, amount) values (me, 'buy', pr);
  return jsonb_build_object('ok', true, 'p', pr);
end $$;

-- 중고로 팔기: 가진 것(서버 기록 또는 저장된 산 물건 목록)만, 낸 값(없으면 가격표)의 70%까지, 하루 3,000까지
create or replace function public.econ_sell(p_item text, p_amt integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); pr integer; mine boolean; used bigint; n integer; own jsonb; d date := (now() at time zone 'Asia/Seoul')::date; begin
  if me is null then return '{"e":"login"}'; end if;
  if p_item ~ '^(hair_|gift_)' or p_item = 'suit_basic' then return '{"e":"own"}'; end if;
  select price into pr from public.econ_own where user_id = me and item = p_item;
  mine := pr is not null;
  if not mine then
    begin select (data->>'wr_own2')::jsonb into own from public.player_saves where user_id = me; exception when others then own := null; end;
    mine := coalesce(own ? p_item, false) and not exists (select 1 from public.econ_sold where user_id = me and item = p_item);
    select price into pr from public.econ_items where item = p_item;
  end if;
  if not mine or pr is null or pr <= 100 then return '{"e":"own"}'; end if;
  select coalesce(sum(amount), 0) into used from public.econ_log where user_id = me and kind = 'sell' and day = d;
  n := least(greatest(coalesce(p_amt, 0), 0), (pr * 7) / 10, greatest(0, 3000 - used)::integer);
  if n <= 0 then return '{"e":"many"}'; end if;
  delete from public.econ_own where user_id = me and item = p_item;
  insert into public.econ_sold(user_id, item) values (me, p_item) on conflict do nothing;
  insert into public.econ_log(user_id, kind, amount) values (me, 'sell', n);
  return jsonb_build_object('n', n);
end $$;

-- 맵에서 보낸 첫 쪽지 진주 3 (게임이 알림)
create or replace function public.econ_fee(p_kind text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); begin
  if me is null then return '{"e":"login"}'; end if;
  if p_kind <> 'dm' then return '{"e":"kind"}'; end if;
  insert into public.econ_log(user_id, kind, amount) values (me, 'fee', 3);
  return '{"ok":true}';
end $$;

-- ⑥ 외치기: 계정 첫 외침은 무료(shout1), 그다음은 진주 5를 쓴 것으로 기록
create or replace function public.econ_shout() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into public.econ_log(user_id, kind, amount) values (new.user_id, 'shout1', 0) on conflict do nothing;
  if not found then insert into public.econ_log(user_id, kind, amount) values (new.user_id, 'fee', 5); end if;
  return new;
end $$;
drop trigger if exists econ_shout on public.sh_messages;
create trigger econ_shout after insert on public.sh_messages for each row execute function public.econ_shout();

-- 서버 시각 (밀리초)
create or replace function public.econ_now() returns bigint language sql stable set search_path = '' as $$
  select (extract(epoch from now()) * 1000)::bigint $$;

-- ⑤ OX 퀴즈 정답
create table if not exists public.quiz_key (id text primary key, a boolean not null);
alter table public.quiz_key enable row level security;
revoke all on public.quiz_key from anon, authenticated;
create or replace function public.quiz_check(p_id text) returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce((select jsonb_build_object('a', a) from public.quiz_key where id = p_id), '{"e":"none"}'::jsonb) $$;

-- ② ③ 저장 검사 (player_saves에 넣기·고치기 직전)
create or replace function public.econ_check() returns trigger language plpgsql security definer set search_path = '' as $$
declare me uuid := new.user_id; d date := (now() at time zone 'Asia/Seoul')::date;
  op bigint := 0; np bigint; ox bigint := 0; nx bigint; gp integer := 0; gx integer := 0; extra bigint; spent bigint; cap bigint; axl bigint; dp bigint; dx bigint; k text; ot jsonb; nt jsonb;
  oo jsonb := '[]'; no jsonb; it text; keep jsonb := '[]'; drop_n integer := 0; begin
  if tg_op = 'UPDATE' then op := public.econ_int(old.data->>'wr_pearl'); ox := public.econ_int(old.data->>'wr_exp'); end if;
  np := public.econ_int(new.data->>'wr_pearl'); nx := public.econ_int(new.data->>'wr_exp');
  select coalesce(p, 0), coalesce(x, 0) into gp, gx from public.econ_gain where user_id = me and day = d;
  gp := coalesce(gp, 0); gx := coalesce(gx, 0);
  select coalesce(sum(amount) filter (where kind not in ('buy','fee')), 0), coalesce(sum(amount) filter (where kind in ('buy','fee')), 0)
    into extra, spent from public.econ_log where user_id = me and day = d;
  -- 진주: 그날 늘어난 만큼(쓴 것은 빼고 셈) ≤ 250 + 서버가 준 것 − 서버에 기록된 쓴 것
  dp := np - op; cap := 250 + extra - spent;
  if gp + dp > cap and (dp > 0 or spent > 0) then
    insert into public.econ_flags(user_id, what, tried, kept) values (me, 'pearl', np, greatest(0, op + cap - gp));
    np := greatest(0, op + cap - gp); dp := np - op; new.data := jsonb_set(new.data, '{wr_pearl}', to_jsonb(np::text));
  end if;
  gp := gp + dp::integer;
  -- XP (튜토리얼 동안 = 누적 2,350 이하는 검사하지 않음)
  dx := nx - greatest(ox, 2350);   -- 그날 XP에는 2,350을 넘은 몫만 셈: 졸업까지 오른 몫이 하루 600에 들어가 잘리지 않게 (2026-12-28 1차 감사)
  if dx > 0 then
    if nx > 2350 then
      axl := greatest(0, 600 - gx);
      if dx > axl then
        insert into public.econ_flags(user_id, what, tried, kept) values (me, 'xp', nx, greatest(ox, 2350) + axl);
        nx := greatest(ox, 2350) + axl; dx := axl; new.data := jsonb_set(new.data, '{wr_exp}', to_jsonb(nx::text));
      end if;
    end if;
    gx := gx + dx::integer;
  end if;
  insert into public.econ_gain(user_id, day, p, x) values (me, d, gp, gx)
    on conflict (user_id, day) do update set p = excluded.p, x = excluded.x;
  -- ④ 산 물건: 새로 생긴 것은 서버 기록이 있어야 남음
  if tg_op = 'UPDATE' then begin oo := coalesce((old.data->>'wr_own2')::jsonb, '[]'); exception when others then oo := '[]'; end; end if;
  begin no := (new.data->>'wr_own2')::jsonb; exception when others then no := null; end;
  if jsonb_typeof(no) = 'array' then
    for it in select jsonb_array_elements_text(no) loop
      if exists (select 1 from public.econ_own where user_id = me and item = it)
         or (oo ? it and not exists (select 1 from public.econ_sold where user_id = me and item = it))
         or (it like 'gift\_%' and exists (select 1 from public.gbuy_grants r join public.gbuy_gifts x on x.id = r.gift_id where r.user_id = me and r.revoked_at is null and 'gift_' || x.item_id = it))
         or (tg_op = 'INSERT' and it ~ '^g_shoe_flipflop_' and not exists (select 1 from jsonb_array_elements_text(keep) z where z ~ '^g_shoe_flipflop_'))  -- 비회원 때 튜토리얼에서 산 조리 하나 (가입 이어받기)
         or (it ~ '^g_fin_mermaid_' and oo ? 'g_fin_mermaid') or (it ~ '^suit_mh_' and oo ? 'suit_mh') then
        if not keep ? it then keep := keep || to_jsonb(it); end if;
      else drop_n := drop_n + 1; insert into public.econ_flags(user_id, what, tried, kept) values (me, 'own:' || left(it, 40), null, null); end if;
    end loop;
    if drop_n > 0 then new.data := jsonb_set(new.data, '{wr_own2}', to_jsonb(keep::text)); end if;
  end if;
  -- 한 번 받은 표시는 되돌릴 수 없음
  if tg_op = 'UPDATE' then
    foreach k in array array['wr_welcome','wr_grad','wr_sprefund','wr_cfref'] loop
      if old.data ? k and (new.data->>k) is distinct from (old.data->>k) then
        new.data := jsonb_set(new.data, array[k], old.data->k);
        insert into public.econ_flags(user_id, what, tried, kept) values (me, 'flag:' || k, null, null);
      end if;
    end loop;
    begin ot := (old.data->>'wr_tm')::jsonb; exception when others then ot := null; end;
    begin nt := (new.data->>'wr_tm')::jsonb; exception when others then nt := null; end;
    if ot is not null and coalesce(ot->>'done', '') = '1' and coalesce(nt->>'done', '') <> '1' then
      new.data := jsonb_set(new.data, '{wr_tm}', old.data->'wr_tm');
      insert into public.econ_flags(user_id, what, tried, kept) values (me, 'flag:wr_tm', null, null);
    end if;
  end if;
  return new;
end $$;
drop trigger if exists econ_check on public.player_saves;
create trigger econ_check before insert or update on public.player_saves for each row execute function public.econ_check();

-- 운영자: 저장 검사 기록 (최근 200개)
create or replace function public.econ_flag_list() returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.chat_is_admin(auth.uid()) then return '{"e":"admin"}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('n', coalesce(nullif(w.nick, ''), '다이버'), 'w', f.what, 't', f.tried, 'k', f.kept, 'at', f.at) order by f.at desc), '[]')
    from (select * from public.econ_flags order by at desc limit 200) f left join lateral public.chat_who(f.user_id) w on true));
end $$;

-- 90일 지난 하루 기록·검사 기록 지우기 (한 번 보상 기록은 남김)
create extension if not exists pg_cron;
create or replace function public.econ_clean() returns void language sql security definer set search_path = '' as $$
  delete from public.econ_gain where day < (now() at time zone 'Asia/Seoul')::date - 90;
  delete from public.econ_flags where at < now() - interval '90 days';
  delete from public.econ_log where kind not in ('welcome','tut9','grad','sprefund','cfref','mc') and at < now() - interval '90 days' $$;
select cron.unschedule('econ-clean') where exists (select 1 from cron.job where jobname = 'econ-clean');
select cron.schedule('econ-clean', '27 4 * * *', 'select public.econ_clean()');

-- 부를 수 있는 함수만 열기
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'econ\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('econ_pay','econ_flag_list','econ_buy','econ_sell','econ_fee','econ_now') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
revoke all on function public.quiz_check(text) from public;
grant execute on function public.quiz_check(text) to anon, authenticated;
