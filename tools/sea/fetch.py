#!/usr/bin/env python3
"""로컬다이버 '오늘의 바다' 자료 수집 (V59, 2026-12-17)

깃허브 자동 실행(.github/workflows/sea-data.yml)이 1시간마다 돌린다.
결과는 data 브랜치의 sea/ 폴더에 쓴다:
  sea/index.json        지점 목록·특보·태풍·갱신 시각
  sea/st/<지점코드>.json  지점별 물때·관측·부이·예보
  sea/seoul.json        리조트 맵의 날씨 (서울, weather.js가 읽음)
  sea/state.json        다음 실행 때 다시 쓰는 저장분(호출 수를 줄이려고)

인증키는 환경변수로만 받는다 (코드·로그에 남기지 않음):
  DATA_GO_KR_KEY   공공데이터포털 일반 인증키(Decoding)
  KMA_APIHUB_KEY   기상청 API허브 인증키 (없으면 기상청 부이는 건너뜀)

표준 라이브러리만 쓴다.
"""
import json, math, os, sys, time, re, argparse
import urllib.request, urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.environ.get('DATA_GO_KR_KEY', '').strip()
HUB = os.environ.get('KMA_APIHUB_KEY', '').strip()
LOG = []
CALLS = {}
LIMIT = float(os.environ.get('SEA_LIMIT_SEC', 12 * 60))  # 이만큼 받으면 멈추고 받은 것까지 저장, 다음 시간에 이어받기
START = time.monotonic()


class Skip(Exception):
    """시간이 다 돼서 받지 않음 (실패가 아님)"""


def over():
    return time.monotonic() - START > LIMIT


def log(*a):
    s = ' '.join(str(x) for x in a)
    for k in (KEY, HUB):  # 혹시라도 키가 로그에 섞이지 않게
        if k:
            s = s.replace(k, '***').replace(urllib.parse.quote(k, safe=''), '***')
    LOG.append(s)
    print(s, flush=True)


def now():
    return datetime.now(KST)


# ---------------------------------------------------------------- HTTP
def get(url, params, tag, tries=3, raw=False):
    if over():
        raise Skip('시간 끝')
    CALLS[tag] = CALLS.get(tag, 0) + 1
    q = urllib.parse.urlencode(params)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url + '?' + q, headers={'User-Agent': 'whales-resort-sea/1.0'})
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read()
            txt = body.decode('utf-8', 'replace')
            if raw:
                return txt
            if txt.lstrip().startswith('<'):
                # 공공데이터포털 게이트웨이 오류는 XML로 옴
                m = re.search(r'<returnAuthMsg>([^<]+)|<resultMsg>([^<]+)|<errMsg>([^<]+)', txt)
                raise RuntimeError('XML 응답: ' + (next(g for g in m.groups() if g) if m else txt[:120]))
            return json.loads(txt)
        except Exception as e:  # noqa
            last = e
            if over():
                break
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f'{tag} 실패: {last}')


def items(js):
    """응답 안의 item 목록을 찾아 돌려준다 (기관마다 감싸는 모양이 조금씩 달라서)."""
    def walk(o):
        if isinstance(o, dict):
            hdr = o.get('header')
            if isinstance(hdr, dict) and str(hdr.get('resultCode', '00')) not in ('00', '0', '03', '3'):
                raise RuntimeError(f"결과코드 {hdr.get('resultCode')} {hdr.get('resultMsg')}")
            if 'item' in o:
                it = o['item']
                return it if isinstance(it, list) else [it]
            for v in o.values():
                r = walk(v)
                if r is not None:
                    return r
        return None
    r = walk(js)
    return r or []


def num(v):
    try:
        if v in (None, '', '-', 'null'):
            return None
        f = float(v)
        if f <= -90 and f != -90:  # -99, -999 같은 결측값
            return None
        return f
    except Exception:
        return None


# ---------------------------------------------------------------- 국립해양조사원 (1192136)
KHOA = 'https://apis.data.go.kr/1192136'


def khoa(path, op, code, day=None, minute=None, rows=300):
    p = {'serviceKey': KEY, 'type': 'json', 'obsCode': code, 'pageNo': 1, 'numOfRows': rows}
    if day:
        p['reqDate'] = day
    if minute:
        p['min'] = minute
    return items(get(f'{KHOA}/{path}/{op}', p, path))


def tide_extrema(code, day):
    out = []
    for it in khoa('tideFcstHghLw', 'GetTideFcstHghLwApiService', code, day):
        t = (it.get('predcDt') or '')[:16]
        h = num(it.get('predcTdlvVl'))
        se = int(num(it.get('extrSe')) or 0)
        if t and h is not None:
            out.append([t[11:16].replace(':', ''), round(h), 1 if se in (1, 3) else 0])
        if it.get('lat') and it.get('lot'):
            out_ll[code] = (num(it['lat']), num(it['lot']), it.get('obsvtrNm'))
    out.sort()
    return out


def tide_curve(code, day):
    vals = {}
    for it in khoa('tideFcstTime', 'GetTideFcstTimeApiService', code, day, 30):
        t = (it.get('predcDt') or '')
        h = num(it.get('tdlvHgt'))
        if len(t) >= 16 and h is not None:
            vals[t[11:16]] = round(h)
    # 00:00 ~ 23:30, 30분 간격 48개 (없는 칸은 None)
    return [vals.get(f'{h:02d}:{m:02d}') for h in range(24) for m in (0, 30)]


