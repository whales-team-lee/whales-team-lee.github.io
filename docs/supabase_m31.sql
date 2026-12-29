-- 3·1절 세트 (2026-12-29 대표): 한국 시각 2027-03-01 0~24시에 접속한 회원 모두에게 한 번 준다. 스토어에 없고 되팔 수 없다. 운영자는 실행한 때부터 받는다.
-- 먼저 supabase_map.sql, supabase_buy.sql, supabase_js.sql을 실행해 둔 상태여야 한다(econ_gift와 map_own_fix를 여기서 바꿔 쓰므로 반드시 supabase_js.sql 다음). 게임보다 먼저, 늦어도 2027-02-22까지 실행한다. 여러 번 실행해도 된다.
--  ① m31_day : 그날 접속한 회원 번호만. 매분 맵 접속 목록(map_here)에서 옮겨 적고, 세트를 받으면 바로 지운다. 그날 지급 부르기가 실패한 회원도 3월 31일까지 받게 하는 줄이고, 4월 1일 0시 5분에 남은 줄과 예약을 모두 지운다.
--  ② econ_gift : 'suit_m31'을 더함. 한복(suit_js)은 그대로.   ③ map_own_fix : 가진 회원만 남의 화면에 이 옷으로 보임(한 줄 더함).
begin;
create extension if not exists pg_cron;
create table if not exists public.m31_day (user_id uuid primary key references auth.users(id) on delete cascade);
alter table public.m31_day enable row level security;
revoke all on public.m31_day from public, anon, authenticated;

create or replace function public.m31_is(t timestamptz) returns boolean language sql immutable set search_path = '' as $$
  select t >= timestamptz '2027-03-01 00:00+09' and t < timestamptz '2027-03-02 00:00+09' $$;
create or replace function public.m31_mark() returns void language plpgsql security definer set search_path = '' as $$
begin
  if not public.m31_is(now()) then return; end if;
  insert into public.m31_day(user_id) select m.user_id from public.map_here m where m.at > now() - interval '3 minutes' and public.m31_is(m.at)
    and not exists(select 1 from public.econ_own o where o.user_id = m.user_id and o.item = 'suit_m31') on conflict do nothing;
end $$;
create or replace function public.m31_end() returns void language plpgsql security definer set search_path = '' as $$
begin
  if now() < timestamptz '2027-04-01 00:00+09' then return; end if;
  delete from public.m31_day;
  perform cron.unschedule(jobid) from cron.job where jobname in ('m31-mark', 'm31-end');
end $$;
revoke all on function public.m31_is(timestamptz), public.m31_mark(), public.m31_end() from public, anon, authenticated;
-- 예약은 세계 표준시: 한국 3월 1일 = 2월 28일 15시 ~ 3월 1일 15시, 한국 4월 1일 0시 5분 = 3월 31일 15시 5분
select cron.unschedule(jobid) from cron.job where jobname in ('m31-mark', 'm31-end');
select cron.schedule('m31-mark', '* * 1,28 2,3 *', 'select public.m31_mark()');
select cron.schedule('m31-end', '5 15 31 3 *', 'select public.m31_end()');

create or replace function public.econ_gift(p_item text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); need integer; d jsonb; rv integer; own jsonb; w public.econ_own%rowtype; begin
  if me is null then return '{"e":"login"}'; end if;
  if not public.account_ok() then return '{"e":"ban"}'; end if;
  if public.login_old() then return '{"e":"out"}'; end if;
  need := case p_item when 'suit_js' then 30 when 'suit_m31' then 0 end;
  if need is null then return '{"e":"item"}'; end if;
  select data, rev into d, rv from public.player_saves where user_id = me for update;   -- 창·기기 두 개가 함께 불러도 한 번씩 차례로
  if d is null then return '{"e":"save"}'; end if;
  own := public.econ_arr(d->>'wr_own2');
  select * into w from public.econ_own where user_id = me and item = p_item;
  if own ? p_item and w.item is not null then return public.econ_ans(d, rv, w.rev = rv, 0, 0); end if;   -- 이미 받음: 답을 잃고 다시 물은 것이면 같은 답
  if w.item is null and need > (select x.lv from public.chat_who(me) x) then return '{"e":"lv"}'; end if;
  -- 3·1절 세트: 그날이거나, 그날 접속이 적혀 있거나, 운영자일 때만
  if p_item = 'suit_m31' then
    if w.item is null and not public.m31_is(now()) and not public.chat_is_admin(me) and not exists(select 1 from public.m31_day where user_id = me) then return '{"e":"none"}'; end if;
    delete from public.m31_day where user_id = me;   -- 받으면 접속 기록은 바로 지움
  end if;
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

-- 확인: 셋 다 true
select (select count(*) = 2 from cron.job where jobname in ('m31-mark', 'm31-end')) as jobs,
  public.map_own_fix('{"ot":"m31","sc":"m"}', '["suit_m31"]')->>'ot' = 'm31' and public.map_own_fix('{"ot":"m31","sc":"m"}', '[]')->>'ot' = 'glide' as look,
  public.map_own_fix('{"ot":"js","sc":"m"}', '["suit_js"]')->>'ot' = 'js' as hanbok;
