#!/usr/bin/env python3
"""새 헤어(2026-12-16) 만들기: 받은 zip → char2/hair/성별/스타일/방향/색/face_behind·face_front.webp

  python3 -I 로는 Pillow 경로를 못 찾으면 PYTHONPATH 로 지정해 실행
  python3 tools/build_hair.py <압축 푼 폴더>/char2/hair_new char2/hair

원본: 원본보관/캐릭터_기준/WHALES_헤어12종_채색_V01.zip (512칸 기준 실제 크기). 하는 일:
  1) 그림 칸 절반 크기로 줄임. 게임은 머리를 0.305배(칸 220×320)로 그리므로 절반이어도 1.6배 여유가 있음
  2) 선 옆에 뚫린 1~2px 구멍 메움 (피부·바탕이 점선처럼 비침)
  3) 옆모습에 같이 딸려 온 눈동자 조각 지움 (눈은 두상 그림에 있음)
  4) 트윈테일 옆모습: 칸 밖으로 잘려 얇아진 바깥 외곽선을 다른 선 굵기(약 9px)로 되살림
"""
import sys, os, glob, warnings
from concurrent.futures import ProcessPoolExecutor
warnings.filterwarnings('ignore', category=DeprecationWarning)
from collections import deque
import numpy as np
from PIL import Image, ImageFilter

def holes(im):
    A = im.getchannel('A'); a = np.array(A)
    cl = np.array(A.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)))
    m = cl > a.astype(int) + 8
    if not m.any(): return im
    p = np.array(im).astype(float); w = p[..., 3:] / 255; pm = p[..., :3] * w
    s = np.zeros_like(pm); n = np.zeros_like(w)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            s += np.roll(pm, (dy, dx), (0, 1)); n += np.roll(w, (dy, dx), (0, 1))
    p[..., :3][m] = (s / np.maximum(n, 1e-6))[m]; p[..., 3][m] = cl[m]
    return Image.fromarray(p.round().clip(0, 255).astype('uint8'), 'RGBA')

def eye(im, right, tt=False):
    """옆모습의 떨어진 무채색(검정·흰색) 작은 조각 = 눈동자 조각"""
    p = np.array(im)
    if tt: p[289:318, slice(328, 352) if right else slice(162, 184), 3] = 0  # 트윈테일은 눈동자가 앞머리 외곽선(y 288까지)에 붙어 있어 자리로 지움
    m = p[..., 3] > 100; seen = np.zeros_like(m); H, W = m.shape; cut = 0
    for y, x in zip(*np.where(m[225:345, 100:412])):
        y += 225; x += 100
        if seen[y, x]: continue
        q = deque([(y, x)]); seen[y, x] = True; c = []
        while q:
            cy, cx = q.popleft(); c.append((cy, cx))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not seen[ny, nx]: seen[ny, nx] = True; q.append((ny, nx))
        if len(c) > 2500: continue
        ys, xs = zip(*c); cxm = sum(xs) / len(xs)
        if not ((280 < cxm < 412) if right else (100 < cxm < 232)): continue
        for a, b in c:  # 흐린 가장자리까지 지우되, 머리 쪽 진한 칸은 그대로
            p[a, b, 3] = 0
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    if p[a + dy, b + dx, 3] <= 100: p[a + dy, b + dx, 3] = 0
        cut += len(c)
    return Image.fromarray(p, 'RGBA'), cut

def tail(im, right, T=9):
    p = np.array(im)
    if right: p = p[:, ::-1].copy()
    m = p[..., 3] > 128; edge = np.where(m.any(0))[0][-1]; add = np.zeros(p.shape[0])
    for y in range(p.shape[0]):
        xs = np.where(m[y])[0]
        if len(xs) and edge - xs[-1] <= 3:
            t = 0
            while t < T and p[y, xs[-1] - t, :3].max() < 70: t += 1
            add[y] = T - t
    k = np.hanning(17); k /= k.sum(); add = np.convolve(add, k, 'same')
    for y in np.where(add > .15)[0]:
        xs = np.where(m[y])[0]
        if not len(xs): continue
        x0 = xs[-1] + 1; n = int(add[y]); p[y, x0 - 1, 3] = 255
        p[y, x0:x0 + n] = (0, 0, 0, 255); p[y, x0 + n] = (0, 0, 0, round(255 * (add[y] - n)))
    if right: p = p[:, ::-1]
    return Image.fromarray(p.copy(), 'RGBA')

def half(im):
    p = np.array(im).astype(np.float32); a = p[..., 3:] / 255; W, H = im.width // 2, im.height // 2
    f = lambda c: np.array(Image.fromarray(c, 'F').resize((W, H), Image.LANCZOS))
    A = f(a[..., 0]).clip(0, 1); o = np.zeros((H, W, 4), 'float32')
    for i in range(3): o[..., i] = f(p[..., i] * a[..., 0]) / np.maximum(A, 1e-3)
    o[..., 3] = A * 255; return Image.fromarray(o.round().clip(0, 255).astype('uint8'), 'RGBA')

def one(a):
    p, src, dst = a
    g, st, d, c, f = os.path.relpath(p, src).split(os.sep); im = Image.open(p).convert('RGBA'); cut = 0
    if im.getchannel('A').getbbox():
        if d in ('left', 'right') and f == 'face_front.webp': im, cut = eye(im, d == 'right', st == 'twin_tails')  # 구멍 메우기보다 먼저 (메우면 앞머리와 붙음)
        im = holes(im)
        if d in ('left', 'right') and st == 'twin_tails': im = tail(im, d == 'right')
    o = os.path.join(dst, g, st, d, c, f); os.makedirs(os.path.dirname(o), exist_ok=True)
    half(im).save(o, 'WEBP', quality=92, alpha_quality=100, method=6)
    return os.path.getsize(o), (g, st, d, cut) if c == '09' and cut else None

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    with ProcessPoolExecutor() as ex:
        R = list(ex.map(one, [(p, src, dst) for p in sorted(glob.glob(src + '/*/*/*/*/*.webp'))], chunksize=8))
    for _, e in R:
        if e: print('눈 조각 지움', *e)
    print(len(R), '장 · 합계 %.1f MB' % (sum(r[0] for r in R) / 1e6))