def recent(path, op, code, day):
    """관측소·부이 최신 관측: 그날 1시간 간격 자료 중 마지막 값 + 시간별 수온."""
    rows = khoa(path, op, code, day, 60)
    rows = [r for r in rows if r.get('obsrvnDt')]
    rows.sort(key=lambda r: r['obsrvnDt'])
    if not rows:
        return None
    last = rows[-1]
    o = {'t': last['obsrvnDt'][:16]}
    for k_src, k in (('wtem', 'wt'), ('bscTdlvHgt', 'tide'), ('artmp', 'ta'), ('atmpr', 'pa'), ('wspd', 'ws'),
                     ('wndrct', 'wd'), ('maxMmntWspd', 'gust'), ('wvhgt', 'wh'), ('wvpd', 'wp'),
                     ('slntQty', 'sal'), ('slnty', 'sal')):
        v = num(last.get(k_src))
        if v is not None:
            o[k] = v
    o['series'] = [[r['obsrvnDt'][:16], num(r.get('wtem'))] for r in rows if num(r.get('wtem')) is not None]
    if last.get('lat') and last.get('lot'):
        o['lat'], o['lon'] = num(last['lat']), num(last['lot'])
    o['name'] = last.get('obsvtrNm')
    return o


# ---------------------------------------------------------------- 기상청 (1360000)
KMA = 'https://apis.data.go.kr/1360000'


def kma(svc, op, params, tag, rows=1000):
    p = {'serviceKey': KEY, 'pageNo': 1, 'numOfRows': rows, 'dataType': 'JSON'}
    p.update(params)
    return items(get(f'{KMA}/{svc}/{op}', p, tag))


def latlon_to_grid(lat, lon):
    """기상청 단기예보 격자(LCC) 변환."""
    RE, GRID, SLAT1, SLAT2, OLON, OLAT, XO, YO = 6371.00877, 5.0, 30.0, 60.0, 126.0, 38.0, 43, 136
    D = math.pi / 180
    re_ = RE / GRID
    s1, s2, olon, olat = SLAT1 * D, SLAT2 * D, OLON * D, OLAT * D
    sn = math.log(math.cos(s1) / math.cos(s2)) / math.log(math.tan(math.pi * .25 + s2 * .5) / math.tan(math.pi * .25 + s1 * .5))
    sf = math.tan(math.pi * .25 + s1 * .5) ** sn * math.cos(s1) / sn
    ro = re_ * sf / math.tan(math.pi * .25 + olat * .5) ** sn
    ra = re_ * sf / math.tan(math.pi * .25 + lat * D * .5) ** sn
    th = lon * D - olon
    th = (th + math.pi) % (2 * math.pi) - math.pi
    th *= sn
    return int(ra * math.sin(th) + XO + .5), int(ro - ra * math.cos(th) + YO + .5)


def vilage_base(t):
    """가장 최근에 발표된 단기예보 기준시각 (02,05,...,23시, 발표 후 15분 여유)."""
    t = t - timedelta(minutes=15)
    hs = [2, 5, 8, 11, 14, 17, 20, 23]
    h = max([x for x in hs if x <= t.hour], default=None)
    if h is None:
        t = t - timedelta(days=1)
        h = 23
    return t.strftime('%Y%m%d'), f'{h:02d}00'


def vilage(nx, ny, base):
    rows = kma('VilageFcstInfoService_2.0', 'getVilageFcst',
               {'base_date': base[0], 'base_time': base[1], 'nx': nx, 'ny': ny}, 'vilage', rows=1200)
    keep = {'TMP', 'SKY', 'PTY', 'POP', 'WSD', 'VEC', 'WAV', 'PCP', 'REH'}
    hours = {}
    for r in rows:
        c = r.get('category')
        if c not in keep:
            continue
        k = f"{r.get('fcstDate')}{r.get('fcstTime')}"
        v = r.get('fcstValue')
        hours.setdefault(k, {})[c] = num(v) if c not in ('PCP',) else v
    return {'base': base[0] + base[1], 'h': [[k] + [hours[k].get(c) for c in ('TMP', 'SKY', 'PTY', 'POP', 'WSD', 'VEC', 'WAV')]
                                                for k in sorted(hours)]}


def seoul(T, S):
    """리조트 맵의 날씨 (서울 격자 60,127). 비·눈은 초단기실황(지금 잰 값), 하늘은 단기예보. 실황을 못 받으면 그 시각 예보로.
    비 PTY 1·2·4·5·6, 눈 3·7 (2·6은 비와 눈이 섞임) · 하늘 SKY 1 맑음, 3·4 흐림"""
    base = vilage_base(T)
    old = S.get('seoul') or {}
    if old.get('base') != base[0] + base[1]:  # 예보는 새로 발표됐을 때만
        try:
            S['seoul'] = old = vilage(60, 127, base)
        except Exception as e:
            log('서울 예보', e)
    # 새 예보는 발표 다음 시각부터 있어 발표한 시각(02·05·08·11·14·17·20·23시)에는 이번 시각이 없음 → 바로 다음 시각 것
    h = next((x for x in old.get('h', []) if x[0] >= T.strftime('%Y%m%d%H00')), None)
    pty, src = None, '예보'
    for back in (0, 1):  # 이번 시각 실황이 아직 없으면 한 시간 전 것
        t = T - timedelta(hours=back)
        try:
            v = {r.get('category'): num(r.get('obsrValue')) for r in kma(
                'VilageFcstInfoService_2.0', 'getUltraSrtNcst',
                {'base_date': t.strftime('%Y%m%d'), 'base_time': t.strftime('%H00'), 'nx': 60, 'ny': 127}, 'seoul', rows=20)}
        except Exception as e:
            log('서울 실황', e)
            continue
        if v.get('PTY') is not None:
            pty, src = v['PTY'], '실황'
            break
    if pty is None and h:
        pty = h[3]
    if pty is None:
        return None
    wx = 'snow' if pty in (3, 7) else 'rain' if pty else 'cloud' if h and (h[2] or 1) >= 3 else 'sun'
    return {'t': T.strftime('%Y-%m-%d %H:%M'), 'wx': wx, 'pty': pty, 'sky': h and h[2], 'src': src}


