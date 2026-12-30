-- 스토어에서 사기·중고로 팔기를 서버가 한 번에 (2026-12-28 대표 '네, 진주 계산과 한 묶음으로 맡겨 주세요' · '중고 팔기도 함께 고치라고'). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 된다.
-- 먼저 supabase_chat · supabase_admin · supabase_map · supabase_econ · supabase_mcsave · supabase_one 을 실행해 둔 상태여야 한다. supabase_econ·supabase_chat을 다시 실행했으면 그 뒤에 이 파일도.
-- 게임보다 먼저 실행한다: 이 묶음을 올리기 전 게임(V209 포함)은 econ_buy·econ_sell·econ_pay를 그대로 쓴다. 가격과 하루 상한(진주 250·XP 600)은 바꾸지 않는다.
--  ① econ_buy2·econ_sell2: 저장된 기록을 잠그고 레벨·진주·가진 것을 본 뒤 진주·물건·기록을 한 번에 바꾼다(하나만 바뀌는 일이 없음). 답을 잃고 다시 물으면 또 빼거나 주지 않고 같은 답을 준다
--  ② econ_buy(옛 게임): 저장된 레벨·진주를 확인하고, 값은 물건이 저장에 들어온 때에 센다
--  ③ econ_pay2: 요청마다 붙인 임의 글자(p_req)로, 답을 잃고 다시 물으면 같은 답을 준다
--  ④ 저장 검사 econ_check: 외치기·쪽지·마린커넥트 상점에 쓴 것은 게임이 뺀 뒤(늦어도 2분 뒤)에 세고, 받은 날 저장하지 못한 한 번 보상(졸업 등)은 7일까지 인정한다
--  ⑤ chat_who: 채팅·쪽지·방명록·외치기 얼굴도 안 산 머리를 쓰지 못하게 맵과 같은 검사를 한다
begin;
set local lock_timeout = '5s';   -- 5초 안에 못 잠그면 아무것도 바꾸지 않고 멈춤: 다시 실행하면 됨
lock table public.player_saves in share row exclusive mode;   -- 저장과 같은 순서로 잠가 서로 기다리다 취소되지 않게 (끝날 때까지 저장만 잠깐 기다림)
alter table public.econ_items add column if not exists lv   integer not null default 1;   -- 살 수 있는 레벨. 새 상품을 넣고 안 적으면 막지 않음
alter table public.econ_own   add column if not exists done boolean not null default true; -- 값을 셌는지 (옛 게임으로 사고 아직 저장에 안 들어온 것만 false)
alter table public.econ_own   add column if not exists pay  integer;                       -- econ_buy2가 뺀 진주
alter table public.econ_own   add column if not exists rev  integer;                       -- econ_buy2가 저장한 번호
alter table public.econ_sold  add column if not exists amt  integer;                       -- econ_sell2가 준 진주
alter table public.econ_sold  add column if not exists rev  integer;
alter table public.econ_log   add column if not exists req  text;                          -- 보상 요청에 붙은 임의 글자
do $$ begin   -- done = 쓴 것(fee)을 센 때 / 한 번 보상이 저장에 들어온 때. 비어 있으면 아직. 처음 실행할 때만 지금까지 적힌 것을 이미 센 것으로 함(다시 실행해도 기다리는 것은 그대로)
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'econ_log' and column_name = 'done') then
    execute 'alter table public.econ_log add column done timestamptz';
    execute 'update public.econ_log set done = at';
  end if;
