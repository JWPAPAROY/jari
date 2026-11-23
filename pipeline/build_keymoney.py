"""서울시 2023 상가임대차 실태조사(145개 상권, 1층 점포당 권리금)를 jari 상권에 연결.

입력
- data/keymoney/seoul_2023_survey.csv : 보고서 p27~28 표를 옮겨 적은 것 (단위 만 원)
- data/out/area.csv                   : jari 상권(서울시 상권 영역 1,650개)
출력
- data/keymoney/seoul_2023_points.csv : 조사 상권 이름 → 좌표 (브이월드 장소 검색, 캐시 겸 검수용)
- data/out/area_keymoney.csv          : jari 상권 코드별로 가장 가까운 조사 상권과 권리금

연결 규칙: 조사 상권 좌표가 jari 상권 다각형 안에 있거나(거리 0), jari 상권 중심이 조사 상권 좌표에서
LINK_M 미터 안이면 연결. 본이름이 같으면 NAME_M 미터까지, 거리보다 우선. 그 외엔 가장 가까운 것.
구 경계는 보지 않고, 관광특구·전통시장은 연결하지 않는다.
조사는 '상권 핵심 거리의 1층 점포'라서 멀리 퍼뜨리지 않는다.

사용: python -I pipeline/build_keymoney.py
"""
import csv, json, math, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SURVEY = f'{ROOT}/data/keymoney/seoul_2023_survey.csv'
POINTS = f'{ROOT}/data/keymoney/seoul_2023_points.csv'
AREA = f'{ROOT}/data/out/area.csv'
OUT = f'{ROOT}/data/out/area_keymoney.csv'
LINK_M = 400
NAME_M = 800   # 이름이 같은 상권은 조금 더 멀어도 연결


def norm(s):
    return re.sub(r'[\s.·]', '', s)


def base(s):
    """괄호와 'N번'을 뗀 본이름: '명동역(명동재미로)'→'명동역', '홍대입구역(홍대)'→'홍대입구역'."""
    return norm(re.sub(r'\d+번$', '', re.sub(r'\([^)]*\)', '', s).strip()))
csv.field_size_limit(10**9)


def key(env, path):
    v = os.environ.get(env)
    if v: return v.strip()
    p = os.path.expanduser(path)
    return open(p, encoding='utf-8').read().strip() if os.path.exists(p) else None


VW = key('VWORLD_KEY', '~/.secrets/vworld-key.txt')


