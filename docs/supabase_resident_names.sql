-- 리조트 주민 이름 100개를 이미 쓰는 회원이 있는지 숫자만 셈 (2026-12-27, 읽기만 함 · 아무것도 바꾸지 않음)
-- 회원의 이름이나 번호는 보여 주지 않음. 결과가 한 줄도 없으면 겹침 없음. 영문은 대소문자를 가리지 않음.
-- 이름을 바꾸면 index.html의 RMNM과 함께 고칠 것.
select n as "주민 이름", count(*) as "같은 이름을 쓰는 회원 수"
from unnest(array[
  '두부맘','존버다이버','쭈꾸미','이퀄안됨','bebe','hoon91','퇴근시켜줘','곰탱이','쏘니','뽀글이',
  'jjini02','딥블루88','dive초보','김프다','냥이집사','코막힘','sol22','라면두개','mj1204','수영못함',
  '감자튀김','yeon_e','mellow_d','js0817','물먹는하마','콩이아빠','rlaeo12','핀잃어버림','월급루팡','minmin',
  '치즈냥','k2ho','배고파요','다이빙왕','뚱이','hyunii','5미터가한계','BigFin','soosoo','nemo2',
  'ddubi','Dolphin_K','물개아님','jay_84','귀찮아','숨차요','slowfin','orca7','LUCY','Coco',
  'yjyj99','멍때리기','참치마요','bk_dive','새우깡봉지','후니훈','내일은20m','루루','kkomi','oceanlee',
  '주말만기다려','zzang9','밍키','춥다추워','tntn77','오리발','쫄보다이버','nana0305','해장국','sunny77',
  'bluecat3','뭐먹지','peachy','seo_vely','귀먹먹','초코송이','wook2','bubbles','Mia_','dodo',
  '망고빙수','hj_kim','두통이','뚜벅이','rabbit22','deepdeep','동동','lazy_joe','마스크김서림','순두부',
  'qwer1357','아무나','땅콩잼','sooni','tuna_kim','Jayden','모찌','ej0921','통장텅텅','라떼한잔']) as n
join public.player_saves s on lower(s.data->>'wr_prof') ~ ('"nick"\s*:\s*"\s*' || lower(n) || '\s*"')
group by n order by 2 desc, 1;
