-- ===== 부하 시험용 (시험용 Supabase 프로젝트에서만! 실제 서버 금지) =====
-- 가짜 회원 100명을 만들고, 로그인 없이 그 회원인 것처럼 게임 함수를 부르는 lt_rpc를 만든다. 시험이 끝나면 프로젝트를 통째로 지운다.
insert into auth.users(id, instance_id, aud, role, email, created_at, updated_at)
  select ('00000000-0000-4000-8000-' || lpad(i::text, 12, '0'))::uuid, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'u' || i || '@lt.invalid', now(), now()
  from generate_series(1, 100) i on conflict do nothing;
insert into auth.identities(provider_id, user_id, identity_data, provider, created_at, updated_at)
  select 'lt' || i, ('00000000-0000-4000-8000-' || lpad(i::text, 12, '0'))::uuid, jsonb_build_object('sub', 'lt' || i), 'kakao', now(), now()
  from generate_series(1, 100) i on conflict do nothing;
-- 저장 기록: 닉네임·Lv30쯤·차림(장비 포함) + 훈련기록 등 실제 기록만 한 약 30KB
insert into public.player_saves(user_id, data)
  select ('00000000-0000-4000-8000-' || lpad(i::text, 12, '0'))::uuid, jsonb_build_object(
    'wr_prof', jsonb_build_object('nick', '시험' || i, 'g', case when i % 2 = 0 then 'm' else 'f' end)::text, 'wr_exp', '10620', 'wr_pearl', '500',
    'wr_wear', jsonb_build_object('g', case when i % 2 = 0 then 'm' else 'f' end, 'nh', case when i % 2 = 0 then 'side_part' else 'bob' end, 'nhc', 'black', 'sk', i % 5, 'ot', 'glide', 'sc', 'purple',
      'gear', jsonb_build_object('mask', 'black', 'dc', 'black', 'fin', 'bi2', 'shoe', 'clog_pink', 'hcase', 'orange', 'belt', jsonb_build_object('band', '#262632', 'buckle', '#9daab8', 'ws', jsonb_build_array('#f4f6f8', '#f4f6f8'))))::text,
    'wr_tlog', (select string_agg(md5(i || '-' || x), '') from generate_series(1, 930) x))
  from generate_series(1, 100) i on conflict do nothing;

create or replace function public.lt_rpc(u integer, f text, a jsonb default '{}') returns jsonb language plpgsql security definer set search_path = '' as $$
declare id uuid; t timestamptz := clock_timestamp(); r jsonb; begin
  if u is null or u not between 1 and 100 then return '{"e":"user"}'; end if;
  id := ('00000000-0000-4000-8000-' || lpad(u::text, 12, '0'))::uuid;
  perform set_config('request.jwt.claim.sub', id::text, true), set_config('request.jwt.claims', jsonb_build_object('sub', id, 'role', 'authenticated')::text, true);
  if auth.uid() is distinct from id then return '{"e":"uid"}'; end if;
  case f
    when 'ping' then r := '{"ok":true}';
    when 'map_sync' then r := public.map_sync(a);
    when 'map_tick' then r := public.map_tick(a);
    when 'st_sync' then r := public.st_sync();
    when 'st_pick' then r := public.st_pick((a->>'z')::integer, (a->>'n')::integer, (a->>'g')::integer);
    when 'bt_sync' then r := public.bt_sync((a->>'s')::integer);
    when 'boat_sync' then r := public.boat_sync(a);
    when 'sh_poll' then r := public.sh_poll((a->>'after')::bigint);
    when 'sh_send' then r := public.sh_send(a->>'t');
    when 'chat_me' then r := public.chat_me();
    when 'chat_poll' then r := public.chat_poll((a->>'after')::bigint);
    when 'chat_send' then r := public.chat_send(a->>'t');
    when 'save' then update public.player_saves set data = data || a, rev = rev + 1 where user_id = id; r := '{"ok":true}';
    else r := '{"e":"fn"}';
  end case;
  return jsonb_build_object('d', r, 'ms', round(extract(epoch from clock_timestamp() - t) * 1000, 1));
end $$;
revoke all on function public.lt_rpc(integer, text, jsonb) from public;
grant execute on function public.lt_rpc(integer, text, jsonb) to anon;
notify pgrst, 'reload schema';
select (select count(*) from auth.users) as "가짜 회원", (select count(*) from public.player_saves) as "저장 기록", (select round(avg(octet_length(data::text)) / 1000) from public.player_saves) as "기록 KB",
  public.lt_rpc(1, 'map_sync', '{"x":195,"y":158,"d":"down","n":0}') as "맵", public.lt_rpc(2, 'st_sync')->'ms' as "쓰레기 ms", public.lt_rpc(3, 'bt_sync', '{"s":-1}')->'ms' as "큰쓰레기 ms", public.lt_rpc(4, 'boat_sync')->'ms' as "보트 ms", public.lt_rpc(5, 'chat_me')->'d' as "알림";
