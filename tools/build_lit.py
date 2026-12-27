"""밤에 켜지는 창 그림 (2026-12-27): m13/occ 건물 그림에서 유리와 열린 문 안쪽만 골라 m13/lit/*.webp를 만듦.
잎·꽃·문짝·난간·간판·우편함·창틀·검은 테두리는 빼서, 불빛이 앞에 있는 물건을 덮지 않게 함. weather.js의 LIT 표(자리·크기)도 이 도구가 찍어 줌.
건물 그림을 바꾸면 아래 PANE의 자리(건물 그림의 원본 점)를 고치고 다시 실행: python3 tools/build_lit.py [확인 그림 폴더]"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WARM = (255, 214, 130)
K = 0.5          # 원본 그림(맵 좌표의 2배)에서 줄이는 비율
# [종류, 꼭짓점…]  glass 밝은 유리 · dark 어두운 유리 · board 흰 판 · room 안쪽이 보이는 창 · door 열린 문 · dim 어두운 입구 전체 · shop 차양 아래
PANE = {
    'placed-classroom': [['room', 608, 624, 1176, 344, 1176, 530, 608, 810], ['door', 246, 526, 380, 592, 374, 596, 307, 624, 307, 722, 246, 694]],
    'placed-shop_gear': [['glass', 326, 290, 786, 516, 786, 716, 326, 488], ['glass', 984, 470, 1168, 382, 1168, 448, 984, 540],
                         ['room', 74, 690, 186, 742, 186, 902, 74, 858], ['room', 382, 850, 524, 908, 524, 1076, 382, 1006], ['door', 236, 780, 360, 838, 357, 850, 296, 880, 296, 990, 236, 966]],
    'placed-arcade': [['dark', 766, 580, 856, 536, 856, 716, 766, 760], ['dark', 880, 510, 950, 470, 950, 650, 880, 680], ['dark', 944, 500, 1020, 464, 1020, 646, 944, 684], ['dark', 1044, 450, 1118, 410, 1118, 590, 1044, 622],
                      ['dark', 778, 900, 870, 866, 870, 1010, 778, 1044], ['dark', 870, 806, 944, 772, 944, 930, 870, 966], ['dark', 966, 800, 1036, 768, 1036, 934, 966, 960], ['dark', 1036, 736, 1106, 700, 1106, 860, 1036, 890],
                      ['dark', 210, 736, 324, 788, 324, 864, 210, 808], ['dim', 373, 822, 441, 852, 441, 958, 373, 926], ['dark', 441, 852, 514, 886, 514, 986, 441, 954], ['dark', 546, 870, 676, 850, 676, 1040, 546, 990]],
    'placed-groupbuy': [['dark', 314, 556, 480, 634, 480, 838, 314, 756], ['board', 184, 490, 284, 540, 284, 708, 184, 660], ['board', 510, 654, 612, 700, 612, 868, 510, 820],
                        ['glass', 700, 604, 810, 552, 810, 606, 700, 658], ['glass', 898, 504, 1008, 454, 1008, 508, 898, 560], ['glass', 1096, 404, 1210, 352, 1210, 404, 1096, 460],
                        ['glass', 610, 364, 696, 312, 784, 400, 694, 446], ['glass', 916, 208, 1006, 158, 1092, 246, 1002, 292], ['glass', 350, 274, 436, 228, 526, 230, 440, 276], ['glass', 660, 122, 744, 76, 834, 78, 746, 122]],
    'placed-aquavilla': [['glass', 898, 496, 1190, 352, 1190, 550, 898, 690], ['glass', 80, 726, 208, 786, 208, 896, 80, 840], ['glass', 232, 800, 362, 862, 362, 970, 232, 918], ['glass', 594, 980, 736, 1046, 736, 1160, 594, 1102],
                         ['door', 442, 922, 520, 958, 520, 1106, 442, 1092], ['glass', 896, 990, 1010, 990, 1010, 1140, 896, 1140], ['glass', 1126, 876, 1240, 876, 1240, 1024, 1126, 1024], ['glass', 1356, 762, 1470, 762, 1470, 908, 1356, 908]],
    'placed-information_kiosk': [['glass', 84, 236, 230, 306, 230, 404, 84, 334], ['room', 340, 320, 394, 293, 394, 288, 499, 238, 518, 230, 518, 324, 340, 414]],
    'burger-container': [['shop', 50, 226, 410, 330, 410, 440, 50, 276]],
    'coffee-container': [['shop', 50, 226, 410, 330, 410, 440, 50, 276]],
}


def grow(m, n):
    return np.array(Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MaxFilter(n * 2 + 1))) > 127


def holes(m):
    """바깥과 이어지지 않은 빈 곳(꽃잎 속 흰색·노란색)을 채움"""
    im = Image.fromarray((np.pad(m, 1) * 255).astype('uint8')).copy()
    ImageDraw.floodfill(im, (0, 0), 128)
    return (np.array(im) != 128)[1:-1, 1:-1]


def light(a, kind):
    if kind == 'dim':
        return np.ones(a.shape[:2])
    r, g, b = (a[..., i].astype(int) for i in range(3))
    L = r * .3 + g * .59 + b * .11
    hi, lo = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    line = L < 62                                                     # 검은 테두리
    leaf = ((g > r + 14) & (g > b + 40)) | ((r > g + 70) & (r > 150)) | ((hi - lo > 105) & (r > b) & (kind != 'door'))   # 잎·꽃·우편함
    front = holes(grow(leaf, 2))
    front = front | (grow(front, 5) & (L < 95))                       # 앞 물건의 테두리도 함께 뺌
    if kind == 'glass':
        v = ((b > r + 14) & (L > 118)).astype(float)
    elif kind == 'dark':
        v = ((b > r + 18) & (L < 172) & ~((L < 50) & (b < r + 26))).astype(float)
    elif kind == 'board':
        v = ((L > 205) & (hi - lo < 26)).astype(float)
    elif kind == 'shop':                                              # 차양 아래로 보이는 안쪽 벽(살구색)만
        v = ((r > 215) & (r > b + 18) & (r < b + 60) & (g > b + 6) & (L > 200)).astype(float)
    elif kind == 'door':                                              # 열린 문 안쪽: 하늘색 문짝과 빨간 우편함은 뺌
        v = np.where((b > r + 34) & (L > 118), 0, 1.0)
    else:                                                             # 안쪽이 보이는 창: 진열한 물건·책상은 옅게
        v = np.clip(.3 + L / 230 * .7, .4, 1)
    v = np.where(line, .18 if kind in ('room', 'door') else 0, v)
    if kind in ('glass', 'dark'):                                     # 유리에 비친 흰 줄: 유리에 둘러싸인 밝은 곳만 채움
        v[holes(grow(v > 0, 1)) & (b > r + 2) & (L > (190 if kind == 'glass' else 120)) & ~line] = 1
    v[front] = 0
    return v


def main(out=None):
    O = json.load(open(f'{ROOT}/m13/objects.json', encoding='utf-8'))
    O = O if isinstance(O, list) else O['objects']
    os.makedirs(f'{ROOT}/m13/lit', exist_ok=True)
    table = {}
    for el, panes in PANE.items():
        o = next(o for o in O if o.get('el') == el)
        im = Image.open(f"{ROOT}/{o['src']}").convert('RGBA')
        a = np.array(im)
        m = np.zeros(a.shape[:2])
        for kind, *q in panes:
            p = Image.new('L', im.size)
            ImageDraw.Draw(p).polygon(q, fill=255)
            x0, y0, x1, y1 = p.getbbox()
            s = (slice(max(0, y0 - 40), y1 + 40), slice(max(0, x0 - 40), x1 + 40))
            v = light(a[s], kind)
            v[np.array(p)[s] == 0] = 0
            v[a[s][..., 3] < 200] = 0
            m[s] = np.maximum(m[s], v)
        al = Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MedianFilter(3))
        al = al.resize((round(im.width * K), round(im.height * K)), Image.LANCZOS)
        x0, y0, x1, y1 = al.getbbox()
        al = al.crop((x0, y0, x1, y1))
        r = Image.new('RGBA', al.size, WARM + (0,))
        r.putalpha(al)
        r.save(f'{ROOT}/m13/lit/{el}.webp', lossless=True, exact=True, method=6)
        u = o['w'] / (im.width * K)
        table[el] = [round(v * u, 1) for v in (x0, y0, x1 - x0, y1 - y0)]
        if out:
            n = np.array(im).astype(float)
            n[..., :3] *= np.array([96, 112, 178]) / 255
            n = Image.fromarray(n.astype('uint8'))
            b = Image.new('RGBA', im.size, (38, 62, 50, 255))
            b.alpha_composite(n)
            z = Image.new('RGBA', im.size)
            z.paste(r.resize((round(r.width / K), round(r.height / K)), Image.LANCZOS), (round(x0 / K), round(y0 / K)))
            z.putalpha(z.getchannel('A').point(lambda v: int(v * .78)))
            b.alpha_composite(z)
            b.convert('RGB').save(f'{out}/n_{el}.png')
    print('const LIT=' + json.dumps(table, ensure_ascii=False).replace('"', "'").replace(', ', ',').replace(': ', ':') + ';')
    print(sum(os.path.getsize(f'{ROOT}/m13/lit/{e}.webp') for e in PANE) // 1024, 'KB', f"{sum(v[2] * v[3] for v in table.values()) * 4 / 1e6 * (2 * K) ** 2:.1f}MB")


if __name__ == '__main__':
    main(*sys.argv[1:2])