def has_wave(wx):
    """파고가 하나라도 0보다 큰가. 육지 칸은 파고가 예보 내내 0으로 온다."""
    return any(h[7] for h in (wx or {}).get('h', []))


# 중기 해상예보 구역 (기상청 중기예보 regId)
MID_SEA = {
    '서해북부': '12A10000', '서해중부': '12A20000', '서해남부': '12A30000',
    '남해서부': '12B10000', '남해동부': '12B20000', '제주도': '12B10500',
    '동해남부': '12C10000', '동해중부': '12C20000', '동해북부': '12C30000',
}


def sea_region(lat, lon):
    """지점이 속한 큰 바다 구역 (예보·특보 연결용, 대략적인 경계)."""
    if lat < 33.75:
        return '제주도'
    if lon >= 128.95 or (lat >= 35.9 and lon >= 128.3):
        return '동해중부' if lat >= 37.0 else '동해남부'
    if lat <= 35.0 and lon >= 126.3:
        return '남해동부' if lon >= 127.65 else '남해서부'
    if lat >= 37.7 and lon < 126.2:
        return '서해북부'
    return '서해중부' if lat >= 36.0 else '서해남부'


# 특보 문장에서 지점과 맞춰 볼 낱말 (도 이름 + 바다 구역)
PROVINCE = [
    ('강원', lambda la, lo: lo >= 128.3 and la >= 37.0), ('경북', lambda la, lo: lo >= 129.0 and 35.85 <= la < 37.1),
    ('울산', lambda la, lo: 35.3 <= la < 35.85 and lo >= 129.2), ('부산', lambda la, lo: 34.9 <= la < 35.4 and 128.7 <= lo < 129.35),
    ('경남', lambda la, lo: 34.5 <= la < 35.3 and 127.6 <= lo < 128.9), ('전남', lambda la, lo: 33.9 <= la < 35.4 and 125.0 <= lo < 127.8),
    ('전북', lambda la, lo: 35.4 <= la < 36.0 and lo < 127.0), ('충남', lambda la, lo: 36.0 <= la < 37.0 and lo < 127.0),
    ('경기', lambda la, lo: 37.0 <= la < 37.8 and 126.2 <= lo < 127.0), ('인천', lambda la, lo: 37.0 <= la and lo < 126.75),
    ('제주', lambda la, lo: la < 33.75), ('울릉', lambda la, lo: lo > 130.5),
]


# 특보 문장은 '경상북도(포항)'처럼 긴 이름으로 온다 (앞바다 이름은 '경북남부앞바다'처럼 짧음) → 둘 다 찾기
FULL = {'경북': '경상북도', '경남': '경상남도', '전북': '전라북도', '전남': '전라남도', '충남': '충청남도'}


def warn_words(lat, lon):
    w = [sea_region(lat, lon)]
    for p, f in PROVINCE:
        if f(lat, lon):
            w += [p] + ([FULL[p]] if p in FULL else [])
    return w


def kma_wave(T):
    """기상청 해양기상부이의 파향(WO)·파주기(WP): {지점번호: (방향, 주기)}. 칸 순서는 응답의 제목 줄에서 읽는다."""
    txt = get('https://apihub.kma.go.kr/api/typ01/url/kma_buoy.php',
              {'tm': T.strftime('%Y%m%d%H00'), 'stn': 0, 'help': 0, 'authKey': HUB}, 'apihub', raw=True)
    split = lambda s: [c for c in re.split(r'[,\s]+', s.strip(' #=,\r\n\t')) if c]
    head, out = None, {}
    for line in txt.splitlines():
        c = split(line)
        if line.lstrip().startswith('#'):
            if {'STN', 'WO', 'WP'} <= set(c):
                head = c
            continue
        if not head or len(c) != len(head):
            continue
        v = dict(zip(head, c))
        d, w = num(v['WO']), num(v['WP'])
        d = d if d is not None and 0 <= d <= 360 else None
        w = w if w is not None and 0 < w < 40 else None
        if d is not None or w is not None:
            out[v['STN']] = (d, w)  # 시각 순서라 뒤의 것이 최신
    if not out:
        log('부이 파도 방향: 알 수 없는 응답 형식', txt[:300])
    return out


# ---------------------------------------------------------------- 기상청 지역파랑모델 해구별 예보 (API허브, 2026-12-19)
RW = 'https://apihub.kma.go.kr/api/typ06/url/marine_%s_zone.php'
UTC = timezone.utc


