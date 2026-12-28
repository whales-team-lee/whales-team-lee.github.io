"""강아지 세 마리 더 (2026-12-27): 있는 시트의 털 색만 바꿔 검둥이·초코(누렁이 시트), 몽실이(흰둥이 시트)를 만듦. 동작·자리·테두리·눈·코·분홍 귀는 그대로라 align_pets.py를 다시 돌릴 필요 없음.
색은 아래 DOGS 한 곳. 사용: python3 tools/recolor_dogs.py (저장소 맨 위, Pillow·numpy)"""
import numpy as np
from PIL import Image, ImageFilter
# 이름: [바탕 시트, 짙은 털 색, 옅은 털 색(배·발·주둥이)]
DOGS = {'dog_black': ['dog_yellow', (74, 72, 82), (233, 205, 168)], 'dog_choco': ['dog_yellow', (142, 92, 62), (238, 214, 182)], 'dog_gray': ['dog_white', (158, 167, 180), (158, 167, 180)]}
soft = lambda m, r=.9: np.array(Image.fromarray((np.asarray(m, float) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(r))) / 255   # 색 경계의 얼룩을 없앰
step = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
for name, (src, deep, pale) in DOGS.items():
    im = Image.open(f'pets/{src}.png').convert('RGBA'); a = np.array(im).astype(float); c = a[..., :3]
    hi, lo = c.max(-1), c.min(-1); sat = np.where(hi > 0, (hi - lo) / np.maximum(hi, 1), 0)
    pink = soft(np.array(Image.fromarray(((c[..., 0] - c[..., 1] > 34) & (c[..., 2] > c[..., 1] - 8) & (hi > 110)).astype('uint8') * 255).filter(ImageFilter.MedianFilter(3))) > 127, .6)[..., None]                      # 귀 안쪽·발바닥·혀
    if src == 'dog_yellow':
        d = soft(np.array(Image.fromarray((step(sat, .34, .56) * 255).astype('uint8')).filter(ImageFilter.MedianFilter(5))) / 255)[..., None]; col = np.array(pale) * (1 - d) + np.array(deep) * d; v = hi / np.where(d[..., 0] > .5, 246, 252)
        new = col * np.clip(v, 0, 1.04)[..., None]
        eye = (hi < 60)[..., None]; new = np.where(eye, c, new)
    else:
        L = (c @ [.3, .59, .11]) / 250; new = np.array(deep) * np.clip(L, 0, 1.02)[..., None] ** 1.15
        new = np.where((hi < 60)[..., None], c, new)
    a[..., :3] = c * pink + np.clip(new, 0, 255) * (1 - pink); a[a[..., 3] == 0] = 0
    Image.fromarray(a.round().astype('uint8'), 'RGBA').save(f'pets/{name}.webp', lossless=True, method=6); print(name)
