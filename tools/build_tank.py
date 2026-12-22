# -*- coding: utf-8 -*-
"""비치 나시 세트(남자 나시 + 보드숏) → char2/tank/ 만들기 (2026-12-22)

받은 원본 zip은 고치지 않고, 이 스크립트가 풀어서 게임 칸 이름으로 옮긴다.
  원본: 원본보관/캐릭터_슈트/WHALES_Mens_Tank_Boardshorts_V05.zip

쓰는 법 (저장소 맨 위에서, Pillow가 든 파이썬):
  python3 -I tools/build_tank.py <zip>

만드는 것
  char2/tank/body/<칸>.webp   맨살 기준몸 24장 (피부색은 게임이 c2Skin으로 입힘)
  char2/tank/tank/<칸>.svg    나시 층 — 게임이 tank_base·tank_shade 색을 바꿔 그림
  char2/tank/shorts/<칸>.svg  보드숏 층 — shorts_base·shorts_shade(fill)·shorts_cord(stroke)
  칸 이름은 게임 C2KEYS(c2k)와 같음: standF_suit, walkF_suit_0, wave_0_suit …
  그림 크기는 지금 캐릭터 몸(char2/body)과 같음 (325×563 등, 2026-12-22 24장 모두 확인)
  색은 index.html TKC (manifest.json의 tank_colors·shorts_colors, 코드는 소문자 — 서버 map_look이 소문자만 넘김)
  겹치는 순서: 기준몸 → 보드숏 → 나시
"""
import os, sys, re, io, zipfile
from PIL import Image

ZIP = sys.argv[1]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, 'char2', 'tank')
KEYS = ['standF', 'standB', 'standS', 'walkF_0', 'walkF_1', 'walkF_2', 'walkF_3', 'walkB_0', 'walkB_1', 'walkB_2', 'walkB_3',
        'walkS_0', 'walkS_1', 'walkS_2', 'walkS_3', 'sitF_squat', 'sitF_cross', 'sitB_squat', 'sitB_cross', 'wave_0', 'wave_1', 'ok', 'vee', 'heart']


def c2k(k):  # 게임 index.html c2k 와 같은 이름
    m = re.match(r'^(walk[FBS])_(\d)$', k)
    if m:
        return m.group(1) + '_suit_' + m.group(2)
    m = re.match(r'^(wave)_(\d)$', k)
    if m:
        return 'wave_' + m.group(2) + '_suit'
    return k + '_suit'


def main():
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        for n in names:
            assert not n.startswith('/') and '..' not in n.split('/'), n
        top = names[0].split('/')[0]
        rd = lambda p: z.read(top + '/' + p)
        for d in ('body', 'tank', 'shorts'):
            os.makedirs(os.path.join(OUT, d), exist_ok=True)
        for k in KEYS:
            g = c2k(k)
            im = Image.open(io.BytesIO(rd('Body/png/' + k + '.png'))).convert('RGBA')
            im.save(os.path.join(OUT, 'body', g + '.webp'), 'WEBP', lossless=True, method=6)
            for src, dst, ids in (('Tank', 'tank', ('tank_base', 'tank_shade')), ('Boardshorts', 'shorts', ('shorts_base', 'shorts_shade', 'shorts_cord'))):
                s = rd(src + '/' + k + '.svg').decode('utf-8')
                for i in ids:
                    assert s.count('id="' + i + '"') <= 1, (k, i)
                s = re.sub(r'>\s+<', '><', s.strip())
                open(os.path.join(OUT, dst, g + '.svg'), 'w', encoding='utf-8').write(s)
    n = sum(len(f) for _, _, f in os.walk(OUT))
    sz = sum(os.path.getsize(os.path.join(r, x)) for r, _, f in os.walk(OUT) for x in f)
    print('ok', OUT, n, 'files', round(sz / 1024), 'KB')


main()
