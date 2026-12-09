"""글라이드스킨 V19(로고) → 게임 슈트 재질 char2/suit (2026-12-09)
원본: ~/Desktop/프리다이빙리조트-메타버스/원본보관/캐릭터_슈트/WHALES_GlideSkin_Male_All_V19.zip (풀어서 폴더를 넘김)
- 재질: frames/<동작>/Suit.png (V01 원본과 같은 캔버스·마스크) → 게임 칸 좌표로 옮김 → char2/suit/glideskin_<칸>.webp
- 로고: logos/Front.png·Back.png 를 manifest.json 위치에 놓고 Visibility.png 로 가린 뒤 같은 변환
        → char2/suit/glideskin_<칸>_logo.webp (로고 있는 동작만). 게임은 슈트 색을 입힌 뒤 그 위에 그대로 얹음(색 안 바꿈)
- 칸 좌표(배율·위치·반전)는 tools/char2_suitalign.json (2026-12-08 새 캐릭터 만들 때 맞춘 값)
- med(밝기 중앙값)는 char2/suit/suit.json 에 다시 적음 (게임이 색을 입힐 때 씀)
사용: PYTHONPATH=<Pillow·numpy> python3 tools/build_glide_v19.py <WHALES_GlideSkin_Male_All_V19 폴더>
"""
import sys, os, json
import numpy as np
from PIL import Image

V = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'char2', 'suit')
A = json.load(open(os.path.join(ROOT, 'tools', 'char2_suitalign.json')))
M = json.load(open(os.path.join(V, 'manifest.json')))
LUMA = np.array([0.2126, 0.7152, 0.0722])   # V01 materials.json glideskin recolor lumaWeights


def to_cell(layer, a, size):
    """원본 캔버스 그림 → 게임 칸 (알파를 곱한 채 LANCZOS 로 줄여 테두리 색이 번지지 않게, V01 때와 같은 방법)"""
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


def logo_layer(pose):
    """V19 code/compose_logo.py 와 같은 계산 (공유 로고 PNG, 위치·가림만 동작마다)"""
    p = M['frames'][pose]
    layer = Image.new('RGBA', tuple(p['canvas_px']))
    if p['logo'] is None:
        return None
    stamp = Image.open(os.path.join(V, M['assets'][p['logo']]['png'])).convert('RGBA')
    size = tuple(p['size_native_px'])
    if size != stamp.size:
        a = stamp.getchannel('A').resize(size, Image.BILINEAR)
        stamp = Image.new('RGBA', size, (255, 255, 255, 0)); stamp.putalpha(a)
    x, y = p['position_px']; w, h = size
    mask = Image.open(os.path.join(V, p['visibility_mask'])).convert('L').crop((x, y, x + w, y + h))
    a = np.rint(np.asarray(stamp.getchannel('A'), dtype=float) * np.asarray(mask, dtype=float) / 255).astype('uint8')
    if a.max() == 0:
        return None          # 하트처럼 완전히 가려진 동작
    stamp = Image.new('RGBA', size, (255, 255, 255, 0)); stamp.putalpha(Image.fromarray(a))
    layer.paste(stamp, (x, y))
    return layer


def save(im, path):
    im.save(path, 'WEBP', lossless=True, quality=100, method=6)


meta = json.load(open(os.path.join(OUT, 'suit.json')))
logos = []
for pose, a in sorted(A.items()):
    k = a['frame']
    old = Image.open(os.path.join(OUT, f'glideskin_{k}.webp'))
    src = Image.open(os.path.join(V, 'frames', pose, 'Suit.png')).convert('RGBA')
    mk = np.array(Image.open(os.path.join(V, 'frames', pose, 'Original_Mask.png')).convert('L'))
    lum = np.array(src)[:, :, :3].astype(float) @ LUMA
    meta.setdefault(k, {})['med'] = round(float(np.median(lum[mk > 250])), 3)
    save(to_cell(src, a, old.size), os.path.join(OUT, f'glideskin_{k}.webp'))
    lg = logo_layer(pose)
    lp = os.path.join(OUT, f'glideskin_{k}_logo.webp')
    if lg is not None:
        save(to_cell(lg, a, old.size), lp); logos.append(k)
    elif os.path.exists(lp):
        os.remove(lp)
for k in meta:
    meta[k]['logo'] = 1 if k in logos else 0
json.dump(meta, open(os.path.join(OUT, 'suit.json'), 'w'))
print('재질', len(A), '로고', len(logos), sorted(logos))
