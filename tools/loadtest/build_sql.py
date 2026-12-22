# -*- coding: utf-8 -*-
"""시험용 Supabase 프로젝트에 넣을 문장 하나로 합치기 → tools/loadtest/setup.sql (저장소 맨 위에서 실행)
맨 앞 검사가 진짜 회원이 있는 서버에서는 아무것도 하지 않고 멈추게 한다 (편집기가 한 번에 묶어 실행하므로 모두 취소됨)."""
G = """begin;
do $guard$ begin
  if exists (select 1 from auth.users where email is null or email not like '%@lt.invalid') then
    raise exception '여기는 시험용 서버가 아닙니다 (진짜 회원이 있음). 아무것도 바꾸지 않았습니다.';
  end if;
end $guard$;
"""
P = ['docs/supabase.sql', 'docs/supabase_chat.sql', 'docs/supabase_map.sql', 'docs/supabase_trash.sql', 'docs/supabase_bt.sql', 'docs/supabase_boat.sql', 'tools/loadtest/lt.sql']
T = [open(p, encoding='utf-8').read().rstrip() for p in P]
i = T[-1].index("select (select count(*)")
out = G + '\n\n'.join(T[:-1] + [T[-1][:i]]) + 'commit;\n' + T[-1][i:] + '\n'
open('tools/loadtest/setup.sql', 'w', encoding='utf-8').write(out)
print(len(out), '글자')
