# 로컬다이버 해수욕장·다이빙 포인트 검색 목록 beach.json 만들기 (2026-12-18)
# 실행: 저장소 맨 위에서  python3 tools/sea/build_beach.py
# 해수욕장 286곳은 해양수산부 공공데이터(beaches_mof.csv), 다이빙 포인트는 아래 PTS에 직접 적음(해수욕장 목록에 없는 곳만)
# 가까운 관측 지점은 sea.html이 열 때 계산함(지점이 바뀌어도 이 파일은 다시 만들 필요 없음)
import csv,json
R=''
PTS=[  # 이름, 위도, 경도 (대략 위치 — 가장 가까운 관측 지점을 고르는 데만 씀)
 ('문섬',33.2275,126.5680),('범섬',33.2190,126.5150),('섶섬',33.2300,126.5960),
 ('사계',33.2280,126.3040),('월령',33.3790,126.2190),('우도',33.5040,126.9530),
 ('호미곶',36.0770,129.5670),('감포',35.8050,129.5050),('청사포',35.1600,129.1920),('지세포',34.8320,128.7130),
]
b=[]
for row in csv.reader(l for l in open(R+'tools/sea/beaches_mof.csv',encoding='utf-8') if not l.startswith('#')):
    if row[0]=='해수욕장명':continue
    b.append([row[0],round(float(row[2]),4),round(float(row[1]),4),0])
for n,la,lo in PTS:b.append([n,la,lo,1])
json.dump({'src':'해양수산부 해수욕장 위치(공공데이터포털, 이용허락범위 제한 없음)','b':b},open(R+'beach.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print(len(b))
