-- 마린커넥트 저장 검사 (2026-12-25 사용자 '지금 검사'). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 먼저 docs/supabase.sql → supabase_chat.sql → supabase_econ.sql 을 실행해 둔 상태여야 한다.
--
-- 게임은 하트·아이템·생물·깬 단계를 기기에서 계산해 저장한다. 저장(player_saves)하는 순간 서버가 '늘어난 만큼 근거가 있는지' 본다.
--  · 깬 단계: 1부터 차례로만, 한 판에 12초꼴보다 빨리 늘지 않게 (쉬는 동안 모이는 몫은 300판까지)
--  · 생물: 깬 단계에서 받은 기록(claimed 'clear:v2:단계:생물:번호')이 있는 만큼만. 한 단계에 1마리(999단계만 여럿), 10의 배수가 아닌 단계는 나올 확률(약 27%)을 크게 넘지 않게
--  · 아이템: 판에서 얻은 것 + 산 것(mc_buy)만큼만 / 하트: 10분에 1개 + 판·광고·산 것만큼만 / 아쿠아리움 단계: 산 만큼만
-- 단계·생물이 틀리면 마린커넥트 기록만 저장 전으로 되돌리고, 하트·아이템·단계(수조)는 넘친 만큼만 줄인다. 진주·옷·훈련기록은 건드리지 않는다.
-- 고치면 wr_mcfix 숫자가 올라가고, 게임(account.js FIX)이 서버 기록을 다시 받는다. 걸린 것은 econ_flags → 운영자 ☰ '저장 검사 기록'(이름 'mc:…').
-- 트리플매치(오락실 두 번째 게임, 2026-12-26): 하트·생물을 함께 쓰므로 여기서 같이 본다. 받은 기록은 지갑 claimed의 'tm:v1:단계:이름'
--  · 깬 단계(whales:triple:solo:v1): 마린커넥트와 같은 방식(차례로, 두 게임 합쳐 12초에 1판꼴)
--  · 생물: 5의 배수 단계에서 한 마리 / 아이템: 끝자리 3·8 단계에서 한 개 / 하트 타일: 17의 배수 단계에서 한 번(깨기 전에도 받으므로 다음 단계까지). 이 모양이 아닌 'tm:' 키는 받지 않음
--  · 아이템 개수(whales:triple:items:v1)와 미션(whales:triple:daily:v1)은 아직 보지 않는다
-- 가격은 게임 store()·scenes.ts PRICE와 같게 (바꾸면 mc_price도).
-- 예전 화면이 열려 있는 사람을 위해 2026-12-26 0시(한국)부터 검사한다 (mc_check_from).

create table if not exists public.mc_guard (
  user_id uuid primary key references auth.users(id) on delete cascade,
  at      timestamptz not null default now(),   -- 마지막으로 검사한 시각
  cc      real not null default 300,            -- 더 깰 수 있는 단계 수 (12초에 1, 최대 300)
  hc      real not null default 5,              -- 더 차오를 수 있는 하트 (10분에 1, 최대 5)
  pend    integer[] not null default '{0,0,0,0,0,0}',  -- 샀지만 아직 저장에 안 나타난 것: 하트·힌트·섞기·폭탄·시간·망치
  tier    integer not null default 1            -- 산 아쿠아리움 단계
);
alter table public.mc_guard enable row level security;
revoke all on public.mc_guard from anon, authenticated;

create or replace function public.mc_check_from() returns timestamptz language sql immutable set search_path = '' as $$ select '2026-12-26 00:00:00+09'::timestamptz $$;