end $$;
alter table public.econ_log alter column done drop default;
create unique index if not exists econ_log_req  on public.econ_log(user_id, req) where req is not null;
create index        if not exists econ_log_wait on public.econ_log(user_id) where kind = 'fee' and done is null;
-- 살 수 있는 레벨: 게임 BUYLV()와 같게
update public.econ_items i set lv = v.lv from (values
  (3, 'hair_allback hair_buzz_cut hair_curly_bob hair_dread hair_high_bun hair_hush hair_long_sleek hair_long_wavy hair_mushroom hair_perm hair_pixie_cut hair_pomade hair_ponytail hair_side_pony hair_soft_mohawk hair_space_buns hair_spike hair_twin_braids hair_wet_slick hair_wolf'),
  (4, 'g_belt g_w1 g_w2 g_w3 g_w4 g_w5'),
  (5, 'g_fin_aurora_cool g_fin_aurora_warm suit_tank'),
  (6, 'hair_cathood_pink hair_cathood_white hair_meshhat'),
  (7, 'g_shoe_clog_black g_shoe_clog_lavender g_shoe_clog_lemon g_shoe_clog_mint g_shoe_clog_pink g_shoe_clog_sky'),
  (8, 'g_hcase_black g_hcase_blue g_hcase_desert_tan g_hcase_orange g_hcase_silver g_hcase_yellow g_mask_jjapollo_black g_mask_jjapollo_black_blue g_mask_jjapollo_black_pink g_mask_jjapollo_black_purple g_mask_jjapollo_white g_mask_jjapollo_white_gold g_mask_jjapollo_white_pink g_mask_jjapollo_white_purple'),
  (10, 'g_fin_basic g_fin_mermaid_blue g_fin_mermaid_mint g_fin_mermaid_orange g_fin_mermaid_pink g_fin_mermaid_purple g_mask_haenyeo_black g_mask_haenyeo_white g_nclip_aqua g_nclip_azure g_nclip_black g_nclip_clear g_nclip_lime g_nclip_navy g_nclip_orange g_nclip_ruby suit_basic'),
  (11, 'g_robe_a g_robe_bb g_robe_nv g_robe_ol g_robe_or g_robe_pl g_robe_rd g_robe_sk g_robe_tl'),
  (12, 'g_bag_s_lm g_bag_s_lv g_bag_s_mt g_bag_s_pk g_bag_s_sk'),
  (13, 'suit_camo suit_ss01_bk suit_ss01_mt suit_ss01_pk suit_ss01_pu suit_ss01_wh suit_ss01_ye'),
  (15, 'g_dc_black g_dc_white g_fin_bi2 g_mask_mirror_black g_mask_mirror_white'),
  (17, 'suit_redcamo suit_ss02_bl suit_ss02_gd suit_ss02_pu suit_ss02_rd'),
  (20, 'g_bag_bk g_bag_lm g_bag_lv g_bag_mt g_bag_pk g_bag_sk g_fin_mono1'),
  (22, 'suit_mh_black suit_mh_blue suit_mh_purple suit_mh_red'),
  (25, 'g_fin_night_carbon suit_tux')
) v(lv, l) where i.item = any(string_to_array(v.l, ' '));

-- 글자로 저장된 목록·표 읽기 (깨졌으면 빈 것)
create or replace function public.econ_arr(t text) returns jsonb language plpgsql immutable set search_path = '' as $$
declare j jsonb; begin j := t::jsonb; return case when jsonb_typeof(j) = 'array' then j else '[]' end; exception when others then return '[]'; end $$;
create or replace function public.econ_obj(t text) returns jsonb language plpgsql immutable set search_path = '' as $$
declare j jsonb; begin j := t::jsonb; return case when jsonb_typeof(j) = 'object' then j else '{}' end; exception when others then return '{}'; end $$;
-- 사고판 뒤 게임에 돌려주는 답. d = 서버가 바꾼 칸의 지금 값, mine = 마지막 저장이 이 거래인가(그 뒤 다른 곳이 저장했으면 게임이 기록을 다시 받아 합침)
create or replace function public.econ_ans(d jsonb, p_rev integer, p_mine boolean, p_n integer, p_paid integer) returns jsonb language sql immutable set search_path = '' as $$
  select jsonb_build_object('ok', true, 'n', p_n, 'paid', p_paid, 'rev', p_rev, 'mine', coalesce(p_mine, false),
    'd', (select coalesce(jsonb_object_agg(k, d->k), '{}') from unnest(array['wr_pearl','wr_own2','wr_paid','wr_sprefund']) k where d ? k)) $$;

