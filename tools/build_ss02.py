#!/usr/bin/env python3
"""SS02 메탈릭 스프링슈트 (2026-12-23 사용자): 받은 압축에서 게임 그림 char2/ss02/<색>/<칸>.webp 를 만든다.
  실행(저장소 맨 위에서, Pillow가 든 파이썬):  python3 -I tools/build_ss02.py <WHALES_SS02_GlideSkin_V07.zip>
  원본: 원본보관/캐릭터_슈트/WHALES_SS02_GlideSkin_V07.zip
  - 쓰는 그림 = <색>/Original/Suit/PNG/<동작>.png (기준몸 원래 판 크기, 게임 맨몸 char2/tank/body 와 같은 크기 — 크기가 다르면 멈춤)
  - 그리는 법: 맨몸(피부색 입힘) 위에 이 그림을 그대로 얹음 (index.html SS2, mat 'tank'와 같은 길)
  - 색 이름은 소문자 rd·bl·pu·gd (서버 map_look이 소문자만 넘김)
  2026-12-23 컬러 스프링슈트 SS01도 같은 도구:  python3 -I tools/build_ss02.py <WHALES_SS01_Final.zip> SS01  → char2/ss01/<wh·pu·bk·ye·pk·mt>/
"""
import io, os, re, sys, zipfile
from PIL import Image

ZIP = sys.argv[1]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINE = sys.argv[2] if len(sys.argv) > 2 else 'SS02'
assert LINE in ('SS01', 'SS02'), LINE
OUT = os.path.join(REPO, 'char2', LINE.lower())
COLORS = ['WH', 'PU', 'BK', 'YE', 'PK', 'MT'] if LINE == 'SS01' else ['RD', 'BL', 'PU', 'GD']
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
        for c in COLORS:
            d = os.path.join(OUT, c.lower())
            os.makedirs(d, exist_ok=True)
            for k in KEYS:
                g = c2k(k)
                im = Image.open(io.BytesIO(z.read(f'{top}/{LINE}-{c}/Original/Suit/PNG/{k}.png'))).convert('RGBA')
                body = Image.open(os.path.join(REPO, 'char2', 'tank', 'body', g + '.webp'))
                assert im.size == body.size, (c, k, im.size, body.size)
                im.save(os.path.join(d, g + '.webp'), 'WEBP', quality=90, alpha_quality=100, method=6)
    n = sum(len(f) for _, _, f in os.walk(OUT))
    sz = sum(os.path.getsize(os.path.join(r, x)) for r, _, f in os.walk(OUT) for x in f)
    print('ok', OUT, n, 'files', round(sz / 1024), 'KB')


main()
