-- 정장 슈트 (2026-12-29 대표): 스토어에서 Lv25부터 진주 400. 남녀 모두 입고 되팔 수 있다. 색 바꾸기 요금(저장할 때마다 진주 10)은 지금 쓰는 저장 요금 길 그대로라 서버에서 바꿀 것이 없다.
-- 먼저 supabase_buy.sql과 supabase_m31.sql(3·1절 세트)을 실행해 둔 상태여야 한다. 게임보다 먼저 실행한다(안 하면 회원이 사려고 할 때 거절됨). 여러 번 실행해도 된다.
--  ① econ_items : 상품 한 줄(suit_tux, 400, Lv25).   ② map_own_fix : 가진 회원만 남의 화면에 정장으로 보임(한 가지 더함, 한복과 3·1절 세트는 그대로).
begin;
insert into public.econ_items(item, price, lv) values ('suit_tux', 400, 25) on conflict (item) do update set price = excluded.price, lv = excluded.lv;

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

-- 확인: 넷 다 true
select (select price = 400 and lv = 25 from public.econ_items where item = 'suit_tux') as item,
  public.map_own_fix('{"ot":"tux","sc":"navy","pc":"red"}', '["suit_tux"]')->>'pc' = 'red' and public.map_own_fix('{"ot":"tux","sc":"navy","pc":"red"}', '[]')->>'ot' = 'glide' as look,
  public.map_own_fix('{"ot":"js","sc":"m"}', '["suit_js"]')->>'ot' = 'js' as hanbok,
  public.map_own_fix('{"ot":"m31","sc":"m"}', '["suit_m31"]')->>'ot' = 'm31' as m31;
