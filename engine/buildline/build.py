"""Build the Line: a page where people draw new rapid transit lines and see who gains access, docs/<city>/<path>/.

Usage: python3 engine/buildline/build.py <city>

Writes index.html (page.html filled in) and data.json, which holds everything the page scores with:
  - points: the origin points of the map's transit-to-hub run (cities/<city>/<times>, r5py, about 400 m apart), each
    with its neighbourhood, its share of that neighbourhood's people, its r5py minutes to the hub, and the surface
    routes it can walk to (route, nearest stop, walk minutes);
  - lines: today's rapid transit lines (subway_lines / subway_stations) and the lines being built
    (construction.geojson), each with its stations in order along the line;
  - routes: every bus and streetcar route with its stops and its typical wait in the morning (raw/surface/);
  - nbhd: each neighbourhood's name and population (nbhd_profiles.json).
The page does the routing in the browser (engine/buildline/page.html), so a drawn station scores at once.
The engine names no city; the words, the hub, the speeds and the costs are in cities/<city>/buildline.json."""
import json, math, os, re, sys
from collections import defaultdict

from shapely.geometry import shape, Point
from shapely.ops import linemerge, unary_union

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'engine'))
from theme import SCRIPT as THEME_SCRIPT, css as theme_css   # noqa: E402

city = sys.argv[1] if len(sys.argv) > 1 else sys.exit('usage: build.py <city>')
CITY = os.path.join(ROOT, 'cities', city)
DOCS = os.path.join(ROOT, 'docs', city)
cfg = json.load(open(os.path.join(CITY, 'buildline.json'), encoding='utf-8'))
OUT = os.path.join(DOCS, cfg['path'])
M = cfg['model']


def load(*p):
    return json.load(open(os.path.join(*p), encoding='utf-8'))


def metres(a, b):
    """Straight-line distance in metres between two [lon, lat] points (equirectangular, fine at city scale)."""
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * k, a[1] - b[1]) * 111320


def r5(x):
    return round(x, 5)


# Neighbourhoods and their people.
nb_fc = load(DOCS, 'data', 'neighbourhoods.geojson')['features']
prof = load(DOCS, 'data', 'nbhd_profiles.json')
nbhd, polys = [], []
for f in nb_fc:
    code = str(f['properties']['code'])
    p = prof.get(code, {})
    nbhd.append({'code': code, 'name': f['properties']['name'], 'pop': p.get('pop', 0), 'tr': p.get('transitPct')})
    polys.append(shape(f['geometry']))

# Origin points from the r5py run, placed in their neighbourhood.
times = load(CITY, cfg['times'])
pts = []
for lon, lat, mins in times['points']:
    pt = Point(lon, lat)
    i = next((j for j, g in enumerate(polys) if g.contains(pt)), None)
    if i is None:
        i = min(range(len(polys)), key=lambda j: polys[j].distance(pt))
    pts.append([lon, lat, i, mins])
per = defaultdict(int)
for p in pts:
    per[p[2]] += 1
empty = [nbhd[i]['name'] for i in range(len(nbhd)) if not per[i]]
if empty:
    print('  no points in', empty)

# Rapid transit lines with their stations in order.
def ordered(geom, stations):
    line = geom if geom.geom_type == 'LineString' else linemerge(geom)
    if line.geom_type != 'LineString':                      # pieces that don't join: take the longest
        line = max(line.geoms, key=lambda g: g.length)
    out = sorted(stations, key=lambda s: line.project(Point(s[1], s[2])))
    return [[n, r5(x), r5(y)] for n, x, y in out], [[r5(x), r5(y)] for x, y in line.coords]


lines = []
stn = load(DOCS, 'data', 'subway_stations.geojson')['features']
for f in load(DOCS, 'data', 'subway_lines.geojson')['features']:
    lid = f['properties']['line']
    if lid not in cfg['lines']:
        continue
    st = [(s['properties']['name'], *s['geometry']['coordinates']) for s in stn if lid in s['properties']['lines']]
    stations, coords = ordered(shape(f['geometry']), st)
    lines.append({'id': lid, 'name': f['properties']['name'], 'short': lid, 'color': f['properties']['color'],
                  'building': False, 'stations': stations, 'coords': [coords], **cfg['lines'][lid]})
con = load(DOCS, 'data', 'construction.geojson')['features']


def chain(st):
    """Stations in order along a line whose drawn geometry is in pieces: start at one end of the longest gap
    between any two stations, then always step to the nearest station not yet taken."""
    a = max(st, key=lambda s: max(metres(s[1:], t[1:]) for t in st))
    out, rest = [a], [s for s in st if s is not a]
    while rest:
        n = min(rest, key=lambda s: metres(out[-1][1:], s[1:]))
        out.append(n); rest.remove(n)
    return out


for f in con:
    p = f['properties']
    if p.get('part') or p['id'] not in cfg['lines']:
        continue
    g = shape(f['geometry'])
    st = [(s['properties']['name'], *s['geometry']['coordinates']) for s in con
          if s['properties'].get('part') == 'station' and s['properties']['id'] == p['id']]
    # Where it meets today's network at an end (Kennedy, Mount Dennis): today's stations on its path with none of its
    # own stops within a kilometre. (Interchanges in the middle, like Osgoode, already have a stop of their own.)
    for s in stn:
        x, y = s['geometry']['coordinates']
        if g.distance(Point(x, y)) * 111320 < 400 and all(metres((x, y), t[1:]) > 1000 for t in st):
            st.append((s['properties']['name'], x, y))
    pieces = list(getattr(g, 'geoms', [g]))
    lines.append({'id': p['id'], 'name': p['name'], 'short': p.get('short', p['name']), 'color': p['color'],
                  'building': True, 'opens': p.get('opens', ''), 'stations': [[n, r5(x), r5(y)] for n, x, y in chain(st)],
                  'coords': [[[r5(x), r5(y)] for x, y in q.coords] for q in pieces], **cfg['lines'][p['id']]})

