-- 저승사자 한복 (2026-12-29): Lv30이 된 회원에게 한 번만 공짜로 준다. 먼저 supabase_map.sql, supabase_econ.sql, supabase_buy.sql을 실행해 둔 상태여야 한다.
-- 게임을 올리기 전에 실행한다. 여러 번 실행해도 된다. 표와 회원 기록은 바꾸지 않는다.
--  ① econ_gift : 저장된 XP로 서버가 레벨을 계산해 30 이상일 때만 'suit_js'를 넣는다. 값 0으로 적으므로 되팔기(econ_sell·econ_sell2)는 지금 규칙(100 이하는 거절)에 그대로 막힌다.
--  ② map_own_fix : 가진 회원만 남의 화면에 한복으로 보인다. 안 가졌으면 전처럼 글라이드 슈트로 보인다. (한 줄만 더함)
-- supabase_m31.sql이 econ_gift를 바꿔 쓰므로, 이 문장을 다시 실행하면 supabase_m31.sql도 다시 실행한다 (2026-12-29)
begin;

create or replace function public.econ_gift(p_item text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); need integer; d jsonb; rv integer; own jsonb; w public.econ_own%rowtype; begin
  if me is null then return '{"e":"login"}'; end if;
  if not public.account_ok() then return '{"e":"ban"}'; end if;
  if public.login_old() then return '{"e":"out"}'; end if;
  need := case p_item when 'suit_js' then 30 end;
  if need is null then return '{"e":"item"}'; end if;
  select data, rev into d, rv from public.player_saves where user_id = me for update;   -- 창·기기 두 개가 함께 불러도 한 번씩 차례로
  if d is null then return '{"e":"save"}'; end if;
  own := public.econ_arr(d->>'wr_own2');
  select * into w from public.econ_own where user_id = me and item = p_item;
  if own ? p_item and w.item is not null then return public.econ_ans(d, rv, w.rev = rv, 0, 0); end if;   -- 이미 받음: 답을 잃고 다시 물은 것이면 같은 답
  if w.item is null and need > (select x.lv from public.chat_who(me) x) then return '{"e":"lv"}'; end if;
  insert into public.econ_own(user_id, item, price, done, pay, rev) values (me, p_item, 0, true, 0, rv + 1)
    on conflict (user_id, item) do update set rev = excluded.rev;   -- 받은 기록은 있는데 저장에 없으면 다시 넣어 줌
  update public.player_saves set data = d || jsonb_build_object('wr_own2', ((own - p_item) || to_jsonb(p_item))::text), rev = rv + 1 where user_id = me returning data into d;
  return public.econ_ans(d, rv + 1, true, 0, 0);
end $$;
revoke all on function public.econ_gift(text) from public, anon, authenticated;
grant execute on function public.econ_gift(text) to authenticated;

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
notify pgrst, 'reload schema';
commit;

-- 확인: 둘 다 true
select exists (select 1 from pg_proc where proname = 'econ_gift') as gift, public.map_own_fix('{"ot":"js","sc":"m"}', '["suit_js"]')->>'ot' = 'js' and public.map_own_fix('{"ot":"js","sc":"m"}', '[]')->>'ot' = 'glide' as look;
