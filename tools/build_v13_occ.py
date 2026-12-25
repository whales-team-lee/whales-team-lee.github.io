"""새 맵 V1.3 가림(앞뒤) 처리용 물체 목록
캐릭터가 건물·나무·가로등 등의 '뒤'에 있을 때 그 물체를 캐릭터 위에 다시 그려 가린다.
맵 그림에 이미 그려진 물체를 따로 잘라 둔 그림(m13/occ/*.webp)과 바닥 상자(box, 게임 칸 u)를 쓴다.

1) spec : python3 -I tools/build_v13_occ.py spec <WHALES_Resort_Final> <출력 occ_spec.json>
          → 그릴 SVG 요소 id, 종류(k), 바닥 상자
2) 그림 : tools/v13_occ_render.html 을 clean.svg·occ_spec.json 과 같은 로컬 서버에 두고 열면
          요소마다 2배로 그려 occ_<번호>.webp 와 occ_boxes.json(맵 px 위치) 을 저장 (서버의 /_save/ 로 보냄)
3) build: python3 tools/build_v13_occ.py build <occ_spec.json> <occ_boxes.json> <그림 폴더> <맵 2배 PNG>
          → m13/objects.json, m13/occ/*.webp  (Pillow 필요)
          가림 그림은 물체만 따로 그린 그림의 '모양(알파)'에 맵 2배 그림의 '색'을 입혀 만든다.
          그래서 물체 앞에 있는 화분·나무가 맵 그대로 보이고, 겹쳐 그려도 맵과 똑같다 (요가장 유리 지붕만 물체 그림 그대로).
화분(flowerpot)은 가리지 않는다 (2026-12-02 사용자 요청).

종류(k): bld 건물(바닥 상자 기준 앞뒤), front 요가장 앞기둥·난간(상자 앞쪽 밖에 있을 때만 캐릭터가 앞),
         roof 요가장 지붕(안에 들어가면 반투명), tree 작은 물체(바닥 한 점 기준)
"""
import sys, os, json, shutil

U = 2.0
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def box_of(poly, pad=0.0):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return [round((min(xs) - pad) * U, 3), round((max(xs) + pad) * U, 3), round((min(ys) - pad) * U, 3), round((max(ys) + pad) * U, 3)]


def pt_box(c, r=0.3):
    return [round((c[0] - r) * U, 3), round((c[0] + r) * U, 3), round((c[1] - r) * U, 3), round((c[1] + r) * U, 3)]