-- ① 사기: n = 뺀 진주
create or replace function public.econ_buy2(p_item text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); pr integer; need integer; d jsonb; rv integer; own jsonb; paid jsonb; w public.econ_own%rowtype; n integer; val integer; ch jsonb; begin
  if me is null then return '{"e":"login"}'; end if;
  if not public.account_ok() then return '{"e":"ban"}'; end if;
  if public.login_old() then return '{"e":"out"}'; end if;
  select data, rev into d, rv from public.player_saves where user_id = me for update;   -- 끝날 때까지 이 회원의 저장·거래는 기다림
  if d is null then return '{"e":"save"}'; end if;
  own := public.econ_arr(d->>'wr_own2'); paid := public.econ_obj(d->>'wr_paid');
  select * into w from public.econ_own where user_id = me and item = p_item;
  if own ? p_item then return public.econ_ans(d, rv, w.rev = rv, coalesce(w.pay, 0), public.econ_int(paid->>p_item)::integer); end if;   -- 이미 가짐: 답을 잃고 다시 물은 것이면 같은 답
  select price, lv into pr, need from public.econ_items where item = p_item;
  if pr is null then return '{"e":"item"}'; end if;
  n := case when coalesce(w.done, false) then 0 else pr end;   -- 전에 값을 냈는데 저장에 없는 것은 값 없이 돌려줌
  if n > 0 and p_item in ('g_fin_ice_white', 'g_fin_ice_black') and own ?| array['g_fin_ice_white', 'g_fin_ice_black'] then return '{"e":"item"}'; end if;   -- 2026-12-29 아이스핀은 상품 하나: 옛 화면에서 남은 한 가지를 또 사지 않게
  if n > 0 and need > (select x.lv from public.chat_who(me) x) then return '{"e":"lv"}'; end if;
  if public.econ_int(d->>'wr_pearl') < n then return '{"e":"gem"}'; end if;
  val := case when n > 0 then n else w.price end;
  insert into public.econ_own(user_id, item, price, done, pay, rev) values (me, p_item, val, true, n, rv + 1)
    on conflict (user_id, item) do update set price = excluded.price, done = true, pay = excluded.pay, rev = excluded.rev, at = now();
  delete from public.econ_sold where user_id = me and item = p_item;
  if n > 0 then insert into public.econ_log(user_id, kind, amount) values (me, 'buy', n); end if;
  ch := jsonb_build_object('wr_pearl', (public.econ_int(d->>'wr_pearl') - n)::text, 'wr_own2', (own || to_jsonb(p_item))::text, 'wr_paid', (paid || jsonb_build_object(p_item, val))::text);
  if p_item = 'suit_basic' then ch := ch || '{"wr_sprefund":"1"}'; end if;   -- 지금 값(400)으로 산 사람에게 옛 80 환급이 가지 않게
  update public.player_saves set data = d || ch, rev = rv + 1 where user_id = me returning data into d;
  return public.econ_ans(d, rv + 1, true, n, val);
end $$;