-- 사는 것: 이름 → [진주, 하트, 힌트, 섞기, 폭탄, 시간, 망치]
create or replace function public.mc_price(k text) returns integer[] language sql immutable set search_path = '' as $$
  select case k
    when 'heart:1' then '{2,1,0,0,0,0,0}' when 'heart:5' then '{9,5,0,0,0,0,0}' when 'heart:10' then '{17,10,0,0,0,0,0}'
    when 'hint:1' then '{2,0,1,0,0,0,0}' when 'hint:5' then '{9,0,5,0,0,0,0}'
    when 'shuffle:1' then '{3,0,0,1,0,0,0}' when 'shuffle:5' then '{13,0,0,5,0,0,0}'
    when 'bomb:1' then '{6,0,0,0,1,0,0}' when 'bomb:5' then '{27,0,0,0,5,0,0}'
    when 'time_plus:1' then '{4,0,0,0,0,1,0}' when 'time_plus:5' then '{18,0,0,0,0,5,0}'
    when 'hammer:1' then '{5,0,0,0,0,0,1}' when 'hammer:5' then '{22,0,0,0,0,0,5}'
    when 'gift:1' then '{18,0,1,1,1,1,1}'
    -- 트리플매치: 아이템 칸이 달라 진주만 적음 (tmSave.ts ITEM_PRICE, 5개 = 4.5개 값)
    when 'tm0:1' then '{2,0,0,0,0,0,0}' when 'tm0:5' then '{9,0,0,0,0,0,0}'
    when 'tm1:1' then '{3,0,0,0,0,0,0}' when 'tm1:5' then '{13,0,0,0,0,0,0}'
    when 'tm2:1' then '{5,0,0,0,0,0,0}' when 'tm2:5' then '{22,0,0,0,0,0,0}'
    when 'tm3:1' then '{8,0,0,0,0,0,0}' when 'tm3:5' then '{36,0,0,0,0,0,0}'
    when 'tm:continue' then '{10,0,0,0,0,0,0}' end::integer[] $$;

