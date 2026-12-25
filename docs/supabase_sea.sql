-- 로컬다이버 바다 자료를 매시간 받게 깃허브를 깨우기 (2026-12-25)
-- 깃허브 예약 실행(.github/workflows/sea-data.yml)은 붐빌 때 건너뛰어 5~8시간에 한 번만 돌던 때가 있음
--   → 서버가 매시 17분에 "지금 실행" 신호를 보냄. 깃허브 예약은 예비로 그대로 둠.
-- 먼저 할 일: Supabase → Vault에 비밀 하나 넣기
--   이름 github_sea · 값 = 깃허브 토큰 (이 저장소 하나만, 권한은 Actions 읽기·쓰기 하나만)
--   토큰은 이 파일·채팅·저장소에 절대 적지 않는다. 만료되면 Vault의 값만 새것으로 바꾼다.
-- Supabase SQL Editor에서 통째로 실행. 다시 실행해도 됨(실행할 때마다 신호를 한 번 보냄).

create extension if not exists pg_cron;
create extension if not exists pg_net;

create or replace function public.sea_ping() returns bigint
language plpgsql security definer set search_path = '' as $$
declare t text; r bigint;
begin
  select btrim(decrypted_secret, E' \t\r\n') into t from vault.decrypted_secrets where name = 'github_sea';
  if coalesce(t, '') = '' then raise exception 'Vault에 github_sea 토큰이 없어요'; end if;
  select net.http_post(
    url := 'https://api.github.com/repos/whales-team-lee/whales-team-lee.github.io/actions/workflows/sea-data.yml/dispatches',
    body := '{"ref":"main"}'::jsonb,
    headers := jsonb_build_object('Authorization', 'Bearer ' || t, 'Accept', 'application/vnd.github+json',
      'Content-Type', 'application/json', 'User-Agent', 'sea-data'),
    timeout_milliseconds := 15000) into r;
  return r;
end $$;
-- 게임(누구나·회원)에서는 부를 수 없게
revoke all on function public.sea_ping() from public, anon, authenticated;

select cron.schedule('sea-ping', '17 * * * *', 'select public.sea_ping()');

-- 바로 한 번 보내 보기
select 'V. 바다 신호' as 이름, public.sea_ping() as 신호번호,
  (select count(*) from cron.job where jobname = 'sea-ping') as 예약;

-- 결과 보기(따로 실행): 200대면 성공, 401 토큰 틀림·만료, 403·404 토큰 권한·저장소 확인
--   select id, status_code, error_msg, created from net._http_response order by id desc limit 5;
-- 멈추기: select cron.unschedule('sea-ping');
