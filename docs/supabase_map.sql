-- 다른 이용자가 맵에 보이기 (2026-12-18). Supabase → SQL Editor에서 한 번 실행한다. docs/supabase_chat.sql을 먼저 실행해 두어야 한다. 다시 실행해도 된다.
-- 지금 맵에 있는 회원의 자리만 잠깐 담는다. 마지막 소식 뒤 12초가 지나면 남에게 안 보이고, 10분마다 지운다. 지나온 자리는 남기지 않는다.
-- 여는 날·운영자만 먼저 쓰는 것은 채팅방과 같다(chat_closed). 실시간 메시지(월 한도 있음) 대신 2~5초마다 map_sync를 부른다.
create unlogged table if not exists public.map_here (
  user_id uuid primary key references auth.users(id) on delete cascade,
  tag     text not null,                        -- 남에게 보내는 짧은 표시 (chat_tag)
  nick    text not null,
  lv      integer not null,
  look    jsonb not null default '{}',
  who_at  timestamptz not null,                 -- 닉네임·레벨·차림을 읽어 온 시각
  x       real not null,
  y       real not null,
  st      jsonb not null,                       -- 가는 길, 방향, 동작
  act_n   integer not null default 0,
  act_at  timestamptz not null default now(),
  at      timestamptz not null default now()
) with (fillfactor = 50);
alter table public.map_here enable row level security;
revoke all on public.map_here from anon, authenticated;

