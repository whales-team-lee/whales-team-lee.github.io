-- 핀 색 고르기 (2026-12-29 대표). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 된다. **게임보다 먼저 실행한다**(지금 게임은 그대로 움직인다).
-- 먼저 supabase_chat · supabase_map · supabase_econ · supabase_buy · supabase_js · supabase_m31 · supabase_tux 를 실행해 둔 상태여야 한다. 그 가운데 하나를 다시 실행했으면 그 뒤에 이 파일도.
--  ① 새 상품 기본핀(g_fin_basic): 진주 350, Lv10
--  ② 남에게 보이는 차림에 풋포켓(pk)·블레이드(bl) 색을 더함. 아이스핀 화이트·블랙은 둘 중 하나만 가져도 두 모습 다 됨. 나이트 카본핀 레일은 블랙·화이트만
--  ③ 아이스핀을 이미 가진 회원이 옛 화면에서 남은 한 가지를 또 사지 않게 막음. 가격(200)과 되팔기는 그대로이고, 이미 가진 것은 지우거나 바꾸지 않음
begin;
set local lock_timeout = '5s';
insert into public.econ_items(item, price, lv) values ('g_fin_basic', 350, 10) on conflict (item) do update set price = excluded.price, lv = excluded.lv;

create or replace function public.map_own_fix(w jsonb, o jsonb) returns jsonb language plpgsql immutable set search_path = '' as $$
declare g jsonb; ot text := w->>'ot'; sc text := w->>'sc'; need text; k text; v text; nw integer; begin
  if w is null or jsonb_typeof(w) <> 'object' then return w; end if;
  if o is null or jsonb_typeof(o) <> 'array' then o := '[]'; end if;
  need := case ot when 'basic' then 'suit_basic' when 'wcamo' then 'suit_camo' when 'wredcamo' then 'suit_redcamo' when 'tank' then 'suit_tank' when 'tux' then 'suit_tux'
    when 'mh' then 'suit_mh_' || coalesce(sc, '') when 'ss01' then 'suit_ss01_' || coalesce(sc, '') when 'ss02' then 'suit_ss02_' || coalesce(sc, '')
    when 'js' then 'suit_js'   -- 2026-12-29 저승사자 한복 (sc: m 바지형·갓, f 치마형·족두리)
    when 'm31' then 'suit_m31'   -- 2026-12-29 3·1절 세트 (sc: m 두루마기, f 저고리·치마)
    when 'glide' then null else '-' end;
  if need is not null and not (o ? need) then w := (w - 'pc') || '{"ot":"glide","sc":"purple"}'; end if;
  if (w->>'nh') in ('space_buns','high_bun','hush','long_wavy','ponytail','meshhat','cathood_white','cathood_pink','perm','allback','pomade','wolf','dread','mushroom',
      'pixie_cut','curly_bob','wet_slick','side_pony','twin_braids','soft_mohawk','spike','buzz_cut','long_sleek')
     and not (o ? ('hair_' || (w->>'nh'))) then
    w := w || jsonb_build_object('nh', case when w->>'g' = 'm' then 'side_part' else 'bob' end);
  end if;
  g := w->'gear';
  if jsonb_typeof(g) = 'object' then
    foreach k in array array['mask','dc','robe','bag','hcase','nclip'] loop
      v := g->>k;
      if v is not null and not (o ? ('g_' || k || '_' || v)) then g := g - k; end if;
    end loop;
    if g->>'nclip' is null then g := g - 'nmode'; end if;
    v := g->>'fin';
    -- 2026-12-29: 아이스핀 화이트·블랙은 상품 하나라 둘 중 하나만 가져도 됨. pk 풋포켓 색, bl 블레이드 색
    if v is null or not (case when v = 'mermaid' then o ? ('g_fin_mermaid_' || coalesce(g->>'rail', '')) when v in ('ice_white', 'ice_black') then o ? 'g_fin_ice_white' or o ? 'g_fin_ice_black' else o ? ('g_fin_' || v) end) then g := g - 'fin' - 'rail' - 'fdir' - 'pk' - 'bl';
    elsif v = 'night_carbon' and coalesce(g->>'rail', '') not in ('black', 'white') then g := g || '{"rail":"black"}'; end if;   -- 나이트 카본핀 레일은 블랙·화이트만
    if g->>'shoe' is not null and not (o ? ('g_shoe_' || (g->>'shoe'))) then g := g - 'shoe'; end if;
    if jsonb_typeof(g->'belt') = 'object' then
      if not (o ? 'g_belt') then g := g - 'belt';
      else
        select count(*) into nw from unnest(array['g_w1','g_w2','g_w3','g_w4','g_w5']) x where o ? x;
        g := jsonb_set(g, '{belt,ws}', coalesce((select jsonb_agg(e) from (select e from jsonb_array_elements(case when jsonb_typeof(g->'belt'->'ws') = 'array' then g->'belt'->'ws' else '[]' end) with ordinality q(e, i) where i <= nw order by i) z), '[]'));
      end if;
    end if;
    w := jsonb_set(w, '{gear}', g);
  end if;
  return w;
