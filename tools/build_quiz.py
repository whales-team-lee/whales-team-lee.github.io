# -*- coding: utf-8 -*-
"""OX 퀴즈 만들기 (2026-12-23). 저장소 맨 위에서: python3 -I tools/build_quiz.py
원본(정답 있음) 원본보관/퀴즈/quiz_full.json → ① 사이트용 quiz.json (정답 칸을 비움 null)
② 원본보관/퀴즈/quiz_answers.sql (서버 표 quiz_key에 정답 넣기, 공개 저장소에 올리지 않음 — Supabase SQL Editor에서 실행)
문제를 고칠 때는 quiz_full.json을 고친 뒤 이것을 다시 돌리고, 두 파일을 모두 반영(quiz.json 주소 번호 ?v= 올리기, SQL 실행)."""
import json
F='원본보관/퀴즈/quiz_full.json'
q=json.load(open(F,encoding='utf-8'))
pub={k:[[r[0],r[1],None,*r[3:]] for r in v] for k,v in q.items()}
open('quiz.json','w',encoding='utf-8').write(json.dumps(pub,ensure_ascii=False,separators=(',',':')))
rows=[(r[0],bool(r[2])) for v in q.values() for r in v]
assert all(isinstance(r[2],bool) for v in q.values() for r in v),'원본에 정답이 빠진 문제가 있음'
sql="-- OX 퀴즈 정답 (tools/build_quiz.py가 만듦, 공개 저장소에 올리지 않음). Supabase SQL Editor에서 실행. 먼저 docs/supabase_econ.sql\n"
sql+="insert into public.quiz_key(id, a) values\n"+",\n".join("('%s', %s)"%(i.replace("'","''"),'true' if a else 'false') for i,a in rows)+"\non conflict (id) do update set a = excluded.a;\n"
sql+="delete from public.quiz_key where id not in (%s);\n"%",".join("'%s'"%i.replace("'","''") for i,_ in rows)
open('원본보관/퀴즈/quiz_answers.sql','w',encoding='utf-8').write(sql)
print(len(rows),'문항')