def rw_rows(txt):
    """해구 예보 응답 → [{칸 이름(소문자): 값}]. JSON·CSV·빈칸 구분 모두 받아 본다."""
    t = txt.strip()
    if t.startswith(('[', '{')):
        js = json.loads(t)
        if isinstance(js, dict):
            js = next((v for v in js.values() if isinstance(v, list)), [])
        return [{str(k).lower(): v for k, v in r.items()} for r in js if isinstance(r, dict)]
    split = lambda x: [c for c in re.split(r'[,\s]+', x.strip(' #=,\r\n\t')) if c]
    head, out = None, []
    for line in t.splitlines():
        c = split(line)
        lc = [x.lower() for x in c]
        if 'wvdr' in lc and 'lat_lb' in lc:
            head = lc
            continue
        if line.lstrip().startswith('#') or not head or len(c) != len(head):
            continue
        out.append(dict(zip(head, c)))
    return out


def rw_get(kind, fc, ef, lz, sz=None):
    q = {'tma_fc': fc, 'tma_ef': ef, 'Lzone': lz, 'disp': 1, 'help': 1, 'authKey': HUB}
    if sz is not None:
        q['Szone'] = sz
    txt = get(RW % kind, q, 'rww3', raw=True)
    rows = rw_rows(txt)
    if not rows:
        raise RuntimeError('알 수 없는 응답: ' + re.sub(r'\s+', ' ', txt)[:200])
    out = {}
    for r in rows:
        try:
            k = str(int(float(r['lzone']))) + ('-' + str(int(float(r['szone']))) if sz is not None else '')
            lat = [num(r.get(x)) for x in ('lat_lb', 'lat_lt', 'lat_rt', 'lat_rb')]
            lon = [num(r.get(x)) for x in ('lon_lb', 'lon_lt', 'lon_rt', 'lon_rb')]
        except Exception:
            continue
        if None in lat or None in lon:
            continue
        d, p, h = num(r.get('wvdr')), num(r.get('wvprd_max')), num(r.get('wh_sig'))
        out[k] = [min(lat), max(lat), min(lon), max(lon),
                  round(d) if d is not None and 0 <= d <= 360 else None,
                  round(p, 1) if p is not None and 0 < p < 40 else None,
                  round(h, 2) if h is not None and 0 <= h < 30 else None]
    return out


def rw_fcs(T):
    """가장 최근 발표(00·12 UTC)부터 거꾸로 3개"""
    u = T.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    u = u.replace(hour=u.hour - u.hour % 12)
    return [(u - timedelta(hours=12 * i)).strftime('%Y%m%d%H') for i in range(3)]


def rw_efs(fc):
    b = datetime.strptime(fc, '%Y%m%d%H')
    return [(b + timedelta(hours=h)).strftime('%Y%m%d%H') for h in range(0, 76, 3)]


# ---------------------------------------------------------------- 실행
def collect(pool, name, fn, jobs):
    """여러 건을 함께 받아 성공한 것만 돌려준다. 실패 이유·걸린 시간은 로그에 남긴다."""
    t0 = time.monotonic()

    def one(j):
        try:
            return j, fn(j)
        except Exception as e:  # noqa
            return j, e
    ok, why, skip = [], Counter(), 0
    for j, r in pool.map(one, jobs):
        if isinstance(r, Skip):
            skip += 1
        elif isinstance(r, Exception):
            why[str(r)[:160]] += 1
        else:
            ok.append((j, r))
    bad = sum(why.values())
    log(f'{name}: {len(jobs)}건 중 성공 {len(ok)}, 실패 {bad}, 다음으로 미룸 {skip} ({time.monotonic() - t0:.0f}초)')
    for m, n in why.most_common(3):
        log(f'  실패 {n}건: {m}')
    return ok, f'{len(jobs)}건, 실패 {bad}, 미룸 {skip}', skip


def rw_step(S, T, pool, status):
    """S['rw'] = 다 받은 발표 하나, S['rw_new'] = 받는 중인 새 발표"""
    done = S.get('rw', {}).get('fc', '')
    new = S.get('rw_new')
    bad = 0  # 발표를 묻다가 실패한 횟수
    if not new or new['fc'] <= done:
        new = None
        for fc in rw_fcs(T):  # 최신 발표가 아직 안 나왔으면 그 앞 발표
            if fc <= done:
                break
            try:
                L = rw_get('large', fc, fc, 0)
            except Skip:
                raise
            except Exception as e:
                log('파랑 예보', fc, e)
                if not isinstance(e, RuntimeError):  # 아직 안 나온 발표(빈 응답)는 실패로 세지 않음
                    bad += 1
                L = {}
            if any(v[4] is not None for v in L.values()):
                new = {'fc': fc, 'L': {fc: L}, 'S': {}}
                break
    if not new:
        if bad:  # 연결이 끊겨 못 물어본 것을 '새 발표 없음'으로 적지 않음
            status['rww3'] = f'실패 (연결 오류 {bad}번, 지금 {done or "없음"})'
        else:
            status['rww3'] = f'새 발표 없음 (지금 {done or "없음"})'
        return
    S['rw_new'] = new
    efs = rw_efs(new['fc'])
    ok, m1, _ = collect(pool, '파랑 대해구', lambda ef: rw_get('large', new['fc'], ef, 0), [e for e in efs if e not in new['L']])
    new['L'].update(ok)
    # 지점 둘레(0.2°)에 걸친 대해구만 소해구로 받음, 한 번에 40개까지
    first = new['L'][efs[0]]
    spots = [ll for ll in S['ll'].values() if ll and ll[0] and ll[1]]
    lz = sorted({k for k, v in first.items() for la, lo, *_ in spots
                 if v[0] - .2 <= la <= v[1] + .2 and v[2] - .2 <= lo <= v[3] + .2}, key=int)
    chunks = [','.join(lz[i:i + 40]) for i in range(0, len(lz), 40)]
    jobs = [(ef, c) for ef in efs for c in chunks if f'{ef}|{c}' not in new['S']]
    ok, m2, _ = collect(pool, '파랑 소해구', lambda j: rw_get('small', new['fc'], j[0], j[1], 0), jobs)
    for (ef, c), r in ok:
        new['S'][f'{ef}|{c}'] = r
    left = [e for e in efs if e not in new['L']] + [j for j in [(ef, c) for ef in efs for c in chunks] if f'{j[0]}|{j[1]}' not in new['S']]
    if left:
        status['rww3'] = f'{new["fc"]} 받는 중 (남은 {len(left)}건) / 대해구 {m1} / 소해구 {m2}'
        return
    sm = {}
    for key, r in new['S'].items():
        sm.setdefault(key.split('|')[0], {}).update(r)
    keep = set(lz)  # 저장 크기를 줄이려고 지점 둘레 대해구만 남김
    S['rw'] = {'fc': new['fc'], 'L': {e: {k: v for k, v in z.items() if k in keep} for e, z in new['L'].items()}, 'S': sm, 'map': {}}
    S.pop('rw_new', None)
    status['rww3'] = f'{new["fc"]} 완료, 대해구 {len(first)}칸 중 {len(keep)}칸, 소해구 {len(sm.get(efs[0], {}))}칸'
    log('파랑 예보:', status['rww3'])