def get_json(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception:
            if i == tries - 1: raise
            time.sleep(1 + i)


# 이름만으로는 엉뚱한 곳이 잡히거나 못 찾는 상권: 검색어 지정 (2026-11-22 검수)
OVERRIDE = {
    '구로디지털단지역역': ['구로디지털단지역'],
    '한양대 앞 상점가': ['한양대역', '한양대학교'],
    '방이동먹자골목': ['방이동 먹자골목'],
    '해방촌 남동측': ['해방촌오거리', '해방촌'],
    '황학동주방가구거리': ['황학동 주방거리', '신당동 주방', '동묘앞역'],
    '잠실새내역(신천)': ['잠실새내역'],
    '서촌': ['통인시장'],
    '북촌': ['북촌한옥마을', '가회동'],
    '녹두거리(대학동)': ['녹두거리', '대학동 고시촌', '서원동'],
}


def queries(gu, name):
    """검색어 후보: 원래 이름 → 괄호 안 → 괄호 밖 → 'N번' 떼기."""
    if name in OVERRIDE: return [f'{gu} {q}' for q in OVERRIDE[name]]
    out = []
    inner = re.findall(r'\(([^)]*)\)', name)
    outer = re.sub(r'\([^)]*\)', '', name).strip()
    base = re.sub(r'\s*\d+번$', '', outer).strip()
    for q in [name, *inner, outer, base]:
        q = q.replace('.', ' ').strip()
        if q and q not in out: out.append(q)
    return [f'{gu} {q}' for q in out]


def search(q):
    p = {'service': 'search', 'request': 'search', 'version': '2.0', 'size': '10', 'page': '1',
         'query': q, 'type': 'place', 'format': 'json', 'errorformat': 'json', 'key': VW}
    d = get_json('https://api.vworld.kr/req/search?' + urllib.parse.urlencode(p))['response']
    if d.get('status') != 'OK': return []
    return d['result']['items']


def geocode(gu, name):
    for q in queries(gu, name):
        items = [it for it in search(q) if gu in (it.get('address', {}).get('road', '') + it.get('address', {}).get('parcel', ''))]
        if items:
            # 역 이름이면 지하철역 분류를 먼저
            items.sort(key=lambda it: 0 if ('역' in name and '지하철' in it.get('category', '')) else 1)
            it = items[0]
            return float(it['point']['y']), float(it['point']['x']), q, it.get('title', ''), it.get('category', '')
        time.sleep(0.2)
    return None


def dist_m(a, b, c, d):
    k = math.pi / 180
    x = (d - b) * k * math.cos((a + c) / 2 * k)
    y = (c - a) * k
    return 6371000 * math.hypot(x, y)


def inside(lat, lon, rings):
    # geojson polygon/multipolygon 좌표 [lon,lat]
    polys = rings if rings and isinstance(rings[0][0][0], list) else [rings]
    for poly in polys:
        ring = poly[0]; hit = False
        for i in range(len(ring)):
            x1, y1 = ring[i - 1]; x2, y2 = ring[i]
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                hit = not hit
        if hit: return True
    return False


def main():
    survey = list(csv.DictReader(open(SURVEY, encoding='utf-8')))
    cache = {}
    if os.path.exists(POINTS):
        for r in csv.DictReader(open(POINTS, encoding='utf-8')):
            cache[(r['gu'], r['name'])] = r
    if not VW and len(cache) < len(survey):
        sys.exit('VWORLD_KEY 없음, 좌표 캐시도 부족')

    pts = []
    for s in survey:
        k = (s['gu'], s['name'])
        if k not in cache:
            g = geocode(*k)
            cache[k] = {'gu': k[0], 'name': k[1], 'lat': g[0] if g else '', 'lon': g[1] if g else '',
                        'query': g[2] if g else '', 'matched': g[3] if g else '', 'category': g[4] if g else ''}
        pts.append({**s, **{f: cache[k][f] for f in ('lat', 'lon', 'query', 'matched', 'category')}})
    with open(POINTS, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['gu', 'name', 'lat', 'lon', 'query', 'matched', 'category'])
        w.writeheader(); [w.writerow(cache[(s['gu'], s['name'])]) for s in survey]
    miss = [p['name'] for p in pts if not p['lat']]
    print(f'좌표 {len(pts) - len(miss)}/{len(pts)}', '못 찾음:', miss)

    areas = list(csv.DictReader(open(AREA, encoding='utf-8')))
    rows, used = [], set()
    for a in areas:
        geom = json.loads(a['geom']); alat, alon = float(a['lat']), float(a['lon'])
        # 관광특구는 범위가 너무 넓고, 전통시장은 조사 대상(거리 1층 상가)과 성격이 달라 연결하지 않음
        if a['kind'] in ('관광특구', '전통시장'): continue
        best = None
        for p in pts:
            # 구 경계는 보지 않음: 강남역·사당역처럼 조사 상권과 jari 상권의 소속 구가 다른 경우가 있음
            if not p['lat']: continue
            plat, plon = float(p['lat']), float(p['lon'])
            d = dist_m(alat, alon, plat, plon)
            if inside(plat, plon, geom): d = min(d, 0)
            # 이름이 같은 상권(예: '명동역(명동재미로)', '은마아파트')은 거리보다 우선
            same = base(a['name']) == base(p['name'])
            lim = NAME_M if same else LINK_M
            rank = (0 if same else 1, d)
            if d <= lim and (best is None or rank < best[0]): best = (rank, p)
        if best:
            (_, d), p = best; used.add(p['name'])
            rows.append({'code': a['code'], 'area_name': a['name'], 'survey_name': p['name'], 'gu': p['gu'],
                         'keymoney': p['keymoney'], 'deposit': p['deposit'], 'facility': p['facility'],
                         'dist_m': round(d)})
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['code', 'area_name', 'survey_name', 'gu', 'keymoney', 'deposit', 'facility', 'dist_m'])
        w.writeheader(); w.writerows(rows)
    unused = [p['name'] for p in pts if p['lat'] and p['name'] not in used]
    print(f'jari 상권 {len(rows)}/{len(areas)}곳 연결, 조사 상권 {len(used)}/{len(pts)}개 사용')
    print('어느 jari 상권에도 안 붙은 조사 상권:', unused)


if __name__ == '__main__':
    main()
