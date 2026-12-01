"""기준 몸(마젠타 단색, 머리 없음) → 2피스(상의·하의) 경계선을 넣은 큰 크기(4배) 동작별 시트
- 입력: 기준몸_마젠타_전체.png (880x3200, 칸 220x320, 게임 몸 시트 순서)
- 출력: 동작별 2x2 시트 (칸 880x1280), 브이·하트는 1x2
- 허리선은 동작마다 목~발 높이 비율로 자동으로 정한다 (검수 후 손으로 고치는 전제)
사용: python3 -I base_body.py <기준몸_마젠타_전체.png> <출력 폴더>
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suit_kit import load, save

CW, CH, Z = 220, 320, 4
OUTLINE = (26, 26, 26)
# (파일 이름, 몸 시트 줄, 프레임 수, 프레임별 허리 비율: 목 위(0) ~ 몸 아래(1))
SHEETS = [('01_걷기_앞', 0, 4, [.50] * 4), ('02_걷기_왼쪽', 1, 4, [.50] * 4), ('03_걷기_오른쪽', 2, 4, [.50] * 4),
          ('04_걷기_뒤', 3, 4, [.50] * 4), ('05_앉기_앞', 4, 4, [.50, .40, .55, .55]), ('06_앉기_뒤', 5, 4, [.50, .40, .58, .58]),
          ('07_인사', 6, 4, [.50] * 4), ('08_OK', 7, 4, [.50] * 4), ('09_점프', 8, 4, [.44, .50, .50, .44]), ('10_브이_하트', 9, 2, [.50, .50])]


def is_mg(r, g, b, a): return a > 100 and r > g + 80 and b > g + 80


def upscale(W, px, x0, y0):
    """칸 하나(220x320)를 4배로. 색은 이중선형, 알파는 반올림해 테두리를 또렷하게"""
    OW, OH = CW * Z, CH * Z; out = bytearray(OW * OH * 4)
    def at(x, y):
        x = min(max(x, 0), CW - 1); y = min(max(y, 0), CH - 1); o = ((y0 + y) * W + x0 + x) * 4; return px[o:o + 4]
    for Y in range(OH):
        fy = (Y + .5) / Z - .5; y = int(fy // 1); ty = fy - y
        for X in range(OW):
            fx = (X + .5) / Z - .5; x = int(fx // 1); tx = fx - x
            q = [(at(x, y), (1 - tx) * (1 - ty)), (at(x + 1, y), tx * (1 - ty)), (at(x, y + 1), (1 - tx) * ty), (at(x + 1, y + 1), tx * ty)]
            a = sum(c[3] * w for c, w in q)
            if a < 128: continue
            rgb = [sum(c[k] * c[3] * w for c, w in q) / a for k in range(3)]
            o = (Y * OW + X) * 4; out[o:o + 4] = bytes((int(rgb[0]), int(rgb[1]), int(rgb[2]), 255))
    # 마젠타와 선 사이 섞인 색을 정리: 마젠타 기운이 강하면 마젠타, 어두우면 선 색
    for i in range(0, len(out), 4):
        if not out[i + 3]: continue
        r, g, b = out[i], out[i + 1], out[i + 2]
        if r > g + 40 and b > g + 40:
            out[i:i + 3] = b'\xff\x00\xff' if (r + b) / 2 > 150 else bytes(OUTLINE)
    return OW, OH, out


def waist_line(OW, OH, px, ratio):
    """몸 가운데를 지나는 마젠타 구간에 허리선(상의·하의 경계)을 긋는다"""
    xs = []; top = None; bot = None
    for y in range(OH):
        for x in range(OW):
            o = (y * OW + x) * 4
            if is_mg(px[o], px[o + 1], px[o + 2], px[o + 3]):
                xs.append(x); bot = y
                if top is None: top = y
    if not xs: return
    xs.sort(); cx = xs[len(xs) // 2]
    # 목: 가운데 근처에서 가장 위 마젠타 (팔을 든 동작도 목 기준)
    for y in range(OH):
        o = (y * OW + cx) * 4
        if is_mg(px[o], px[o + 1], px[o + 2], px[o + 3]): top = y; break
    wy = int(top + (bot - top) * ratio); T = 3 * Z // 2 + 3
    for y in range(wy, wy + T):
        # 가운데 x에서 좌우로 마젠타가 이어지는 구간만
        x = cx
        if not is_mg(*px[(y * OW + x) * 4:(y * OW + x) * 4 + 4]):
            # 가운데가 다리 사이 틈이면 가장 가까운 마젠타로
            for d in range(1, 40):
                for xx in (cx - d, cx + d):
                    o = (y * OW + xx) * 4
                    if 0 <= xx < OW and is_mg(px[o], px[o + 1], px[o + 2], px[o + 3]): x = xx; break
                else: continue
                break
        L = x
        while L > 0 and is_mg(*px[(y * OW + L - 1) * 4:(y * OW + L - 1) * 4 + 4]): L -= 1
        R = x
        while R < OW - 1 and is_mg(*px[(y * OW + R + 1) * 4:(y * OW + R + 1) * 4 + 4]): R += 1
        for xx in range(L, R + 1):
            o = (y * OW + xx) * 4
            if is_mg(px[o], px[o + 1], px[o + 2], px[o + 3]): px[o:o + 3] = bytes(OUTLINE)


def main(src, outdir):
    os.makedirs(outdir, exist_ok=True); W, H, px = load(src)
    for name, row, n, ratios in SHEETS:
        cols, rows = (2, 2) if n == 4 else (2, 1)
        FW, FH = CW * Z, CH * Z; SW, SH = FW * cols, FH * rows; sheet = bytearray(SW * SH * 4)
        for f in range(n):
            OW, OH, fr = upscale(W, px, f * CW, row * CH)
            waist_line(OW, OH, fr, ratios[f])
            gx = (f % cols) * FW; gy = (f // cols) * FH
            for y in range(FH):
                sheet[((gy + y) * SW + gx) * 4:((gy + y) * SW + gx + FW) * 4] = fr[y * FW * 4:(y + 1) * FW * 4]
        save(os.path.join(outdir, '기준몸_2피스_%s.png' % name), SW, SH, sheet); print(name, SW, SH)


if __name__ == '__main__':
    main(*sys.argv[1:3])