def rw_spot(S, code, me, dist):
    """지점이 든 소해구 → 15km 안의 가까운 소해구 → 지점이 든 대해구 → 40km 안의 가까운 대해구. 고른 칸은 기억"""
    rw = S.get('rw')
    if not rw:
        return None
    efs = rw_efs(rw['fc'])
    M = rw.setdefault('map', {})
    if code not in M:
        def pick(z, near):
            ok = {k: v for k, v in z.items() if v[4] is not None}
            inn = [k for k, v in ok.items() if v[0] <= me[0] <= v[1] and v[2] <= me[1] <= v[3]]
            if inn:
                return inn[0], 0
            c = sorted((dist(me, ((v[0] + v[1]) / 2, (v[2] + v[3]) / 2)), k) for k, v in ok.items())
            return (c[0][1], c[0][0]) if c and c[0][0] <= near else (None, None)
        k, d = pick(rw['S'].get(efs[0], {}), 15)
        src = 's'
        if not k:
            k, d = pick(rw['L'].get(efs[0], {}), 40)
            src = 'l'
        M[code] = [src, k, round(d, 1)] if k else ''
    m = M[code]
    if not m:
        return None
    src, k, d = m
    Z = rw['S'] if src == 's' else rw['L']
    h = []
    for ef in efs:
        v = Z.get(ef, {}).get(k)
        if v:
            t = datetime.strptime(ef, '%Y%m%d%H').replace(tzinfo=UTC).astimezone(KST).strftime('%Y%m%d%H')
            h.append([t, v[6], v[5], v[4]])
    return {'fc': rw['fc'], 'src': src, 'zone': k, 'km': d, 'h': h} if h else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='out/sea')
    ap.add_argument('--mock', help='모의 응답 폴더 (검수용)')
    a = ap.parse_args()
    if not KEY and not a.mock:
        log('DATA_GO_KR_KEY 없음 — 중단')
        sys.exit(1)
    os.makedirs(os.path.join(a.out, 'st'), exist_ok=True)
    st_path = os.path.join(a.out, 'state.json')
    S = json.load(open(st_path)) if os.path.exists(st_path) else {}
    S.setdefault('ll', {}); S.setdefault('ext', {}); S.setdefault('curve', {}); S.setdefault('obs', {})
    S.setdefault('buoy', {}); S.setdefault('tw_codes', None); S.setdefault('wx', {}); S.setdefault('mid', {})
    status = {}
    T = now()
    today = T.strftime('%Y%m%d')
    days15 = [(T + timedelta(days=i)).strftime('%Y%m%d') for i in range(15)]
    stations = json.load(open(os.path.join(HERE, 'tide_stations.json')))
    codes = [s['code'] for s in stations]
    global out_ll
    out_ll = {}
    pool = ThreadPoolExecutor(6)

    # 0) 안전 정보 먼저: 특보 → 태풍 → 기상청 부이. 뒤 서버가 느려 시간이 끝나도 이것은 받아 두게 (2026-12-17)
    # 0-1) 특보 발효 현황 (매시간)
    warn = None
    try:
        it = kma('WthrWrnInfoService', 'getPwnStatus', {}, 'warn', rows=10)
        if it:
            v = it[0]
            warn = {'tmFc': str(v.get('tmFc', '')), 'tmEf': str(v.get('tmEf', '')),
                    'now': (v.get('t6') or '').strip(), 'pre': (v.get('t7') or '').strip()}
    except Exception as e:
        log('특보', e)
    if warn is None:
        warn = S.get('warn')
    else:
        S['warn'] = warn
    status['warn'] = 'ok' if warn else '없음'

    # 0-2) 태풍 (최근 3일 발표 중 태풍별 마지막)
    typh = []
    try:
        it = kma('TyphoonInfoService', 'getTyphoonInfo',
                 {'fromTmFc': (T - timedelta(days=3)).strftime('%Y%m%d'), 'toTmFc': today}, 'typhoon', rows=100)
        last = {}
        for v in it:
            k = str(v.get('typSeq', '')) + '_' + str(v.get('typTm', ''))[:4]
            if k not in last or str(v.get('tmFc', '')) > str(last[k].get('tmFc', '')):
                last[k] = v
        for v in last.values():
            typh.append({'seq': v.get('typSeq'), 'name': v.get('typName'), 'en': v.get('typEn'),
                         'tmFc': str(v.get('tmFc', '')), 'tm': str(v.get('typTm', '')),
                         'lat': num(v.get('typLat')), 'lon': num(v.get('typLon')), 'loc': v.get('typLoc'),
                         'dir': v.get('typDir'), 'sp': num(v.get('typSp')), 'ps': num(v.get('typPs')),
                         'ws': num(v.get('typWs')), 'r15': num(v.get('typ15')), 'rem': v.get('rem')})
        S['typh'] = typh
        status['typhoon'] = f'{len(typh)}개'
    except Exception as e:
        log('태풍', e)
        typh = S.get('typh', [])
        status['typhoon'] = '실패(지난 값)'

    # 0-3) 기상청 해양기상부이 (API허브, 있으면)
    kb = {}
    if HUB:
        try:
            txt = get('https://apihub.kma.go.kr/api/typ01/url/sea_obs.php',
                      {'tm': T.strftime('%Y%m%d%H00'), 'stn': 0, 'help': 0, 'disp': 1, 'authKey': HUB}, 'apihub', raw=True)
            js = json.loads(txt) if txt.strip().startswith(('[', '{')) else None
            rows = js if isinstance(js, list) else (js or {}).get('data') or []
            for r in rows:
                nm = str(r.get('STN_KO', '')).strip()
                if not nm:
                    continue
                kb[nm] = {'id': str(r.get('STN_ID') or r.get('STN') or '').strip(), 'lat': num(r.get('LAT')), 'lon': num(r.get('LON')),
                          't': str(r.get('TM', '')), 'type': r.get('TP'), 'wh': num(r.get('WH')), 'wt': num(r.get('TW')),
                          'ws': num(r.get('WS')), 'wd': num(r.get('WD')), 'gust': num(r.get('WS_GST')), 'ta': num(r.get('TA'))}
            if not kb:
                log('기상청 부이: 알 수 없는 응답 형식', txt[:200])
            try:  # 파도 방향·주기는 해양기상부이 자료에만 있음. 못 받아도 파고는 그대로 씀
                wo = kma_wave(T)
                hit = 0
                for o in kb.values():
                    if o['id'] in wo:
                        o['wo'], o['wp'] = wo[o['id']]
                        hit += o['wo'] is not None
                log(f'부이 파도 방향: {hit}곳, 좌표 있는 부이 {sum(o["lat"] is not None for o in kb.values())}/{len(kb)}곳', '' if hit else str(rows[:1])[:300])
            except Exception as e:
                log('부이 파도 방향', e)
            S['kb'] = kb
        except Exception as e:
            log('기상청 부이', e)
            kb = S.get('kb', {})
    status['kmabuoy'] = f'{len(kb)}곳' if HUB else '키 없음'

    # 0-3-1) 리조트 맵의 날씨. 못 받으면 지난 파일을 그대로 둠(게임이 3시간 지나면 맑음으로)
    try:
        sw = seoul(T, S)
        if sw:
            json.dump(sw, open(os.path.join(a.out, 'seoul.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
        status['seoul'] = f"{sw['wx']} ({sw['src']})" if sw else '없음'
    except Exception as e:
        log('서울 날씨', e)
        status['seoul'] = '실패'

    # 0-4) 파도 방향·주기 예보 (기상청 지역파랑모델, 해구별). 새 발표가 나왔을 때만 받음, 못 다 받으면 다음 시간에 이어서
    if HUB:
        try:
            rw_step(S, T, pool, status)
        except Exception as e:
            log('파랑 예보', e)
            status['rww3'] = '실패'
    else:
        status['rww3'] = '키 없음'

    # 1) 물때 고·저조: 오늘·내일 먼저 (나머지 날은 맨 끝 10번에서)
    def fill_ext(name, days):
        jobs = [(c, d) for d in days for c in codes if d not in S['ext'].get(c, {})]
        ok, msg, _ = collect(pool, name, lambda j: tide_extrema(*j), jobs)
        for (c, d), r in ok:
            S['ext'].setdefault(c, {})[d] = r
        S['ll'].update(out_ll)
        return msg
    status['tide'] = fill_ext('물때(오늘·내일)', days15[:2])

    # 2) 조위 곡선: 오늘·내일 (30분 간격)
    jobs = [(c, d) for d in days15[:2] for c in codes if d not in S['curve'].get(c, {})]
    ok, status['curve'], _ = collect(pool, '곡선', lambda j: tide_curve(*j), jobs)
    for (c, d), r in ok:
        S['curve'].setdefault(c, {})[d] = r
    for k in ('ext', 'curve'):  # 지난 날짜 지우기
        for c in list(S[k]):
            S[k][c] = {d: v for d, v in S[k][c].items() if d >= today}

    # 3) 조위관측소 최신 관측 (DT_ 지점, 매시간)
    dts = [c for c in codes if c.startswith(('DT_', 'IE_'))]
    ok, status['obs'], _ = collect(pool, '관측소', lambda c: recent('dtRecent', 'GetDTRecentApiService', c, today), dts)
    for c, r in ok:
        if r is None:
            continue
        prev = S['obs'].get(c, {})
        ser = {t: v for t, v in prev.get('series', [])}
        ser.update({t: v for t, v in r['series']})
        cut = (T - timedelta(hours=25)).strftime('%Y-%m-%d %H:%M')
        r['series'] = sorted([[t, v] for t, v in ser.items() if t >= cut])
        S['obs'][c] = r
        if r.get('lat'):
            S['ll'].setdefault(c, (r['lat'], r['lon'], r.get('name')))

    # 4) 해양관측부이 (TW_): 처음 한 번 코드 찾기, 그 뒤 매시간
    scan = not S['tw_codes'] or S.get('tw_scan') != today[:6]
    cand = [f'TW_{i:04d}' for i in range(1, 100)] if scan else S['tw_codes']
    ok, msg, skip = collect(pool, '해양관측부이', lambda c: recent('twRecent', 'GetTWRecentApiService', c, today), cand)
    found = [c for c, r in ok if r is not None]
    S['buoy'].update({c: r for c, r in ok if r is not None})
    if scan and found:
        S['tw_codes'] = sorted(set(found) | set(S['tw_codes'] or []))
        if not skip:  # 끝까지 훑었을 때만 이번 달 찾기를 마친 것으로
            S['tw_scan'] = today[:6]
    status['buoy'] = f'{len(found)}곳, 미룸 {skip}'

    # 지점 좌표 (조석예보 응답에서 받은 것)
    spots = []
    for s in stations:
        ll = S['ll'].get(s['code'])
        if ll and ll[0] and ll[1]:
            spots.append({'id': s['code'], 'name': s['name'], 'lat': round(ll[0], 4), 'lon': round(ll[1], 4)})

    # 5) 단기예보: 지점 격자별, 기준시각이 바뀌었을 때만
    base = vilage_base(T)
    grids = {}
    for sp in spots:
        grids.setdefault('%d,%d' % latlon_to_grid(sp['lat'], sp['lon']), []).append(sp['id'])
    W = S.setdefault('wave', {})  # 육지 칸 → 파고를 빌려 올 가장 가까운 바다 칸 ('' = 근처에 없음)
    need = set(grids) | {W[g] for g in grids if W.get(g)}
    jobs = [g for g in sorted(need) if S['wx'].get(g, {}).get('base') != base[0] + base[1]]
    ok, msg, _ = collect(pool, '단기예보', lambda g: vilage(*map(int, g.split(',')), base), jobs)
    S['wx'].update(ok)
    status['wx'] = f'{msg}, 기준 {base[0]} {base[1]}'

    # 5-1) 파고가 계속 0인 육지 칸: 둘레 3칸(약 15km) 안에서 가장 가까운 바다 칸 찾기 (한 번 찾으면 기억)
    land = [g for g in grids if g not in W and g in S['wx'] and not has_wave(S['wx'][g])]
    ring = {}
    for i in range(-3, 4):
        for j in range(-3, 4):
            if 0 < i * i + j * j <= 9:
                ring.setdefault(i * i + j * j, []).append((i, j))
    incomplete = set()
    for d2_ in sorted(ring):  # 가까운 칸부터, 찾은 곳은 멈춤
        near = {g: ['%d,%d' % (int(g.split(',')[0]) + i, int(g.split(',')[1]) + j) for i, j in ring[d2_]]
                for g in land if g not in W and g not in incomplete}
        jobs = sorted({n for ns in near.values() for n in ns if S['wx'].get(n, {}).get('base') != base[0] + base[1]})
        if jobs:
            ok, _, _ = collect(pool, f'바다 칸 찾기(거리² {d2_})', lambda g: vilage(*map(int, g.split(',')), base), jobs)
            S['wx'].update(ok)
            miss = set(jobs) - {g for g, _ in ok}
            incomplete |= {g for g, ns in near.items() if miss & set(ns)}
        for g, ns in near.items():
            hit = next((n for n in ns if has_wave(S['wx'].get(n))), None)
            if hit and g not in incomplete:
                W[g] = hit
    for g in land:
        if g not in W and g not in incomplete:
            W[g] = ''
    if land:
        log('육지 칸 파고:', ', '.join(f'{grids[g][0]} {g}→{W.get(g, "다음에") or "없음"}' for g in land))
    use = set(grids) | set(W.values())
    S['wx'] = {g: v for g, v in S['wx'].items() if g in use}  # 찾느라 받은 칸은 버림

    # 6) 중기 해상예보 (06·18시 발표)
    tm = T - timedelta(minutes=30)
    tmfc = tm.strftime('%Y%m%d') + ('1800' if tm.hour >= 18 else '0600' if tm.hour >= 6 else '')
    if not tmfc.endswith('00'):
        tmfc = (tm - timedelta(days=1)).strftime('%Y%m%d') + '1800'
    empty = []
    for name, reg in MID_SEA.items():
        if S['mid'].get(reg, {}).get('tmFc') == tmfc:
            continue
        try:
            it = kma('MidFcstInfoService', 'getMidSeaFcst', {'regId': reg, 'tmFc': tmfc}, 'mid', rows=10)
            if it:
                S['mid'][reg] = {'tmFc': tmfc, 'v': it[0]}
            else:
                empty.append((name, reg))
        except Exception as e:
            log('중기', name, e)
    status['mid'] = f'{tmfc}, 빈 응답 {len(empty)}'
    if empty:  # 왜 비었는지 응답 앞부분을 남김
        try:
            log('중기 빈 응답', tmfc, [n for n, _ in empty], get(f'{KMA}/MidFcstInfoService/getMidSeaFcst', {
                'serviceKey': KEY, 'pageNo': 1, 'numOfRows': 10, 'dataType': 'JSON', 'regId': empty[0][1], 'tmFc': tmfc}, 'mid', raw=True)[:300])
        except Exception as e:
            log('중기', e)

    # 10) 물때 나머지 날 (가까운 날부터). 시간이 다 되면 남은 것은 다음 시간에
    status['tide15'] = fill_ext('물때(3~15일째)', days15[2:])

    # ------------------------------------------------ 지점별 파일 쓰기
    obs_ll = {c: (o.get('lat') or S['ll'].get(c, (None,))[0], o.get('lon') or S['ll'].get(c, (None, None))[1])
              for c, o in S['obs'].items()}
    def dist(a, b):
        R, r = 6371, math.pi / 180
        x = math.sin((b[0] - a[0]) * r / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2
        return 2 * R * math.asin(math.sqrt(x))
    stamp = T.strftime('%Y-%m-%d %H:%M')
    for sp in spots:
        c = sp['id']
        me = (sp['lat'], sp['lon'])
        reg = sea_region(*me)
        f = {'id': c, 'name': sp['name'], 'lat': sp['lat'], 'lon': sp['lon'], 'region': reg,
             'updated': stamp, 'ext': S['ext'].get(c, {}), 'curve': S['curve'].get(c, {})}
        # 가까운 관측소 (60km 이내)
        best = None
        for oc, ll in obs_ll.items():
            if ll[0] is None:
                continue
            dd = dist(me, ll)
            if dd <= 60 and (best is None or dd < best[0]):
                best = (dd, oc)
        if best:
            o = dict(S['obs'][best[1]])
            o['km'] = round(best[0], 1); o['code'] = best[1]
            f['obs'] = o
        # 가까운 해양관측부이 (80km 이내)
        best = None
        for bc, o in S['buoy'].items():
            if o.get('lat') is None:
                continue
            dd = dist(me, (o['lat'], o['lon']))
            if dd <= 80 and (best is None or dd < best[0]):
                best = (dd, bc)
        if best:
            o = dict(S['buoy'][best[1]]); o.pop('series', None)
            o['km'] = round(best[0], 1); o['code'] = best[1]
            f['buoy'] = o
        # 기상청 부이: 이름이 같은 곳, 없으면 파고를 잰 가장 가까운 곳 (80km 이내)
        far = sorted((round(dist(me, (o['lat'], o['lon'])), 1), nm) for nm, o in kb.items()
                     if o.get('lat') is not None and o.get('lon') is not None)
        nm = next((n for n, o in kb.items() if n in sp['name'] and o.get('wh') is not None), None)
        if nm:
            f['kbuoy'] = dict(kb[nm], name=nm, km=next((d for d, n in far if n == nm), None))
        else:
            hit = next(((d, n) for d, n in far if d <= 80 and kb[n].get('wh') is not None), None)
            if hit:
                f['kbuoy'] = dict(kb[hit[1]], name=hit[1], km=hit[0])
        # 파도 방향: 방향을 재는 가장 가까운 부이 (50km 이내)
        hit = next(((d, n) for d, n in far if d <= 50 and kb[n].get('wo') is not None), None)
        if hit:
            f['wdir'] = {'d': kb[hit[1]]['wo'], 'name': hit[1], 'km': hit[0], 't': kb[hit[1]]['t']}
        rw = rw_spot(S, c, me, dist)
        if rw:
            f['rw'] = rw
        g = '%d,%d' % latlon_to_grid(*me)
        if g in S['wx']:
            f['wx'] = S['wx'][g]
            if not has_wave(f['wx']):  # 육지 칸의 0.0m는 쓰지 않음: 바다 칸 파고로, 없으면 빈 값
                sea = {h[0]: h[7] for h in S['wx'].get(S['wave'].get(g), {}).get('h', [])}
                f['wx'] = dict(f['wx'], h=[h[:7] + [sea.get(h[0])] for h in f['wx']['h']])
        reg_id = MID_SEA.get(reg)
        if reg_id in S['mid']:
            f['mid'] = S['mid'][reg_id]
        f['words'] = warn_words(*me)
        json.dump(f, open(os.path.join(a.out, 'st', c + '.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

    rw = S.get('rw')
    if rw and not rw.get('pruned') and len(rw.get('map', {})) >= len(spots):  # 칸을 다 고른 뒤에는 쓰는 칸만 남김 (저장 크기)
        use = {(m[0], m[1]) for m in rw['map'].values() if m}
        for src, key in (('s', 'S'), ('l', 'L')):
            rw[key] = {e: {k: v for k, v in z.items() if (src, k) in use} for e, z in rw[key].items()}
        rw['pruned'] = 1

    index = {'updated': stamp, 'spots': spots, 'warn': warn, 'typhoon': typh, 'status': status,
             'calls': CALLS, 'source': '국립해양조사원 · 기상청 (공공누리 제1유형)'}
    json.dump(index, open(os.path.join(a.out, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    S.pop('tw_codes_tmp', None)
    json.dump(S, open(st_path, 'w'), ensure_ascii=False, separators=(',', ':'))
    log('완료', stamp, f'{time.monotonic() - START:.0f}초', json.dumps(status, ensure_ascii=False), 'API 호출', json.dumps(CALLS))
    with open(os.path.join(a.out, 'log.txt'), 'w') as fh:
        fh.write('\n'.join(LOG[-200:]))


out_ll = {}
if __name__ == '__main__':
    main()