def spec(src, out):
    J = lambda p: json.load(open(os.path.join(src, p)))
    M = J('01_Final_Map/WHALES_Resort_V1.3.json')
    co = {o['id']: o for o in J('03_Props/04_Metadata/Interactions/collision_areas.json')['obstacles']}
    L = []
    # 건물: 벽 바닥 + 기단(0.25m)
    BLD = {'placed-classroom': 'classroom', 'placed-shop_gear': 'shop_gear',
           'placed-information_kiosk': 'lodging_portal', 'placed-shop_2': 'shop_2'}
    for el, oid in BLD.items():
        L.append({'el': el, 'k': 'bld', 'box': box_of(co[oid]['polygonM'][0]['outer'], 0.25)})
    # 오락실 (2026-12-08, 공사 중 건물 자리): tools/build_v13.py ARCADE_O, 몸 8.4 × 6.5 m
    L.append({'el': 'placed-arcade', 'k': 'bld', 'box': box_of([[181.8, 131.0], [190.2, 137.5]], 0.25)})
    # 파트너샵 (2026-12-08): 공사 중 1층 건물을 옮김 (tools/build_v13.py PSHOP_O, 8.4 m 네모), 입간판도 새 자리
    L.append({'el': 'placed-construction_yoga', 'k': 'bld', 'box': box_of([[129.5, 183.5], [137.9, 191.9]], 0.25)})
    L.append({'el': 'construction-a-frame-pshop', 'k': 'tree', 'box': pt_box((139.2, 187.7))})
    # 아쿠아빌라 (2026-12-08): 푸드코트 옆 숙소 길 끝 앞, 땅 기단 187.8~200.2 × 164.4~176.8 m (tools/build_v13.py AQUA_BOX)
    L.append({'el': 'placed-aquavilla', 'k': 'bld', 'box': box_of([[204.8, 156.3], [217.2, 168.7]])})   # 2026-12-16 공동구매 샵 오른쪽 같은 줄
    L.append({'el': 'placed-groupbuy', 'k': 'bld', 'box': box_of([[187.0, 156.5], [199.0, 168.5]])})   # 공동구매 샵 (tools/build_v13.py GBUY_BOX)
    # 버디 매칭방 (2026-12-17, tools/build_buddy.py 치수): 안으로 걸어 들어가므로 나눔. 지붕은 맵 바탕에 없고 따로 그림. 간판 자리는 벤치로 잡음(앉은 얼굴을 가리지 않게)
    BO = (106.75, 154.8)
    for n, k, x0, y0, x1, y1 in (('wall', 'bld', .9, 1.2, 1.1, 9.2), ('bench1', 'tree', 3.73, 2.0, 4.45, 4.4), ('bench2', 'tree', 3.73, 5.9, 4.45, 8.3),
                                 ('post1', 'tree', 5.4, 1.2, 5.6, 1.4), ('post2', 'tree', 5.4, 9.0, 5.6, 9.2), ('sign', 'tree', 3.73, 3.8, 4.4, 6.6),
                                 ('roof', 'roof', .6, .9, 5.9, 9.5), ('board', 'tree', 7.1, -.35, 7.3, 1.45)):
        L.append({'el': 'buddy-' + n, 'k': k, 'box': box_of([[BO[0] + x0, BO[1] + y0], [BO[0] + x1, BO[1] + y1]])})
    fac = {f['id']: f for f in M['facilities']}
    # 레스토랑: 안으로 걸어 들어갈 수 있어 요가장처럼 나눔 (앞기둥·간판 = front, 유리 지붕 = roof, 탁자·의자·주방·뒤기둥 = 작은 물체)
    rb = box_of(co['restaurant']['polygonM'][0]['outer'], 0.25)
    for el in ('restaurant-front_posts', 'restaurant-sign'):
        L.append({'el': el, 'k': 'front', 'box': rb})
    L.append({'el': 'restaurant-roof', 'k': 'roof', 'box': rb})
    for el in ['restaurant-kitchen', 'restaurant-rear_posts'] + [f'restaurant-table_{t}' for t in range(1, 5)] + [f'restaurant-stool_{t}_{k}' for t in range(1, 5) for k in range(1, 5)]:
        L.append({'el': el, 'k': 'tree', 'box': None})
    for p in fac['snack_bar']['collisionFootprintM']:
        if p['id'] in ('burger', 'coffee'):
            L.append({'el': p['id'] + '-container', 'k': 'bld', 'box': box_of(p['outer'], 0.1)})
    # 요가장: 바닥(데크)은 땅 그림 그대로, 앞기둥·앞난간·간판은 front, 지붕은 roof
    deck = fac['yoga']['pavingRectM']   # [x, y, w, h]
    db = [deck[0] * U, (deck[0] + deck[2]) * U, deck[1] * U, (deck[1] + deck[3]) * U]
    for el in ('yoga-columns_front', 'yoga-rail_front', 'yoga-sign'):
        L.append({'el': el, 'k': 'front', 'box': db})
    L.append({'el': 'yoga-roof', 'k': 'roof', 'box': db})
    # 보트
    for b in fac['dive_boat']['boats']:
        L.append({'el': 'boat-' + b['id'].split('_')[-1], 'k': 'bld', 'box': box_of(b['footprintM'])})
    # 광고판
    for b in M['billboards']:
        L.append({'el': b['id'], 'k': 'bld', 'box': box_of(b['footprintM'][0]['outer'])})
    # 전광판 하나 더 (2026-12-08, tools/build_v13_clean.py BB09)
    BB09 = (77.5, 127.0)
    L.append({'el': 'billboard_09', 'k': 'bld', 'box': box_of([[BB09[0] - 0.45, BB09[1] - 4.1], [BB09[0] + 0.45, BB09[1] + 4.1]])})
    # 작은 물체: 나무·풀, 화분·바위, 가로등·입간판, 깃발 배너, 파라솔, 샤워기, 공사 입간판
    MOVE = {'nature-029': (147.0 - 125.5, 192.0 - 185.8),
    # 2026-12-08 겹친 나무·돌 정비: 야자 줄기에 걸친 돌, 줄기가 겹친 야자를 가까운 빈 잔디로 (tools/build_v13_clean.py 와 같은 값)
    'landscape-045': (0.00, 2.00),   # 166.1,112.3 → 166.1,114.3
    'nature-011': (-0.00, -2.00),   # 169.5,113.9 → 169.5,111.9
    'landscape-035': (-0.57, 1.39),   # 171.0,116.0 → 170.4,117.4
    'landscape-040': (-3.53, -3.53),   # 55.7,117.1 → 52.1,113.6
    'landscape-022': (0.00, 1.50),   # 66.3,117.6 → 66.3,119.1
    'landscape-057': (0.76, -1.85),   # 201.0,142.2 → 201.8,140.3
    'nature-003': (-0.58, -1.39),   # 194.7,189.6 → 194.1,188.2
    'landscape-036': (-1.77, 1.77),   # 197.4,190.8 → 195.6,192.6
    'landscape-039': (-1.77, 1.77),   # 204.0,184.9 → 202.2,186.6
    # 2026-12-09 전광판(BB09)을 길 건너편으로 옮기며 판 자리 야자·가로등을 비킴
    'nature-004': (-3.10, 2.60),   # 76.6,128.9 → 73.5,131.5
    'streetlamp-33': (0.00, -6.00),   # 80.0,129.4 → 80.0,123.4 (판 앞을 가리지 않게 길 따라)
    'nature-016': (-4.40, 2.30),   # 79.4,134.2 → 75.0,136.5 (판 왼쪽 아래 글씨를 가리던 야자)
    'nature-006': (-7.40, 21.40),   # 219.3,164.3 → 211.9,185.7 (2026-12-16 아쿠아빌라 새 자리 앞 수조를 가리던 야자)
    'nature-018': (0.60, 3.00),   # 222.6,171.8 → 223.2,174.8 (아쿠아빌라 앞마당을 가리던 야자)
    'streetlamp-26': (-3.30, 0.00),   # 191.2,176.1 → 187.9,176.1 (2026-12-16 공동구매 샵 진입로 자리라 왼쪽으로)
    # 2026-12-25 사용자: 윈드배너 5·파라솔 4(돗자리·그림자 포함)를 리조트 쪽 잔디 앞으로
    'windbanner-01': (7.00, 10.50),
    'windbanner-04': (2.00, 8.50),
    'windbanner-02': (0.00, 6.00),
    'windbanner-05': (0.00, 5.00),
    'windbanner-03': (7.00, 3.50),
    'beach-set-01-parasol': (13.00, 19.50),
    'beach-set-03-parasol': (4.00, 4.50),
    'beach-set-06-parasol': (0.00, 8.50),
    'beach-set-08-parasol': (0.00, 7.00),
    'burger-a-frame': (-1.00, -2.40),   # 162.0,165.7 → 161.0,163.3 (2026-12-09 탁자·의자와 겹쳐 버거 컨테이너 왼쪽 옆으로)
}   # 옮긴 나무 (tools/build_v13_clean.py TREE_MOVE)
    for n in M['naturePlants'] + [x for x in M['landscaping'] if x['type'] != 'flowerpot'] + M['windbanners']:
        c = n['worldCenterM']
        if n['id'] in MOVE:
            c = (c[0] + MOVE[n['id']][0], c[1] + MOVE[n['id']][1])
        L.append({'el': n['id'], 'k': 'tree', 'box': pt_box(c)})
    for n in M['streetFurniture']:
        if n['type'] == 'beanbag':
            continue
        c = n['worldCenterM']
        if n['id'] in MOVE:
            c = (c[0] + MOVE[n['id']][0], c[1] + MOVE[n['id']][1])
        L.append({'el': n['id'], 'k': 'tree', 'box': pt_box(c)})
    for a in M['beachAmenities']:
        c = a['parasol']['worldCenterM']; m_ = MOVE.get(a['parasol']['id'], (0, 0))
        L.append({'el': a['parasol']['id'], 'k': 'tree', 'box': pt_box((c[0] + m_[0], c[1] + m_[1]))})
    for s in M['outdoorShowers']:
        L.append({'el': s['id'], 'k': 'tree', 'box': pt_box(s['worldCenterM'], 0.2)})
    for s in M['constructionEntranceSigns']:
        L.append({'el': s['svgElementId'], 'k': 'tree', 'box': pt_box(s['worldCenterM'])})
    # 바닥 위치 자료가 없는 것: 그림 아래쪽 가운데를 바닥으로 (그릴 때 계산)
    for el in ('store-windbanner',):
        L.append({'el': el, 'k': 'tree', 'box': None})
    seen = set()
    L = [o for o in L if not (o['el'] in seen or seen.add(o['el']))]
    json.dump(L, open(out, 'w'), ensure_ascii=False)
    print('spec', len(L))


