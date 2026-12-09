"""기본 사이드패널 슈트 V13 → 게임 슈트 재질 char2/suit/basic_* (2026-12-09)
원본: ~/Desktop/프리다이빙리조트-메타버스/원본보관/캐릭터_슈트/WHALES_Basic_Suit_Final_V13.zip (풀어서 폴더를 넘김)
- 바탕 명암: <동작>/Nylon_Shade.png (128 = 기준 밝기) 를 슈트 모양(Original_Mask) 안에만 → basic_<칸>.webp (회색, 나일론 재질과 같은 형식)
- 패널 자리: <동작>/Panel_Visible_Mask.png → basic_<칸>_panel.webp (흰색, 알파 = 패널)
- 로고: <동작>/Logo_Layer.png → basic_<칸>_logo.webp (로고 있는 동작만, 흰색 80%)
  게임은 바탕색·패널색을 각각 나일론 공식(V13 recolor.py 와 같음)으로 입히고 로고를 그대로 얹음
- 칸 좌표는 tools/char2_suitalign.json (글라이드스킨 V19와 그림판·슈트 모양이 24동작 모두 픽셀까지 같음, 2026-12-09 확인)
사용: PYTHONPATH=<Pillow·numpy> python3 tools/build_basic_suit.py <WHALES_Basic_Suit_Final_V13 폴더>
"""
import sys, os, json
import numpy as np
from PIL import Image

V = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'char2', 'suit')
A = json.load(open(os.path.join(ROOT, 'tools', 'char2_suitalign.json')))


def to_cell(layer, a, size):
    """원본 캔버스 → 게임 칸 (알파를 곱한 채 LANCZOS, build_glide_v19.py 와 같은 방법)"""
    W, H = size
    w, h = round(layer.width * a['s']), round(layer.height * a['s'])
    arr = np.array(layer.convert('RGBA')).astype(float)
    al = arr[:, :, 3:] / 255
    ch = [Image.fromarray(np.uint8(np.clip(arr[:, :, i] * (al[:, :, 0] if i < 3 else 1), 0, 255))).resize((w, h), Image.LANCZOS) for i in range(4)]
    c = np.dstack([np.array(x).astype(float) for x in ch])
    a2 = np.maximum(c[:, :, 3], 1e-6)
    rgb = np.where(c[:, :, 3:] > 0, c[:, :, :3] / a2[:, :, None] * 255, 0)
    small = Image.fromarray(np.uint8(np.clip(np.dstack([rgb, c[:, :, 3]]), 0, 255)), 'RGBA')
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    canvas.paste(small, (a['x'], a['y']))
    if a['mirror']:
        canvas = canvas.transpose(Image.FLIP_LEFT_RIGHT)
    return canvas


def save(im, path):
    im.save(path, 'WEBP', lossless=True, quality=100, method=6)


meta = json.load(open(os.path.join(OUT, 'suit.json')))
logos = []
for pose, a in sorted(A.items()):
    k = a['frame']
    size = Image.open(os.path.join(OUT, f'glideskin_{k}.webp')).size
    d = os.path.join(V, pose)
    mask = np.array(Image.open(os.path.join(d, 'Original_Mask.png')).convert('L'))
    shade = np.array(Image.open(os.path.join(d, 'Nylon_Shade.png')).convert('L'))
    panel = np.array(Image.open(os.path.join(d, 'Panel_Visible_Mask.png')).convert('L'))
    sh = np.dstack([shade, shade, shade, mask]).astype('uint8')
    save(to_cell(Image.fromarray(sh, 'RGBA'), a, size), os.path.join(OUT, f'basic_{k}.webp'))
    pn = np.dstack([np.full_like(panel, 255)] * 3 + [np.minimum(panel, mask)]).astype('uint8')
    save(to_cell(Image.fromarray(pn, 'RGBA'), a, size), os.path.join(OUT, f'basic_{k}_panel.webp'))
    lg = Image.open(os.path.join(d, 'Logo_Layer.png')).convert('RGBA')
    lp = os.path.join(OUT, f'basic_{k}_logo.webp')
    if np.array(lg)[:, :, 3].max() > 0:
        save(to_cell(lg, a, size), lp); logos.append(k)
    elif os.path.exists(lp):
        os.remove(lp)
for k in meta:
    meta[k]['blogo'] = 1 if k in logos else 0
json.dump(meta, open(os.path.join(OUT, 'suit.json'), 'w'))
print('기본 슈트', len(A), '로고', len(logos), sorted(logos))