end $$;

create or replace function public.map_look(p uuid) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare w jsonb; r jsonb; g jsonb; gg jsonb; o jsonb; begin
  select (data->>'wr_wear')::jsonb into w from public.player_saves where user_id = p;
  select (data->>'wr_own2')::jsonb into o from public.player_saves where user_id = p;
  w := public.map_own_fix(w, o);
  select coalesce(jsonb_object_agg(k, w->>k), '{}') into r from unnest(array['g','nh','nhc','sk','ot','sc','pc']) k where (w->>k) ~ '^[a-z0-9_]{1,20}$';
  -- 2026-12-21: 장비(마스크·시계·핀·레일·핀 방향·신발·웨이트벨트)도 남에게 보임. 이름은 영문·숫자만, 색은 #rrggbb만, 웨이트 5개까지
  -- 2026-12-22: 체인지로브(robe)·하드케이스(hcase)도
  -- 2026-12-22: 노즈클립(nclip)·노즈클립 차림(nmode)도
  -- 2026-12-23: 메쉬백팩(bag)도
  -- 2026-12-29: 핀 풋포켓(pk)·블레이드(bl) 색도
  -- 2026-12-25: 마스크를 머리에 올린 것(mup)도. 게임에 새 차림 값을 더하면 아래 목록에도 더할 것
  g := w->'gear';
  if jsonb_typeof(g) = 'object' then
    gg := (select coalesce(jsonb_object_agg(k, g->>k), '{}') from unnest(array['mask','mup','dc','fin','rail','pk','bl','fdir','shoe','robe','bag','hcase','nclip','nmode']) k where (g->>k) ~ '^[a-z0-9_]{1,24}$');
    if jsonb_typeof(g->'belt') = 'object' and (g->'belt'->>'band') ~ '^#[0-9a-fA-F]{6}$' and (g->'belt'->>'buckle') ~ '^#[0-9a-fA-F]{6}$' then
      gg := gg || jsonb_build_object('belt', jsonb_build_object('band', g->'belt'->>'band', 'buckle', g->'belt'->>'buckle',
        'ws', coalesce((select jsonb_agg(e) from (select e from jsonb_array_elements_text(case when jsonb_typeof(g->'belt'->'ws') = 'array' then g->'belt'->'ws' else '[]' end) with ordinality q(e, i) where e ~ '^#[0-9a-fA-F]{6}$' and i <= 5) z), '[]')));
    end if;
    if gg <> '{}' then r := r || jsonb_build_object('gear', gg); end if;
  end if;
  return r;
exception when others then return '{}'; end $$;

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

revoke all on function public.map_own_fix(jsonb, jsonb), public.map_look(uuid), public.econ_buy2(text), public.econ_buy(text) from public, anon, authenticated;
grant execute on function public.econ_buy2(text), public.econ_buy(text) to authenticated;
notify pgrst, 'reload schema';
commit;

-- 확인: 모두 true
select (select price = 350 and lv = 10 from public.econ_items where item = 'g_fin_basic') as "기본핀",
  public.map_own_fix('{"ot":"glide","sc":"purple","gear":{"fin":"ice_black","rail":"red"}}', '["g_fin_ice_white"]')->'gear'->>'fin' = 'ice_black' as "아이스핀",
  public.map_own_fix('{"ot":"glide","sc":"purple","gear":{"fin":"night_carbon","rail":"pink"}}', '["g_fin_night_carbon"]')->'gear'->>'rail' = 'black' as "나이트 카본핀";
