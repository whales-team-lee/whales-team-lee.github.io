"""강아지 정면·뒷모습 걷기 4장의 좌우 자리를 머리 기준으로 맞춤 (2026-12-25, 걸을 때 몸 전체가 떨리던 것).
칸 안에서 통째로 옆으로 옮기기만 하므로 화질은 그대로. 다시 돌려도 결과가 같음. 사용: python3 tools/align_pets.py (저장소 맨 위, Pillow·numpy)"""
from PIL import Image
import numpy as np
S = 150
for name in ('dog_white', 'dog_yellow', 'dog_baduki'):
    p = f'pets/{name}.png'; im = Image.open(p); assert im.mode == 'RGBA', im.mode
    a = np.array(im); a[a[..., 3] == 0] = 0; log = []
    for r in (0, 3):
        cell = [a[r*S:(r+1)*S, c*S:(c+1)*S].copy() for c in range(4)]
        def head(q):                                    # 머리 부분만 (발은 장마다 다름)
            w = q.astype(float); w[..., :3] *= w[..., 3:] / 255; return w[30:92]
        ref = head(cell[1]); sh = []
        for q in cell:
            h = head(q); sh.append(min(range(-10, 11), key=lambda d: np.abs(np.roll(h, d, 1) - ref).mean()))
        xs = np.where(ref[..., 3].max(0) > 60)[0]; base = round(74.5 - (xs.min() + xs.max()) / 2)   # 머리를 칸 가운데로
        for c, q in enumerate(cell):
            d = sh[c] + base; xx = np.where(q[..., 3].max(0) > 0)[0]
            assert xx.min() + d >= 0 and xx.max() + d < S
            a[r*S:(r+1)*S, c*S:(c+1)*S] = np.roll(q, d, 1)
        log.append([s + base for s in sh])
    Image.fromarray(a, 'RGBA').save(p); print(name, log)
