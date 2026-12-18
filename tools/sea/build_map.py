# 로컬다이버 전국 지도 모양 korea.json 만들기 (V77). 풀장가이드 pools.html 안의 지도 자료를 좌표 그대로 선 그림으로 줄임
# 실행: 저장소 맨 위에서  python3 tools/sea/build_map.py
import json
R=''
# 지도 모양: 풀장가이드(pools.html)와 같은 자료를 좌표 그대로 선 그림으로
s=open(R+'pools.html',encoding='utf-8').read();i=s.index('const [geo,pools]=')+len('const [geo,pools]=')
g=json.JSONDecoder().raw_decode(s[i:])[0][0]
F=lambda v:('%.2f'%v).rstrip('0').rstrip('.').replace('-0.','-.') if v else '0'
out=[]
for f in g['features']:
    c=f['geometry']['coordinates'];d=''
    for poly in ([c] if f['geometry']['type']=='Polygon' else c):
        for ring in poly:
            px=py=None
            for lon,lat in ring:
                x=round((lon-127.7)*81,2);y=round((38.8-lat)*100,2)
                d+=('M%s %s'%(F(x),F(y))) if px is None else 'l%s %s'%(F(round(x-px,2)),F(round(y-py,2)))
                px,py=x,y
            d+='z'
    out.append([f['properties']['name'],d])
json.dump({'src':'통계청 SGIS(공공누리 제1유형) · vuski/admdongkor(CC BY 4.0)','land':out},open(R+'korea.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