create or replace function public.mc_json(t text) returns jsonb language plpgsql immutable set search_path = '' as $$
declare j jsonb; begin j := t::jsonb; return case when jsonb_typeof(j) = 'object' then j else '{}' end; exception when others then return '{}'; end $$;
create or replace function public.mc_num(j jsonb) returns integer language sql immutable set search_path = '' as $$
  select case when jsonb_typeof(j) = 'number' then least(greatest(floor((j#>>'{}')::numeric), 0), 1000000)::integer else 0 end $$;

-- 상점에서 사기·수조 열기: 서버에 먼저 적고, 게임이 그 뒤에 진주를 뺌 (쓴 진주는 econ_log 'fee'로 하루 계산에 들어감)
create or replace function public.mc_buy(p_k text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); a integer[]; n integer; t integer; pr integer; begin
  if me is null then return '{"e":"login"}'; end if;
  if public.chat_ban(me, 'account') is not null then return '{"e":"ban"}'; end if;
  insert into public.mc_guard(user_id) values (me) on conflict do nothing;
  if p_k ~ '^tier:[0-9]{1,2}$' then
    n := split_part(p_k, ':', 2)::integer;
    select g.tier into t from public.mc_guard g where user_id = me for update;
    t := greatest(t, least(25, public.mc_num(public.mc_json((select data->>'whales:aquarium:v1' from public.player_saves where user_id = me))->'tier')));
    if n < 2 or n > 25 or n > t + 1 then return '{"e":"kind"}'; end if;
    if n <= t then return '{"ok":true,"had":true}'; end if;
    pr := ('{0,30,50,80,120,160,200,250,300,400,450,500,550,600,650,700,750,800,850,900,950,1000,1100,1200,1500}'::integer[])[n];
    update public.mc_guard set tier = n where user_id = me;
  else
    a := public.mc_price(p_k);
    if a is null then return '{"e":"kind"}'; end if;
    pr := a[1];
    update public.mc_guard set pend = array[pend[1]+a[2], pend[2]+a[3], pend[3]+a[4], pend[4]+a[5], pend[5]+a[6], pend[6]+a[7]] where user_id = me;
  end if;
  insert into public.econ_log(user_id, kind, amount) values (me, 'fee', pr);
  return jsonb_build_object('ok', true, 'p', pr);
end $$;

create or replace function public.mc_check() returns trigger language plpgsql security definer set search_path = '' as $$
declare me uuid := new.user_id; od jsonb := '{}'; W constant text := 'whales:local:wallet:v1'; B constant text := 'whales:marine:guest:solo:v1'; A constant text := 'whales:aquarium:v1'; TB constant text := 'whales:triple:solo:v1';
  ow jsonb; nw jsonb; ob jsonb; nb jsonb; oc jsonb; nc jsonb; g public.mc_guard; vc real; vh real; bad text; k text; note text := '';
  n0 integer; n1 integer; mx integer; slots integer; ads integer; d integer; u integer; i integer; have integer; want integer; r record; t0 integer; t1 integer; c1 integer; m1 integer; it jsonb; vp integer[];
  p0 integer; p1 integer; pm0 integer; pm1 integer; ot jsonb; nt jsonb; tz jsonb := '[]';
  nz jsonb := '[]'; m0 integer; T constant text[] := '{hint,shuffle,bomb,time_plus,hammer}'; base constant integer[] := '{3,2,1,2,1}'; begin
  if now() < public.mc_check_from() then return new; end if;
  if tg_op = 'UPDATE' then od := old.data; end if;
  -- 고친 횟수 표시는 서버 것
  if od ? 'wr_mcfix' then new.data := jsonb_set(new.data, '{wr_mcfix}', od->'wr_mcfix'); else new.data := new.data - 'wr_mcfix'; end if;
  if new.data->>W is not distinct from od->>W and new.data->>B is not distinct from od->>B and new.data->>A is not distinct from od->>A and new.data->>TB is not distinct from od->>TB then return new; end if;
  insert into public.mc_guard(user_id) values (me) on conflict do nothing;
  select * into g from public.mc_guard where user_id = me for update;
  vc := least(300, g.cc + greatest(0, extract(epoch from now() - g.at)) / 12); vh := least(5, g.hc + greatest(0, extract(epoch from now() - g.at)) / 600); vp := g.pend;
  begin
    ow := public.mc_json(od->>W); nw := public.mc_json(new.data->>W); ob := public.mc_json(od->>B); nb := public.mc_json(new.data->>B); ot := public.mc_json(od->>TB); nt := public.mc_json(new.data->>TB);
    oc := case when jsonb_typeof(ow->'claimed') = 'object' then ow->'claimed' else '{}' end; nc := case when jsonb_typeof(nw->'claimed') = 'object' then nw->'claimed' else '{}' end;
    if od ? W and not (new.data ? W) then bad := 'gone'; end if;   -- 지갑을 통째로 지우고 다시 받기
    -- ① 깬 단계
    select count(*), coalesce(max(case when e ~ '^[0-9]{1,3}$' then e::integer else 9999 end), 0) into n0, m0 from jsonb_object_keys(ob) e;
    select count(*), coalesce(max(case when e ~ '^[0-9]{1,3}$' then e::integer else 9999 end), 0) into n1, mx from jsonb_object_keys(nb) e;
    if bad is null and (mx <> n1 and m0 = n0 or n1 < n0) then bad := 'stage'; end if;
    select count(*), coalesce(max(case when e ~ '^[0-9]{1,3}$' then e::integer else 9999 end), 0) into p0, pm0 from jsonb_object_keys(ot) e;
    select count(*), coalesce(max(case when e ~ '^[0-9]{1,3}$' then e::integer else 9999 end), 0) into p1, pm1 from jsonb_object_keys(nt) e;
    if bad is null and (pm1 <> p1 and pm0 = p0 or p1 < p0) then bad := 'tmstage'; end if;
    if bad is null and (n1 - n0) + (p1 - p0) > vc then bad := 'speed'; end if;
    -- ② 받은 기록: 지울 수 없음, 새 기록은 깬 단계 것만
    if bad is null and exists (select 1 from jsonb_object_keys(oc) e where not nc ? e) then bad := 'claim'; end if;
    if bad is null then
      select coalesce(jsonb_agg(to_jsonb(q)), '[]') into nz from (select case when e ~ '^clear:v2:[0-9]{1,3}:[a-z0-9_]+:[0-9]+$' then split_part(e, ':', 3)::integer when e ~ '^slot[0-9]{1,3}(:[12])?$' then substring(split_part(e, ':', 1) from 5)::integer end st,
               case when e ~ '^clear:v2:[0-9]{1,3}:[a-z0-9_]+:[0-9]+$' then split_part(e, ':', 4) end id, e ~ '^slot[0-9]{1,3}(:[12])?$' slot,
               e ~ '^demo-ad:[0-9]{1,6}:[0-2]$' and abs(split_part(e, ':', 2)::integer - floor((extract(epoch from now()) + 32400) / 86400)) <= 1 ad
        from jsonb_object_keys(nc) e where not oc ? e and nc->e = 'true') q;
      if exists (select 1 from jsonb_to_recordset(nz) z(st integer, id text, slot boolean, ad boolean) where st > n1 + (case when slot then 1 else 0 end) or st < 1) then bad := 'claim'; end if;
      if bad is null and exists (select 1 from jsonb_to_recordset(nz) z(st integer, id text, slot boolean, ad boolean) where id is not null group by st having
           count(*) filter (where id <> 'pearl' and not id = any(T)) > (case when st = 999 then 100 else 1 end)
        or count(*) filter (where id = any(T)) > (case when st % 50 = 0 then 3 when st % 5 = 0 then 1 else 0 end) or count(*) filter (where id = 'pearl') > 3) then bad := 'claim'; end if;
    end if;
    -- ②-2 트리플매치 받은 기록: 단계마다 정해진 것만 (한 단계에 생물·아이템은 한 번 — 전에 받은 것까지 함께 셈)
    if bad is null then
      select coalesce(jsonb_agg(to_jsonb(q)), '[]') into tz from (select split_part(e, ':', 3) st, split_part(e, ':', 4) id, not oc ? e fresh
        from jsonb_object_keys(nc) e where e ~ '^tm:v1:[1-9][0-9]{0,2}:[a-z0-9_]+$' and nc->e = 'true') q;   -- 키 모양이 하나뿐이라 한 단계의 하트·진주 키도 하나뿐
      if exists (select 1 from jsonb_object_keys(nc) e where e like 'tm:%' and not oc ? e and e !~ '^tm:v1:[1-9][0-9]{0,2}:[a-z0-9_]+$')
      or exists (select 1 from jsonb_to_recordset(tz) z(st text, id text, fresh boolean) where fresh and not (case when st ~ '^[1-9][0-9]{0,2}$' then
           case when id = 'pearl' then st::integer <= p1
                when id = 'heart' then st::integer % 17 = 0 and st::integer <= p1 + 1
                when id in ('tm_undo','shuffle','tm_eraser','bomb') then st::integer % 5 = 3 and st::integer <= p1
                when id ~ '^(0[0-9][1-9]|0[1-9]0|100)$' then st::integer % 5 = 0 and st::integer <= p1 else false end else false end))
      or exists (select 1 from jsonb_to_recordset(tz) z(st text, id text, fresh boolean) where id not in ('pearl','heart') group by st having count(*) > 1 and bool_or(fresh)) then bad := 'tmclaim'; end if;
    end if;
    -- ③ 생물: 받은 기록만큼만, 나올 확률을 크게 넘지 않게
    if bad is null and exists (select 1 from jsonb_each(case when jsonb_typeof(nw->'owned') = 'object' then nw->'owned' else '{}' end) e
        where public.mc_num(e.value) > public.mc_num(ow->'owned'->e.key) + (select count(*) from jsonb_to_recordset(nz) z(st integer, id text, slot boolean, ad boolean) where z.id = e.key)
          + (select count(*) from jsonb_to_recordset(tz) y(st text, id text, fresh boolean) where y.fresh and y.id = e.key)) then bad := 'creature'; end if;
    if bad is null and exists (select 1 from jsonb_to_recordset(nz) z(st integer, id text, slot boolean, ad boolean) where id is not null and id <> 'pearl' and not id = any(T) and st % 10 <> 0 and st <> 999) then
      select count(*) into c1 from jsonb_object_keys(nc) e where e ~ '^clear:v2:[0-9]{1,3}:[a-z0-9]+:0$' and split_part(e, ':', 3)::integer % 10 <> 0 and split_part(e, ':', 3) <> '999' and split_part(e, ':', 4) <> 'pearl' and not split_part(e, ':', 4) = any(T);
      m1 := n1 - n1 / 10;
      if c1 > 3 + .27 * m1 + 4.5 * sqrt(.2 * m1) then bad := 'luck'; end if;
    end if;
    if bad is null then
      vc := vc - greatest(0, n1 - n0) - greatest(0, p1 - p0);
      select count(*) filter (where slot), count(*) filter (where ad) into slots, ads from jsonb_to_recordset(nz) z(st integer, id text, slot boolean, ad boolean);
      if new.data ? W then
        -- ④ 아이템
        it := case when jsonb_typeof(nw->'items') = 'array' then nw->'items' else '[]' end;
        for i in 1..5 loop
          have := case when od ? W then public.mc_num(ow->'items'->(i-1)) else base[i] end; want := public.mc_num(it->(i-1));
          d := want - have - (select count(*) from jsonb_to_recordset(nz) z(st integer, id text, slot boolean, ad boolean) where id = T[i]);
          if d > 0 then u := least(d, vp[i+1]); vp[i+1] := vp[i+1] - u; d := d - u; end if;
          if d > 0 then u := least(d, slots); slots := slots - u; d := d - u; end if;
          if d > 0 then note := note || 'item '; nw := jsonb_set(nw, array['items', (i-1)::text], to_jsonb(want - d)); end if;
        end loop;
        -- ⑤ 하트
        have := case when od ? W then public.mc_num(ow->'hearts') else 5 end; want := public.mc_num(nw->'hearts'); d := want - have - ads - (select count(*) from jsonb_to_recordset(tz) y(st text, id text, fresh boolean) where y.fresh and y.id = 'heart');
        if d > 0 then u := least(d, vp[1]); vp[1] := vp[1] - u; d := d - u; end if;
        if d > 0 then u := least(d, slots); slots := slots - u; d := d - u; end if;
        if d > 0 then u := least(d, floor(vh)::integer, greatest(0, 5 - have)); vh := vh - u; d := d - u; end if;
        if d > 0 then note := note || 'heart '; nw := jsonb_set(nw, '{hearts}', to_jsonb(want - d)); end if;
        if note <> '' then new.data := jsonb_set(new.data, array[W], to_jsonb(nw::text)); end if;
      end if;
      -- ⑥ 아쿠아리움 단계
      t1 := public.mc_num(public.mc_json(new.data->>A)->'tier'); t0 := greatest(1, g.tier, public.mc_num(public.mc_json(od->>A)->'tier'));
      if t1 > t0 then note := note || 'tier '; new.data := jsonb_set(new.data, array[A], to_jsonb(jsonb_set(public.mc_json(new.data->>A), '{tier}', to_jsonb(t0))::text)); end if;
    else
      foreach k in array array[W, B, A, 'whales:marine:release:v1', 'whales:dex:met', TB, 'whales:triple:items:v1', 'whales:triple:daily:v1'] loop
        if od ? k then new.data := jsonb_set(new.data, array[k], od->k); else new.data := new.data - k; end if;
      end loop;
      note := bad;
    end if;
  exception when others then
    insert into public.econ_flags(user_id, what) values (me, 'mc:err ' || left(sqlerrm, 60)); return new;   -- 검사가 고장 나도 저장은 되게
  end;
  begin
  update public.mc_guard set at = now(), cc = vc, hc = vh, pend = vp where user_id = me;
  if note <> '' then
    new.data := jsonb_set(new.data, '{wr_mcfix}', to_jsonb((public.econ_int(od->>'wr_mcfix') + 1)::text));
    insert into public.econ_flags(user_id, what) values (me, 'mc:' || trim(note));
  end if;
  exception when others then null; end;
  return new;
end $$;
drop trigger if exists mc_check on public.player_saves;
create trigger mc_check before insert or update on public.player_saves for each row execute function public.mc_check();   -- econ_check 다음(이름 순서)

do $$ declare f text; begin foreach f in array array['mc_check_from()','mc_price(text)','mc_json(text)','mc_num(jsonb)','mc_buy(text)','mc_check()'] loop
  execute 'revoke all on function public.' || f || ' from public, anon, authenticated'; end loop; end $$;
grant execute on function public.mc_buy(text) to authenticated;