-- 화면이 보낸 값에서 숫자만, 정해진 범위로
create or replace function public.map_num(p jsonb, lo real, hi real) returns real language sql immutable set search_path = '' as $$
  select case when jsonb_typeof(p) = 'number' then greatest(lo::numeric, least(hi::numeric, round((p #>> '{}')::numeric, 2)))::real end $$;
-- 저장된 게임 기록에서 차림만
-- 2026-12-23: 남에게 보이는 차림은 산 것만 (게임 gearMine·슈트 확인과 같은 규칙). 산 물건 목록 wr_own2는 저장할 때 econ_check가 검사한 것.
--   안 산 슈트 → 글라이드스킨 퍼플, 안 산 유료 헤어 → 기본 머리(여 단발·남 사이드 파트), 안 산 장비 → 뺌, 웨이트는 산 개수만큼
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

-- 내 자리를 알리고, 가까운 다이버 20명의 자리를 받는다
create or replace function public.map_sync(p jsonb) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); h public.map_here; w record; b jsonb; mx real; my real; s jsonb; pts jsonb; n integer; nk text; z boolean; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  mx := public.map_num(p->'x', -20, 560); my := public.map_num(p->'y', -20, 560);
  if mx is null or my is null then return '{"e":"bad"}'; end if;
  select * into h from public.map_here where user_id = me;
  if h.at > now() - interval '400 milliseconds' then return '{"e":"fast"}'; end if;
  -- 닉네임·차림은 1분마다, 바꿨다고 알리면 5초 뒤부터 다시 읽음
  if h.user_id is null or h.who_at < now() - interval '1 minute' or (p->'f' = 'true' and h.who_at < now() - interval '5 seconds') then
    b := public.chat_ban(me, 'account'); if b is not null then delete from public.map_here where user_id = me; return jsonb_build_object('e', 'ban'); end if;
    w := public.chat_who(me); if w.nick is null then return '{"e":"nick"}'; end if;
    nk := case when public.chat_bad(w.nick) or public.chat_link(w.nick) then '다이버' else w.nick end;
    insert into public.map_here(user_id, tag, nick, lv, look, who_at, x, y, st) values (me, public.chat_tag(me), nk, w.lv, public.map_look(me), now(), mx, my, '{}')
      on conflict (user_id) do update set nick = excluded.nick, lv = excluded.lv, look = excluded.look, who_at = now();
  end if;
  if jsonb_typeof(p->'w') = 'array' then
    select jsonb_agg(jsonb_build_array(a, c) order by i) into pts from (select i, public.map_num(e->0, -20, 560) a, public.map_num(e->1, -20, 560) c from jsonb_array_elements(p->'w') with ordinality q(e, i) where i <= 8) z where a is not null and c is not null;
  end if;
  s := jsonb_strip_nulls(jsonb_build_object('w', pts, 'r', case when p->'r' = 'true' then 1 end,
    'd', case when p->>'d' in ('up','down','left','right') then p->>'d' end, 'a', case when p->>'a' in ('sit','clean','wave','ok','v','heart','float') then p->>'a' end,   -- float: 배에서 뛰어들어 부이에 떠 있음 (2026-12-23)
    -- 2026-12-21: 게임·채팅·훈련 화면을 연 동안 (다른 사람 화면에 작은 띠)
    'b', case when p->>'b' in ('game','chat','train') then p->>'b' end,
    -- 2026-12-25: 산책시키는 강아지(2026-12-27 여섯 마리)와 동작 (Lv10부터 — 레벨은 아래 update에서 확인)
    'dg', case when p->>'dg' in ('white','yellow','baduki','black','choco','gray') then p->>'dg' end, 'da', case when p->>'dg' in ('white','yellow','baduki','black','choco','gray') and p->>'da' in ('run','rest','sniff') then p->>'da' end));
  -- 2026-12-29: 사진 스팟(반지름 4.5 = m13/walk.json photo.r) 안에서 고른 포즈. 존 밖이면 저절로 빠짐
  z := (mx - 97) ^ 2 + (my - 140) ^ 2 < 20.25;
  if z and p->>'q' in ('wave','ok','v','heart','sit') then s := s || jsonb_build_object('q', p->>'q'); end if;
  if s->>'a' = 'sit' then s := s || jsonb_build_object('s', jsonb_build_array(coalesce(public.map_num(p->'s'->0, -2, 3), 0), case when p->'s'->1 = '1' then 1 else 0 end, coalesce(public.map_num(p->'s'->2, -3, 3), 0.12), coalesce(public.map_num(p->'s'->3, -3, 3), 0.12))); end if;
  n := coalesce(public.map_num(p->'n', 0, 1000000), 0)::integer;
  update public.map_here set x = mx, y = my, st = case when lv >= 10 then s else s - 'dg' - 'da' end, act_at = case when act_n = n then act_at else now() end, act_n = n, at = now() where user_id = me;
  -- 2026-12-22 전송량 줄이기: p.kv = 이미 받은 차림 ['태그:번호', …]. 그 차림이 그대로면 k(차림)를 빼고 보냄. kv가 없는 옛 게임은 늘 k를 받음
  return jsonb_build_object('l', (select coalesce(jsonb_agg(jsonb_build_object('u', q.tag, 'n', q.nick, 'lv', q.lv, 'x', q.x, 'y', q.y, 'c', q.act_n, 'g', floor(extract(epoch from now() - q.act_at) * 1000)) || q.st
      || case when jsonb_typeof(p->'kv') = 'array' and p->'kv' ? (q.tag || ':' || left(md5(q.look::text), 6)) then '{}' else jsonb_build_object('k', q.look, 'v', left(md5(q.look::text), 6)) end), '[]')
    from (select * from public.map_here m where m.user_id <> me and m.at > now() - interval '12 seconds'
        and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = m.user_id)
      order by (m.x - mx) ^ 2 + (m.y - my) ^ 2 limit 20) q)) || case when z then jsonb_build_object('u', public.chat_tag(me)) else '{}' end;   -- u: 내 표시(사진 줄 순서를 미리보기에서도 같게)
end $$;

-- 2026-12-22 전송량 줄이기: 맵에 있을 때 2.5초마다 부르는 함수 하나. 맵 자리(m)와 함께, 때가 된 것만 같이 받음 (따로 부르면 응답마다 머리글이 붙어 전송량이 늘어남)
-- p.xt: st(작은 쓰레기, 2026-12-29부터 옛 화면만) · sh {after}(외치기) · bt 슬롯, br 몇 번째, bg 받은 표시를 남기는 화면(큰 쓰레기) · pb {after,h}(조약돌) · bo {a,n}(보트 상태만, 타기·내리기는 boat_sync로) · me(알림·정지). 하나가 실패해도 나머지는 보냄
create or replace function public.map_tick(p jsonb) returns jsonb language plpgsql security definer set search_path = '' as $$
declare x jsonb := coalesce(p->'xt', '{}'); r jsonb; begin
  if auth.uid() is null then return '{"e":"login"}'; end if;
  r := jsonb_build_object('m', public.map_sync(p - 'xt'));
  -- 잠그는 것(큰 쓰레기 bt_slots for update)은 맨 뒤에: 함수 하나가 한 묶음이라 잠금이 끝날 때까지 이어짐
  if x ? 'sh' then begin r := r || jsonb_build_object('sh', public.sh_poll(nullif(x->'sh'->>'after', '')::bigint)); exception when others then r := r || '{"sh":{"e":"x"}}'; end; end if;
  if x ? 'me' then begin r := r || jsonb_build_object('me', public.chat_me()); exception when others then r := r || '{"me":{"e":"x"}}'; end; end if;
  if x ? 'st' then begin r := r || jsonb_build_object('st', public.st_sync()); exception when others then r := r || '{"st":{"e":"x"}}'; end; end if;
  if x ? 'pb' then begin r := r || jsonb_build_object('pb', public.peb_sync(coalesce(x->'pb', '{}'))); exception when others then r := r || '{"pb":{"e":"x"}}'; end; end if;   -- 조약돌 (docs/supabase_peb.sql, 2026-12-23)
  if x ? 'bo' then begin r := r || jsonb_build_object('bo', public.boat_sync(coalesce(x->'bo', '{}') - 'op')); exception when others then r := r || '{"bo":{"e":"x"}}'; end; end if;
  if x ? 'bt' then begin r := r || jsonb_build_object('bt', public.bt_sync(coalesce((x->>'bt')::integer, -1), (x->>'br')::integer, coalesce(x->>'bg' = '1', false))); exception when others then r := r || '{"bt":{"e":"x"}}'; end; end if;
  return r;
end $$;

-- 단체사진 (2026-12-25, 지금은 옛 화면만 부름. 자리도 옛 자리 그대로 둠): 옛 사진 스팟(게임 좌표 169, 145) 3 m 안에 있는 회원을 100명까지. 찍을 때만 부름, 저장하지 않음
--   모두의 사진에서 줄이 같게 순서는 날짜와 표시(tag)로 정함. 내가 스팟에 없으면 빈 목록. 게임·채팅·훈련 화면을 연 사람, 차단한 사람은 뺌
create or replace function public.photo_people() returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_closed(me) then return '{"e":"soon"}'; end if;
  if not exists(select 1 from public.map_here where user_id = me and at > now() - interval '12 seconds' and (x - 169) ^ 2 + (y - 145) ^ 2 < 64) then return '{"l":[]}'; end if;
  return jsonb_build_object('l', (select coalesce(jsonb_agg(case when q.user_id = me then '{"me":1}'::jsonb else jsonb_build_object('n', q.nick, 'k', q.look) end order by q.o), '[]')
    from (select m.user_id, m.nick, m.look, md5(m.tag || current_date) o from public.map_here m
      where m.user_id = me or (m.at > now() - interval '12 seconds' and (m.x - 169) ^ 2 + (m.y - 145) ^ 2 < 36 and not (m.st ? 'b')
        and not exists(select 1 from public.chat_blocks k where k.user_id = me and k.target = m.user_id))
      order by (m.user_id = me) desc, (m.x - 169) ^ 2 + (m.y - 145) ^ 2 limit 100) q));
end $$;
revoke all on function public.photo_people() from public, anon;
grant execute on function public.photo_people() to authenticated;

do $$ declare f record; begin
  for f in select p.oid::regprocedure s, p.proname n from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'map\_%' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s);
    if f.n in ('map_sync', 'map_tick') then execute format('grant execute on function %s to authenticated', f.s); end if;
  end loop; end $$;
select cron.schedule('map-clean', '*/10 * * * *', $$delete from public.map_here where at < now() - interval '1 minute'$$);
