# 수심 이미지 트레이닝 음성: 받은 wav 폴더 → 앞뒤 빈 소리를 자르고 deepv/<폴더>/<이름>.m4a (2026-12-18)
# 실행 (저장소 맨 위에서): python3 -I tools/build_deepv.py <풀어 놓은 폴더>   ← 그 안에 judge_f·judge_m·coach_f·coach_m 폴더
# 원본 zip은 원본보관/소리/ 에 둠. 쓰는 이름(심판 69 · 코치 7)은 docs/수심이미지트레이닝_녹음대사표.md
# 요가 선생님 음성(엠티렁·풀렁): python3 -I tools/build_deepv.py <풀어 놓은 폴더> ko   ← 그 안에 yoga_f 폴더 → yogav/ko/<이름>.m4a (영어판은 en)
import array, os, subprocess, sys, wave
SRC = sys.argv[1].rstrip('/') + '/'; OUT = 'deepv/'
JUDGE = ['before120','before90','minute','30s','before20','before10','5','4','3','2','1','top','plus1','number6','number7','number8','number9','plus10',
         'number25','number26','number27','number28','number29','number30','cancel','white','finish','prep','10s','dive','turn'] + \
        ['down%d' % m for m in range(20, 201, 10)] + ['up%d' % m for m in range(10, 191, 10)]
COACH = ['free','fill','refill','preturn','breathe','mask','oksign']
def trim(src, dst):  # 앞뒤 빈 소리는 0.04초만 남기고, 가장 큰 소리를 -1 dB로 맞춤
    w = wave.open(src); p = w.getparams(); a = array.array('h', w.readframes(p.nframes)); w.close()
    assert p.sampwidth == 2, src
    pk = max(abs(x) for x in a) or 1; th = max(250, int(pk * 0.03))
    idx = [i for i, x in enumerate(a) if abs(x) > th]; pad = int(p.framerate * 0.04) * p.nchannels
    a = a[max(0, idx[0] - pad): idx[-1] + pad] if idx else a
    g = 29204 / pk; a = array.array('h', (max(-32768, min(32767, int(x * g))) for x in a))
    tmp = dst + '.tmp.wav'; os.makedirs(os.path.dirname(dst), exist_ok=True)
    o = wave.open(tmp, 'wb'); o.setparams(p); o.writeframes(a.tobytes()); o.close()
    subprocess.run(['/usr/bin/afconvert', '-f', 'm4af', '-d', 'aac', '-b', '64000', tmp, dst], check=True); os.remove(tmp)
    return len(a) / p.framerate / p.nchannels
YOGA = ['exhale','final_breath','recovery_breathing','finish_recovery_breathing','diaphragm_hold','diaphragm_up_down','diaphragm_massage','childs_pose',
        'lying_pose','monofin_pose','basic_pose','left_stretch','right_stretch','left_twist','right_twist','chest_opener']
n = 0; miss = []
if len(sys.argv) > 2:  # 요가
    for k in YOGA:
        s = SRC + 'yoga_f/' + k + '.wav'
        if not os.path.exists(s): miss.append(k); continue
        trim(s, 'yogav/' + sys.argv[2] + '/' + k + '.m4a'); n += 1
    print('만듦', n, '· 없음', len(miss), miss); sys.exit()
for st, keys in (('judge_f', JUDGE), ('judge_m', JUDGE), ('coach_f', COACH), ('coach_m', COACH)):
    for k in keys:
        s = SRC + st + '/' + k + '.wav'
        if not os.path.exists(s): miss.append(st + '/' + k); continue
        d = trim(s, OUT + st + '/' + k + '.m4a'); n += 1
        if d > 1.0 and (k.isdigit() or k.startswith('number') or k in ('before20', 'before10', 'plus1', 'plus10')): print('1초 넘음', st, k, round(d, 2))
print('만듦', n, '· 없음', len(miss), miss[:10])
