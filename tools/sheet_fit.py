"""자동 정리 도구: 아무 크기로 그린 동작 시트 → 게임 몸과 같은 크기·위치로 맞춘 시트
- 시트 크기·칸 배치는 상관없다. 캐릭터 덩어리를 찾아 프레임으로 나눈다 (칸을 넘은 발도 함께)
- 기준: 지금 게임 몸(hair3/body_suitg.webp)의 같은 동작
  · 크기: 시트 하나에 배율 하나 (첫 프레임의 목~발 높이를 게임과 같게, 브이·하트는 두 칸 평균)
  · 위치: 프레임마다 목(칼라 위쪽 가운데)을 게임 몸의 목에 맞춘다 → 머리가 그대로 붙는다
- 발 높이 차이는 고치지 않고 보고만 한다 (그림 자체의 차이이므로)

사용: python3 -I tools/sheet_fit.py <시트 이미지(png/webp)> <동작> <출력 폴더> [--flip] [--scale 2]
  동작: walk_front walk_left walk_right walk_back sit_front sit_back wave ok jump photo
  --flip : 좌우로 뒤집어 넣기 (오른쪽 보고 걷는 그림을 walk_left에 쓸 때 등)
  --scale: 큰 판 배율 (기본 2 → 칸 440x640)
출력: <동작>_큰판.png (칸 220*배율 x 320*배율, 가로 한 줄)
      <동작>_게임.png (칸 220x320, 가로 한 줄 = 게임 몸 시트 한 줄과 같은 규격)
      <동작>_검수.png (게임 몸을 연한 빨강으로 뒤에 깔고 새 몸을 겹침, 하늘색 줄 = 게임 발 높이)
"""
import sys, os, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suit_kit import load, save, clear_bg, figures, resample, blit

CW, CH = 220, 320
ROW = {'walk_front': 0, 'walk_left': 1, 'walk_right': 2, 'walk_back': 3, 'sit_front': 4, 'sit_back': 5,
       'wave': 6, 'ok': 7, 'jump': 8, 'photo': 9}
REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hair3', 'body_suitg.webp')


def load_any(p, tmp):
    """png는 그대로, 그 밖(webp 등)은 맥 sips로 png로 바꿔 읽는다"""
    if p.lower().endswith('.png'): return load(p)
    q = os.path.join(tmp, 'in_%d.png' % abs(hash(p)))
    subprocess.run(['sips', '-s', 'format', 'png', p, '--out', q], check=True, capture_output=True)
    return load(q)


def crop(W, px, b):
    x0, y0, x1, y1 = b; w = x1 - x0; out = bytearray(w * (y1 - y0) * 4)
    for y in range(y0, y1): out[(y - y0) * w * 4:(y - y0 + 1) * w * 4] = px[(y * W + x0) * 4:(y * W + x1) * 4]
    return w, y1 - y0, out