-- ① 중고로 팔기: n = 준 진주. 값은 전과 같음(낸 값의 70%까지, 100 넘는 것만, 하루 3,000까지)
create or replace function public.econ_sell2(p_item text, p_amt integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); pr integer; d jsonb; rv integer; own jsonb; z public.econ_sold%rowtype; used bigint; n integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if not public.account_ok() then return '{"e":"ban"}'; end if;
  if public.login_old() then return '{"e":"out"}'; end if;
  if p_item ~ '^(hair_|gift_)' or p_item = 'suit_basic' then return '{"e":"own"}'; end if;
  select data, rev into d, rv from public.player_saves where user_id = me for update;
  if d is null then return '{"e":"save"}'; end if;
  own := public.econ_arr(d->>'wr_own2');
  select * into z from public.econ_sold where user_id = me and item = p_item;
  if z.item is not null then   -- 이미 팔았음: 답을 잃고 다시 물은 것이면 같은 답, 옛 게임으로 판 것이면 거절
    if z.amt is not null and not own ? p_item then return public.econ_ans(d, rv, z.rev = rv, z.amt, 0); end if;
    return '{"e":"own"}';
  end if;
  if not own ? p_item then return '{"e":"own"}'; end if;
  select price into pr from public.econ_own where user_id = me and item = p_item;
  if pr is null then select price into pr from public.econ_items where item = p_item; end if;
  if pr is null or pr <= 100 then return '{"e":"own"}'; end if;
  select coalesce(sum(amount), 0) into used from public.econ_log where user_id = me and kind = 'sell' and day = (now() at time zone 'Asia/Seoul')::date;
  n := least(greatest(coalesce(p_amt, 0), 0), (pr * 7) / 10, greatest(0, 3000 - used)::integer);
  if n <= 0 then return '{"e":"many"}'; end if;
  insert into public.econ_log(user_id, kind, amount) select me, 'buy', price from public.econ_own where user_id = me and item = p_item and not done;  -- 저장에 들어오기 전에 판 것도 산 값을 셈
  delete from public.econ_own where user_id = me and item = p_item;
  insert into public.econ_sold(user_id, item, amt, rev) values (me, p_item, n, rv + 1);
  insert into public.econ_log(user_id, kind, amount) values (me, 'sell', n);
  update public.player_saves set data = d || jsonb_build_object('wr_pearl', (public.econ_int(d->>'wr_pearl') + n)::text, 'wr_own2', (own - p_item)::text,
      'wr_paid', (public.econ_obj(d->>'wr_paid') - p_item)::text), rev = rv + 1 where user_id = me returning data into d;
  return public.econ_ans(d, rv + 1, true, n, 0);
end $$;

-- ③ 보상 받기: 규칙과 상한은 econ_pay 그대로
create or replace function public.econ_pay2(p_kind text, p_amt integer, p_req text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); r jsonb; n integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if coalesce(p_req, '') !~ '^[0-9a-z]{8,40}$' then return '{"e":"kind"}'; end if;
  perform pg_advisory_xact_lock(hashtextextended('econ_pay2' || me::text, 0));
  select amount into n from public.econ_log where user_id = me and req = p_req;
  if found then return jsonb_build_object('n', n, 'again', true); end if;
  r := public.econ_pay(p_kind, p_amt);
  if coalesce((r->>'n')::integer, 0) > 0 then
    update public.econ_log set req = p_req where id = (select max(id) from public.econ_log where user_id = me and kind = p_kind and req is null);
  end if;
  return r;
end $$;

-- ② 옛 게임의 사기·팔기
create or replace function public.econ_buy(p_item text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); pr integer; need integer; wait bigint; d jsonb; begin
  if me is null then return '{"e":"login"}'; end if;
  if not public.account_ok() then return '{"e":"ban"}'; end if;
  select price, lv into pr, need from public.econ_items where item = p_item;
  if pr is null then return '{"e":"item"}'; end if;
  if exists (select 1 from public.econ_own where user_id = me and item = p_item) then return '{"ok":true,"had":true}'; end if;
  select data into d from public.player_saves where user_id = me for update;
  if d is null then return '{"e":"save"}'; end if;
  if exists (select 1 from public.econ_own where user_id = me and item = p_item) then return '{"ok":true,"had":true}'; end if;
  if p_item in ('g_fin_ice_white', 'g_fin_ice_black') and (public.econ_arr(d->>'wr_own2') ?| array['g_fin_ice_white', 'g_fin_ice_black'] or exists (select 1 from public.econ_own where user_id = me and item in ('g_fin_ice_white', 'g_fin_ice_black'))) then return '{"e":"item"}'; end if;
  if need > (select w.lv from public.chat_who(me) w) then return '{"e":"lv"}'; end if;
  select coalesce(sum(price), 0) into wait from public.econ_own where user_id = me and not done and at > now() - interval '10 minutes';  -- 샀지만 아직 저장에 안 들어온 것
  if public.econ_int(d->>'wr_pearl') - wait < pr then return '{"e":"gem"}'; end if;
  insert into public.econ_own(user_id, item, price, done) values (me, p_item, pr, false);
  delete from public.econ_sold where user_id = me and item = p_item;
  return jsonb_build_object('ok', true, 'p', pr);