def build(spec_p, boxes_p, imgdir, mapimg):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    MAPI = Image.open(mapimg).convert('RGB')
    L = json.load(open(spec_p))
    B = json.load(open(boxes_p))      # el -> [x, y, w, h] 맵 px (2배 그림 기준 아님)
    OX, OY = 2052, 4
    outdir = os.path.join(ROOT, 'm13', 'occ')
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    objs = []
    for i, o in enumerate(L):
        if o['el'] not in B:
            print('그림 없음', o['el'])
            continue
        x, y, w, h = B[o['el']]
        box = o['box']
        if box is None:     # 그림 아래 가운데 → 땅 좌표(u)
            a, b = (x + w / 2 - OX) / 16, (y + h - 4 - OY) / 8
            cx, cy = (a + b) / 2, (b - a) / 2
            box = [round(cx - .6, 3), round(cx + .6, 3), round(cy - .6, 3), round(cy + .6, 3)]
        name = f'o{i:03d}.webp'
        src = Image.open(os.path.join(imgdir, f'occ_{i:03d}.webp')).convert('RGBA')
        if o['k'] == 'roof':
            src.save(os.path.join(outdir, name), quality=88, method=6)
            if o['el'] == 'buddy-roof':     # 맵 바탕에 없는 지붕을 전체 지도 그림에 얹음
                ovp = os.path.join(ROOT, 'm13', 'overview.webp')
                ov = Image.open(os.environ.get('OV_PNG', ovp)).convert('RGB')
                s8 = src.resize((round(src.width / 8), round(src.height / 8)), Image.LANCZOS)
                ov.paste(s8, (round(x / 4), round(y / 4)), s8)
                ov.save(ovp, quality=80, method=6)
        else:   # 모양은 물체 그림, 색은 맵 그림
            crop = MAPI.crop((x * 2, y * 2, x * 2 + src.width, y * 2 + src.height)).convert('RGBA')
            crop.putalpha(src.getchannel('A'))
            crop.save(os.path.join(outdir, name), quality=88, method=6)
        objs.append({'el': o['el'], 'k': o['k'], 'x': round(x, 2), 'y': round(y, 2), 'w': round(w, 2), 'h': round(h, 2), 'box': box, 'src': 'm13/occ/' + name})
    # 그리는 순서: 바닥 상자의 앞쪽 끝(x1+y1)이 작은 것부터 (뒤 → 앞)
    # 요가장 지붕은 같은 상자의 앞기둥·간판보다 먼저 (간판이 유리에 덮여 흐려지지 않게)
    objs.sort(key=lambda o: (o['box'][1] + o['box'][3], 0 if o['k'] == 'roof' else 1, o['box'][0] + o['box'][2]))
    for j, o in enumerate(objs):
        o['i'] = 10000 + j          # 옛 광고판 번호(AD_SPR)와 겹치지 않게
    json.dump({'objects': objs, 'atlas': [], 'images': {}}, open(os.path.join(ROOT, 'm13', 'objects.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print('objects', len(objs))


if __name__ == '__main__':
    if sys.argv[1] == 'spec':
        spec(sys.argv[2], sys.argv[3])
    else:
        build(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