# Each of today's stations gets its real trip to the hub, read off the r5py run: the median, over the points within
# a short walk of it, of their minutes less the walk. The page starts its own routing from these, so a new line that
# joins today's network inherits real times rather than the model's rougher ones.
hub = cfg['hub']['lonlat']
for l in lines:
    if l['building']:
        continue
    for s_ in l['stations']:
        if metres(s_[1:3], hub) < M['mergeM']:
            s_.append(0); continue
        v = sorted(p[3] - metres(p, s_[1:3]) * M['detour'] / M['walkMPerMin'] for p in pts
                   if p[3] is not None and metres(p, s_[1:3]) < 500)
        if v:
            s_.append(round(max(0, v[len(v) // 2]), 1))

# Bus and streetcar routes: stops, and the typical wait (half the gap between trips) in the morning hour.
surface = load(CITY, 'raw', 'surface', 'routes.json')['routes']
stops = load(CITY, 'raw', 'surface', 'stops.json')['stops']
by_route = defaultdict(list)
for sid, name, lon, lat, rts, *_ in stops:
    for r in rts:
        by_route[r].append([r5(lon), r5(lat)])
routes = []
for r in surface:
    h = M['busHour']
    tph = max((r.get('wk', {}).get(d, [0] * 30)[h] for d in ('0', '1')), default=0)
    if not tph or r['id'] not in by_route:
        continue
    routes.append({'n': r['short'], 'name': r['long'], 'wait': round(min(15, 30 / tph), 1), 'stops': by_route[r['id']]})

# Which routes each point can walk to: the nearest stop of each within a few minutes' walk.
reach = M['busStopWalkMin'] * M['walkMPerMin'] / M['detour']
cell = 0.01
grid = defaultdict(list)
for ri, r in enumerate(routes):
    for si, s in enumerate(r['stops']):
        grid[(int(s[0] / cell), int(s[1] / cell))].append((ri, si))
for p in pts:
    best = {}
    gx, gy = int(p[0] / cell), int(p[1] / cell)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for ri, si in grid.get((gx + dx, gy + dy), ()):
                d = metres(p, routes[ri]['stops'][si])
                if d <= reach and (ri not in best or d < best[ri][1]):
                    best[ri] = (si, d)
    p.append([[ri, si, round(d * M['detour'] / M['walkMPerMin'], 1)] for ri, (si, d) in sorted(best.items())])

# The main streets, cut at every crossing, so the page can route a drawn line along them (lines usually run under
# or beside an arterial). Kept as plain pieces; the page joins them where their ends meet.
art = [shape(f['geometry']) for f in load(DOCS, 'data', 'streets.geojson')['features'] if f['properties'].get('cls') == 'major']
noded = unary_union(art)
art_pieces = [[[r5(x), r5(y)] for x, y in g.coords] for g in getattr(noded, 'geoms', [noded]) if g.length > 0]

DATA = {
    'hub': cfg['hub'], 'model': M, 'kinds': cfg['kinds'], 'costs': cfg['costs'], 'service': cfg['service'],
    'ridership': {k: v for k, v in cfg['ridership'].items() if k not in ('_about', 'sources')},
    'timesAsOf': times.get('departure', '')[:10],
    'nbhd': [{'name': n['name'], 'pop': n['pop'], 'pts': per[i], 'tr': n['tr']} for i, n in enumerate(nbhd)],
    'points': [[r5(p[0]), r5(p[1]), p[2], p[3], p[4]] for p in pts],
    'lines': lines, 'routes': routes, 'arterials': art_pieces,
}
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'data.json'), 'w', encoding='utf-8') as f:
    json.dump(DATA, f, separators=(',', ':'), ensure_ascii=False)

page = cfg['page']
cost_src = ''.join(f'<li><a href="{u}">{t}</a></li>' for t, u in cfg['costs']['sources'] + cfg['ridership']['sources'])
rep = {
    'title': page['title'], 'city': page['city'], 'short': page['short'], 'description': page['description'],
    'robots': '<meta name="robots" content="noindex">' if cfg.get('unlisted') else '',
    'canonical': f'https://layers.city/{city}/{cfg["path"]}/',
    'citySlug': city, 'costSources': cost_src, 'costAsOf': cfg['costs']['asOf'], 'hubName': cfg['hub']['name'],
    'themeScript': THEME_SCRIPT, 'themeCss': theme_css(['{--water:#1B2A33;--edge:#4A4F57;--outside:#1A1C20}']),
}
html = open(os.path.join(ROOT, 'engine', 'buildline', 'page.html'), encoding='utf-8').read()
for k, v in rep.items():
    html = html.replace('{{' + k + '}}', v)
left = re.findall(r'\{\{\w+\}\}', html)
if left:
    sys.exit(f'page.html: unfilled {left}')
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(html)
n_links = sum(len(p[4]) for p in pts)
print(f'{city}: {len(pts)} points, {len(lines)} lines, {len(routes)} surface routes ({n_links} point-route links) '
      f'-> docs/{city}/{cfg["path"]}/ (data.json {os.path.getsize(os.path.join(OUT, "data.json")) // 1024} KB)')