def anchor(W, H, px, th=128):
    """목(칼라 위쪽) 위치와 발 바닥: 아래 절반의 가로 중앙값 근처 띠에서 가장 위 점 = 목.
    손을 머리 위로 들어도 목 띠 밖이라 목을 잘못 잡지 않는다"""
    xs = []; bot = -1
    for y in range(H):
        r = y * W
        for x in range(W):
            if px[(r + x) * 4 + 3] > th:
                bot = y
                if y > H // 2: xs.append(x)
    if not xs: return None
    xs.sort(); mx = xs[len(xs) // 2]; k = max(4, W * 8 // 100); top = -1
    for y in range(H):
        r = y * W
        if any(px[(r + x) * 4 + 3] > th for x in range(max(0, mx - k), min(W, mx + k + 1))): top = y; break
    # 목 가운데: 목 띠 맨 위 줄에서 칠해진 점들의 가운데
    r = top * W; cols = [x for x in range(max(0, mx - k), min(W, mx + k + 1)) if px[(r + x) * 4 + 3] > th]
    return (sum(cols) / len(cols), top, bot)


def main(src, motion, outdir, flip=False, Z=2):
    os.makedirs(outdir, exist_ok=True); tmp = tempfile.mkdtemp()
    row = ROW[motion]; n = 2 if motion == 'photo' else 4
    # 게임 몸 (5칸 레이어 중 0번 = 몸 그림)
    RW, RH, rpx = load_any(REF, tmp); gw = RW // 5
    g = []
    for f in range(n):
        w, h, c = crop(RW, rpx, (f * CW, row * CH, (f + 1) * CW, (row + 1) * CH)); g.append((c, anchor(w, h, c)))
    # 새 시트
    W, H, px = load_any(src, tmp)
    if px[3] > 200 and px[0] > 225 and px[1] > 225 and px[2] > 225: clear_bg(W, H, px)  # 흰 배경이면 지움
    boxes = figures(W, H, px, n)
    fr = []
    for b in boxes:
        w, h, c = crop(W, px, b)
        if flip:
            m = bytearray(len(c))
            for y in range(h):
                for x in range(w): o = (y * w + x) * 4; p = (y * w + w - 1 - x) * 4; m[p:p + 4] = c[o:o + 4]
            c = m
        fr.append((w, h, c, anchor(w, h, c)))
    # 배율 (게임 1배 기준)
    ratio = lambda f: (g[f][1][2] - g[f][1][1]) / (fr[f][3][2] - fr[f][3][1])
    s = ratio(0) if n == 4 else (ratio(0) + ratio(1)) / 2
    outs = {}
    for name, z in (('큰판', Z), ('게임', 1)):
        OW, OH = CW * z * n, CH * z; sheet = bytearray(OW * OH * 4); rep = []
        for f in range(n):
            w, h, c, (ax, at, ab) = fr[f]; gx, gt, gb = g[f][1]
            tw, th, img = resample(w, c, (0, 0, w, h), s * z)
            dx = f * CW * z + round(gx * z - ax * s * z); dy = round(gt * z - at * s * z)
            blit(OW, sheet, tw, th, img, dx, dy)
            rep.append(round(at * s + (gt - at * s) - gt + (ab - at) * s - (gb - gt)))  # 발 높이 차이 (게임 1배 px, +면 아래)
        save(os.path.join(outdir, '%s_%s.png' % (motion, name)), OW, OH, sheet); outs[name] = (OW, OH, sheet, rep)
    # 검수 이미지 (게임 크기를 2배로 보기 좋게)
    OW, OH, sheet, rep = outs['게임']; V = 2; CWv = OW * V; chk = bytearray(CWv * OH * V * 4)
    for i in range(0, len(chk), 4): chk[i:i + 4] = b'\xff\xff\xff\xff'
    for y in range(OH * V):
        for x in range(CWv):
            sx, sy = x // V, y // V; f = sx // CW; o = (sy * CW + sx % CW) * 4; gc = g[f][0]
            p = (y * CWv + x) * 4
            if gc[o + 3] > 40: chk[p:p + 3] = b'\xff\xb8\xb8'
            q = (sy * OW + sx) * 4; a = sheet[q + 3] / 255
            if a: chk[p:p + 3] = bytes(int(sheet[q + k] * a + chk[p + k] * (1 - a)) for k in range(3))
    for f in range(n):
        yb = (g[f][1][2]) * V
        for x in range(f * CW * V, (f + 1) * CW * V): p = (yb * CWv + x) * 4; chk[p:p + 4] = b'\x30\xb0\xe0\xff'
    save(os.path.join(outdir, '%s_검수.png' % motion), CWv, OH * V, chk)
    print('%s%s  배율 %.3f (게임 1배 기준)  발 높이 차이(px): %s' % (motion, ' (뒤집기)' if flip else '', s, ', '.join('%+d' % r for r in rep)))
    bad = [i + 1 for i, r in enumerate(rep) if abs(r) > 8]
    if bad: print('  ※ %s번 칸은 발이 게임과 8px 넘게 다릅니다 (그림 확인 필요)' % ', '.join(map(str, bad)))


if __name__ == '__main__':
    a = sys.argv[1:]; flip = '--flip' in a
    Z = int(a[a.index('--scale') + 1]) if '--scale' in a else 2
    pos = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--scale')]
    main(pos[0], pos[1], pos[2], flip, Z)
