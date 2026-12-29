#!/usr/bin/env python3
"""긴 머리 앞모습의 뒷머리(face_behind) 아래쪽 끝을 머리카락 모양으로 (2026-12-29 대표 승인).

  python3 -I tools/fix_hair_ends.py <고치기 전 char2/hair> <나올 char2/hair>

팔을 든 동작(인사·오케이·브이·하트)에서 반듯하게 잘린 뒷머리 끝이 보이던 것. 긴 생머리·반묶음·롱 웨이브의 front/색/face_behind.webp 33장만.
그늘색 한 가지로 칠해진 뒷머리의 맨 아래만 뾰족한 가닥으로 바꾸고 다른 곳과 같은 굵기의 외곽선을 두른다. 길이(가장 긴 가닥 끝), 앞쪽 가닥, 얼굴 쪽은 그대로.
**한 번 고친 그림에 다시 돌리지 말 것** (V214의 그림에서 만들었음). 원본 보관 zip은 고치지 않으므로 tools/build_hair.py로 다시 만들었으면 이것도 이어서 돌린다."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Q = 8      # 크게 그려 줄이는 배율
W = 3.4    # 외곽선 굵기 (절반 크기 그림의 px)
REF = '08'   # 핑크: 그늘색이 가닥 색·검은 선과 가장 잘 나뉨. 열한 색의 모양이 같아 여기서 잰 자리를 모두에 씀
# 스타일: [(칠 안의 한 점 x, y, 옛 반듯한 테두리의 왼쪽, 오른쪽, 칠의 맨 아래 y, 가닥 폭, 골 깊이), …] 가운데와 양옆
ST = {'long_straight': [(128, 280, 93, 162, 285, 17, 14), (68, 281, 54, 84, 283, 16, 10), (187, 281, 171, 200, 283, 16, 10)],
      'half_up': [(128, 278, 98, 158, 281, 16, 13), (70, 277, 61, 82, 279, 30, 7), (186, 277, 175, 196, 279, 30, 7)],
      'long_wavy': [(128, 270, 90, 164, 273, 18, 12)]}   # 롱 웨이브 양옆의 작은 틈(폭 8px)은 그대로


def flood(f, x, y):
    y = next((v for v in range(y, y - 12, -1) if f[v, x]), None)
    if y is None: return None
    m = np.zeros_like(f); q = [(y, x)]; m[y, x] = True
    while q:
        v, u = q.pop()
        for a, b in ((v + 1, u), (v - 1, u), (v, u + 1), (v, u - 1)):
            if 0 <= a < f.shape[0] and 0 <= b < f.shape[1] and f[a, b] and not m[a, b]: m[a, b] = True; q.append((a, b))
    return m


def regions(im, V):
    """기준 색에서 뒷머리 칠을 찾음"""
    p = np.array(im).astype(int); f = (np.abs(p[..., :3] - p[230, 128, :3]).max(2) < 14) & (p[..., 3] > 200)
    return [(flood(f, v[0], v[1]), *v[2:]) for v in V]


def edge(a, b, y, wide, deep):
    """가닥 끝을 잇는 선. 양 끝은 앞 가닥 밑으로 들어가게 골 없이 끝나고, 가닥 끝은 바깥으로 살짝 휨"""
    n = max(2, round((b - a) / wide)); w = (b - a) / n; P = []; V = []; h = lambda i: y - (3 if i in (0, n) else deep * (1 if i % 2 else .82))
    for i in range(n):
        x0, x1 = a + i * w, a + (i + 1) * w; m = (x0 + x1) / 2; side = 0 if abs(m - 127.5) < 2 else -1 if m < 127.5 else 1
        tx, ty = m + side * w * .15, y - (0 if min(i, n - 1 - i) % 2 == ((n - 1) // 2) % 2 else 3.5)
        for p, c, q in (((x0, h(i)), (x0 + w * .08, ty - deep * .25), (tx, ty)), ((tx, ty), (x1 - w * .08, ty - deep * .25), (x1, h(i + 1)))):
            for t in np.linspace(0, 1, 24): P.append(tuple((1 - t) ** 2 * p[k] + 2 * t * (1 - t) * c[k] + t * t * q[k] for k in (0, 1)))
        if i: V.append((x0, h(i)))
    return P, V


def fix(im, R):
    p = np.array(im).astype(float); H, X = p.shape[:2]; seed = p[230, 128, :3].copy(); Y, XX = np.mgrid[0:H, 0:X]
    for m, a, b, y, wide, deep in R:
        P, V = edge(a - 3, b + 4, y + 2.5, wide, deep); top = y - deep - 12; pts = [(x * Q, v * Q) for x, v in P]
        k = Image.new('L', (X * Q, H * Q), 0); d = ImageDraw.Draw(k); d.polygon([((a - 9) * Q, 0), ((a - 9) * Q, pts[0][1]), *pts, ((b + 10) * Q, pts[-1][1]), ((b + 10) * Q, 0)], fill=255)
        s = Image.new('L', k.size, 0); d = ImageDraw.Draw(s); d.line(pts, fill=255, width=round(W * 2 * Q), joint='curve')
        for x, v in V: d.polygon([((x - 1.6) * Q, v * Q), ((x + 1.6) * Q, v * Q), (x * Q, (v - deep * .8) * Q)], fill=255)   # 골에서 위로 가늘어지는 결
        K = np.array(k.resize((X, H), Image.BOX)) / 255.; L = np.array(s.resize((X, H), Image.BOX)) / 255.
        # 칠 둘레 3칸까지: 앞 가닥의 검은 외곽선(1-t)은 위에 그대로, 그 밑의 뒷머리만 새로 깖
        near = np.array(Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MaxFilter(7))) > 0
        old = (Y > y - 1) & (XX >= a) & (XX <= b)      # 옛 반듯한 테두리 줄
        M = (near | old) & (Y >= top) & (Y <= y + 5) & (XX >= a - 14) & (XX <= b + 14)
        c = p[..., :3]; t = np.clip((c @ seed) / max(1, seed @ seed), 0, 1); off = np.abs(c - t[..., None] * seed).max(2) > 26   # 가닥 색이 섞인 칸은 손대지 않음
        M &= ~off | old; t = np.where(m, 1, t); t = np.where(old, 1, t); lock = (1 - t) * np.where(old, 0, p[..., 3] / 255)
        M &= ~off | old; t = np.where(m, 1, t); t = np.where(old, 1, t); lock = (1 - t) * np.where(old, 0, p[..., 3] / 255)
        # 새 그림 = 검은 외곽선 + 그 밑의 새 뒷머리
        al = lock + (1 - lock) * K; rgb = ((1 - lock) * K * (1 - L))[..., None] * seed / np.maximum(al, 1e-6)[..., None]
        p[..., :3][M] = rgb[M]; p[..., 3][M] = (al * 255)[M]
    return Image.fromarray(p.round().clip(0, 255).astype('uint8'), 'RGBA')


if __name__ == '__main__':
    src, out = sys.argv[1:]
    for st, v in ST.items():
        print(st); R = regions(Image.open(f'{src}/female/{st}/front/{REF}/face_behind.webp').convert('RGBA'), v)
        for n in sorted(os.listdir(f'{src}/female/{st}/front')):
            f = f'female/{st}/front/{n}/face_behind.webp'; im = fix(Image.open(f'{src}/{f}').convert('RGBA'), R)
            os.makedirs(os.path.dirname(f'{out}/{f}'), exist_ok=True); im.save(f'{out}/{f}', 'WEBP', quality=90, alpha_quality=100, method=6)