end $$;
create or replace function public.econ_sell(p_item text, p_amt integer) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); pr integer; mine boolean; used bigint; n integer; own jsonb; d date := (now() at time zone 'Asia/Seoul')::date; begin
  if me is null then return '{"e":"login"}'; end if;
  if p_item ~ '^(hair_|gift_)' or p_item = 'suit_basic' then return '{"e":"own"}'; end if;
  perform 1 from public.player_saves where user_id = me for update;   -- 새 게임의 거래와 겹치지 않게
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
  insert into public.econ_log(user_id, kind, amount) select me, 'buy', price from public.econ_own where user_id = me and item = p_item and not done;  -- 저장에 들어오기 전에 판 것도 산 값을 셈
  delete from public.econ_own where user_id = me and item = p_item;
  insert into public.econ_sold(user_id, item) values (me, p_item) on conflict do nothing;
  insert into public.econ_log(user_id, kind, amount) values (me, 'sell', n);
  return jsonb_build_object('n', n);
end $$;

-- ④ 저장 검사 (docs/supabase_econ.sql 것에서 진주를 세는 때만 바꿈)
create or replace function public.econ_check() returns trigger language plpgsql security definer set search_path = '' as $$
declare me uuid := new.user_id; d date := (now() at time zone 'Asia/Seoul')::date;
  op bigint := 0; np bigint; ox bigint := 0; nx bigint; gp integer := 0; gx integer := 0; extra bigint; spent bigint; cap bigint; axl bigint; dp bigint; dx bigint; k text; ot jsonb; nt jsonb;
  oo jsonb := '[]'; no jsonb; it text; keep jsonb := '[]'; drop_n integer := 0; car bigint := 0; ra bigint; rb bigint; begin
  if tg_op = 'UPDATE' then op := public.econ_int(old.data->>'wr_pearl'); ox := public.econ_int(old.data->>'wr_exp'); end if;
  np := public.econ_int(new.data->>'wr_pearl'); nx := public.econ_int(new.data->>'wr_exp');
  select coalesce(p, 0), coalesce(x, 0) into gp, gx from public.econ_gain where user_id = me and day = d;
  gp := coalesce(gp, 0); gx := coalesce(gx, 0);
  dp := np - op;
  -- 쓴 것(외치기·첫 쪽지·마린커넥트 상점): 게임이 진주를 뺀 저장이 오거나 적힌 지 2분이 지나면 그날 쓴 것으로 셈. 셀 때까지 남아 있으므로 저장을 미루거나 자정을 넘겨도 빠지지 않음
  update public.econ_log set done = now(), day = d where user_id = me and kind = 'fee' and done is null and (dp < 0 or at < now() - interval '2 minutes');
  -- 옛 게임(econ_buy)으로 산 값: 물건이 저장에 들어온 지금 셈
  begin no := (new.data->>'wr_own2')::jsonb; exception when others then no := null; end;
  if jsonb_typeof(no) = 'array' then
    with z as (update public.econ_own w set done = true where w.user_id = me and not w.done and no ? w.item returning w.price)
      insert into public.econ_log(user_id, kind, amount) select me, 'buy', z.price from z;
  end if;
  select coalesce(sum(amount) filter (where kind not in ('buy','fee')), 0), coalesce(sum(amount) filter (where kind = 'buy' or kind = 'fee' and done is not null), 0)
    into extra, spent from public.econ_log where user_id = me and day = d;
  -- 진주: 그날 늘어난 만큼(쓴 것은 빼고 셈) ≤ 250 + 서버가 준 것 − 서버에 기록된 쓴 것
  cap := 250 + extra - spent;
  -- 한 번 보상(졸업 등)을 받은 날 저장하지 못했으면 7일까지 이어 줌: 아직 저장에 안 들어온 보상(done 없음, 또는 오늘 들어옴) 가운데 그날 상한에서 실제로 남은 만큼만.
  -- 지난 날의 기록은 바뀌지 않고 남은 것만 넘기므로, 며칠을 합쳐도 날마다의 상한을 더한 것을 넘지 못함
  if gp + dp > cap then
    for i in reverse 7..1 loop
      select coalesce(sum(amount) filter (where kind in ('welcome','tut9','grad','sprefund','cfref') and (done is null or (done at time zone 'Asia/Seoul')::date = d)), 0),
             coalesce(sum(case when kind not in ('buy','fee') then amount when kind = 'buy' or done is not null then -amount end), 0)
        into ra, rb from public.econ_log where user_id = me and day = d - i;
      car := least(car + ra, greatest(0, 250 + rb + car - coalesce((select g.p from public.econ_gain g where g.user_id = me and g.day = d - i), 0)));
    end loop;
    cap := cap + car;
  end if;
  if gp + dp > cap and (dp > 0 or spent > 0) then
    insert into public.econ_flags(user_id, what, tried, kept) values (me, 'pearl', np, greatest(0, op + cap - gp));
    np := greatest(0, op + cap - gp); dp := np - op; new.data := jsonb_set(new.data, '{wr_pearl}', to_jsonb(np::text));
  end if;
  update public.econ_log set done = now() where user_id = me and kind in ('welcome','tut9','grad','sprefund','cfref') and done is null and amount <= dp;   -- 보상이 저장에 들어옴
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

