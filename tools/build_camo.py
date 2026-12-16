"""카모 슈트 V08·레드 카모 V02 → 게임 슈트 재질 char2/suit/camo_*·redcamo_* (2026-12-17)
원본: 원본보관/캐릭터_슈트/WHALES_Suits_Camo_V08_RedCamo_V02.zip (Camo_V08·RedCamo_V02 각 24동작 SVG, 색·무늬·로고·손발목 줄이 그림에 들어 있음)
1) SVG를 크롬으로 원래 크기 그대로 투명 PNG로 그린다 (그림 폴더/<동작>.png)
     chrome --headless=new --force-device-scale-factor=1 --default-background-color=00000000 --window-size=<폭>,<높이> --screenshot=<동작>.png file://<동작>.svg
2) 기본 슈트 V13의 Original_Mask.png(슈트 모양)만 남겨 게임 칸으로 옮긴다. 칸 좌표는 기본 슈트와 같은 tools/char2_suitalign.json
사용: PYTHONPATH=<Pillow·numpy> python3 tools/build_camo.py <PNG 폴더> <WHALES_Basic_Suit_Final_V13 폴더> <camo|redcamo> [내보낼 폴더]
"""
import sys, os, json
import numpy as np
from PIL import Image

P, V, MAT = sys.argv[1:4]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUIT = os.path.join(ROOT, 'char2', 'suit')
OUT = sys.argv[4] if len(sys.argv) > 4 else SUIT
A = json.load(open(os.path.join(ROOT, 'tools', 'char2_suitalign.json')))


def to_cell(layer, a, size):
    """build_basic_suit.py 와 같은 방법 (알파를 곱한 채 LANCZOS)"""
    w, h = round(layer.width * a['s']), round(layer.height * a['s'])
    arr = np.array(layer.convert('RGBA')).astype(float)
    al = arr[:, :, 3] / 255
    ch = [Image.fromarray(np.uint8(np.clip(arr[:, :, i] * (al if i < 3 else 1), 0, 255))).resize((w, h), Image.LANCZOS) for i in range(4)]
    c = np.dstack([np.array(x).astype(float) for x in ch])
    rgb = np.where(c[:, :, 3:] > 0, c[:, :, :3] / np.maximum(c[:, :, 3:], 1e-6) * 255, 0)
    small = Image.fromarray(np.uint8(np.clip(np.dstack([rgb, c[:, :, 3]]), 0, 255)), 'RGBA')
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    canvas.paste(small, (a['x'], a['y']))
    return canvas.transpose(Image.FLIP_LEFT_RIGHT) if a['mirror'] else canvas


n = 0
for pose, a in sorted(A.items()):
    k = a['frame']
    size = Image.open(os.path.join(SUIT, f'basic_{k}.webp')).size
    im = np.array(Image.open(os.path.join(P, pose + '.png')).convert('RGBA'))
    mask = np.array(Image.open(os.path.join(V, pose, 'Original_Mask.png')).convert('L'))
    assert im.shape[:2] == mask.shape, (pose, im.shape, mask.shape)
    im[:, :, 3] = np.minimum(im[:, :, 3], mask)
    to_cell(Image.fromarray(im, 'RGBA'), a, size).save(os.path.join(OUT, f'{MAT}_{k}.webp'), 'WEBP', quality=90, alpha_quality=100, method=6)
    n += 1
print(MAT, n)
