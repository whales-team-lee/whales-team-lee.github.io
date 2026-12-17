-- 회원 진행 기록 (2026-12-17). Supabase → SQL Editor에서 한 번 실행한다. 다시 실행해도 기록은 지워지지 않는다.
-- 회원 1명 = 1줄. data에 게임 기록(닉네임·캐릭터·XP·진주·훈련기록·퍼즐·로그북 등)을 통째로 담는다.
create table if not exists public.player_saves (
  user_id    uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  data       jsonb not null,
  rev        integer not null default 1,          -- 저장할 때마다 1씩 오름 (다른 기기에서 저장한 것을 알아채는 번호)
  updated_at timestamptz not null default now(),
  constraint player_saves_object check (jsonb_typeof(data) = 'object'),
  constraint player_saves_size   check (octet_length(data::text) < 1000000)
);

alter table public.player_saves enable row level security;

-- 로그인한 본인의 줄만 읽기·만들기·고치기. 지우기는 회원 탈퇴 때 자동(on delete cascade)
drop policy if exists "own select" on public.player_saves;
drop policy if exists "own insert" on public.player_saves;
drop policy if exists "own update" on public.player_saves;
create policy "own select" on public.player_saves for select to authenticated using ((select auth.uid()) = user_id);
create policy "own insert" on public.player_saves for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "own update" on public.player_saves for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

revoke all on public.player_saves from anon, authenticated;
grant select, insert, update on public.player_saves to authenticated;

-- 저장 시각은 서버 시계로
create or replace function public.player_saves_touch() returns trigger language plpgsql set search_path = '' as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists player_saves_touch on public.player_saves;
create trigger player_saves_touch before insert or update on public.player_saves for each row execute function public.player_saves_touch();

-- 회원 탈퇴 (2026-12-17). 로그인한 본인의 계정만 지운다. 기록(player_saves)은 on delete cascade로 함께 지워진다.
create or replace function public.delete_me() returns void language sql security definer set search_path = '' as $$
  delete from auth.users where id = (select auth.uid());
$$;
revoke all on function public.delete_me() from public, anon;
grant execute on function public.delete_me() to authenticated;