-- ⑤ 채팅·쪽지·방명록·외치기에 보이는 닉네임·레벨·얼굴 (docs/supabase_chat.sql 것에 가진 물건 검사를 더함)
create or replace function public.chat_who(p uuid, out nick text, out lv integer, out look jsonb) language plpgsql stable security definer set search_path = '' as $$
declare d jsonb; w jsonb; x numeric; need numeric; begin
  lv := 1; look := '{}';
  select data into d from public.player_saves where user_id = p;
  if d is null then return; end if;
  begin nick := left((d->>'wr_prof')::jsonb->>'nick', 12); exception when others then nick := null; end;
  begin
    x := coalesce((d->>'wr_exp')::numeric, 0);
    while lv < 99 loop
      need := case when lv < 10 then 100 + 30 * (lv - 1) else round(370 + 0.5 * (lv - 10) * (lv - 10)) end;
      exit when x < need; x := x - need; lv := lv + 1;
    end loop;
  exception when others then lv := 1; end;
  begin
    w := public.map_own_fix((d->>'wr_wear')::jsonb, public.econ_arr(d->>'wr_own2'));  -- 안 산 옷·머리는 기본으로 (맵과 같게)
    select coalesce(jsonb_object_agg(k, w->>k), '{}') into look from unnest(array['g','nh','nhc','sk']) k where (w->>k) ~ '^[a-z0-9_]{1,20}$';
  exception when others then look := '{}'; end;
end $$;

revoke all on function public.econ_arr(text), public.econ_obj(text), public.econ_ans(jsonb, integer, boolean, integer, integer) from public, anon, authenticated;
revoke all on function public.econ_buy2(text), public.econ_sell2(text, integer), public.econ_pay2(text, integer, text), public.econ_buy(text), public.econ_sell(text, integer) from public, anon, authenticated;
revoke all on function public.econ_check() from public, anon, authenticated;
grant execute on function public.econ_buy2(text), public.econ_sell2(text, integer), public.econ_pay2(text, integer, text), public.econ_buy(text), public.econ_sell(text, integer) to authenticated;
notify pgrst, 'reload schema';
commit;
