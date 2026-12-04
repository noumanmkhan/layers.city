"""The place lookup page, docs/hyderabad/lookup/: search a place (or drop a pin) and see its district, revenue division,
mandal and revenue village, with what it's also called and what's nearby. Run by run.sh after build.py.

Writes:
- docs/hyderabad/lookup/index.html, from lookup/page.html and lookup.json (words, the Google Maps key);
- docs/hyderabad/lookup/names.json: the checked colloquial names by LGD village code, and Hyderabad district's revenue
  villages by mandal, which the page matches against Google's address to suggest a village there (marked approximate:
  no village map of Hyderabad district is published).
The page reads the map's own published files for the shapes (villages, divisions, PIN codes, known-as names, landmarks)
and lookup/mandals.geojson (every mandal whole, from build.py via run.sh)."""
import csv, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
OUT = os.path.join(ROOT, 'docs', 'hyderabad', 'lookup')
os.makedirs(OUT, exist_ok=True)
CFG = json.load(open(os.path.join(HERE, 'lookup.json'), encoding='utf-8'))
norm = lambda s: re.sub(r'[^a-z]', '', (s or '').lower())

# The LGD spreadsheet (raw/revenue_villages.csv, a copy of the project's revenue-villages sheet). Only colloquial names
# Claude checked by hand are published; the Gemini ones are unchecked.
rows = list(csv.DictReader(open(os.path.join(HERE, 'raw', 'revenue_villages.csv'), encoding='utf-8')))
mandals = json.load(open(os.path.join(OUT, 'mandals.geojson'), encoding='utf-8'))['features']
hyd_m = {norm(f['properties']['name']): f['properties']['name'] for f in mandals if f['properties']['district'] == 'Hyderabad'}
ALIAS = {'tirumalgiri': 'Tirumalagiri', 'asifnagar': 'Asif Nagar'}
colloquial, hyd, hyd_codes = {}, {}, {}
for r in rows:
    code = r['LGD village code']
    if r['Colloquial / local name'] and r['Colloquial name source'].startswith('Claude') and code:
        colloquial[code] = r['Colloquial / local name']
    if r['District'] == 'Hyderabad':
        m = hyd_m.get(norm(r['Mandal (sub-district)'])) or ALIAS.get(norm(r['Mandal (sub-district)']))
        if not m: sys.exit('lookup: no map mandal for %r' % r['Mandal (sub-district)'])
        name = re.sub(r'\s*\((Ct|Og)\)$', '', r['Village']).strip()
        if name not in hyd.setdefault(m, []): hyd[m].append(name)
        if code: hyd_codes[code] = [name, m]
# Area names people search for that aren't revenue units (Banjara Hills, Kondapur's colonies): OpenStreetMap's suburbs,
# neighbourhoods, localities and towns inside the four districts, for the tree's search. Villages and hamlets are left
# out: the revenue villages cover those.
from shapely.geometry import shape, Point
from shapely.ops import unary_union
from shapely.prepared import prep
area = prep(unary_union([shape(f['geometry']) for f in mandals]).buffer(0.002))
places, seen = [], set()
for e in json.load(open(os.path.join(HERE, 'raw', 'osm_places.json'), encoding='utf-8'))['elements']:
    t = e.get('tags', {}); n = (t.get('name:en') or t.get('name') or '').strip()
    if t.get('place') not in ('suburb', 'neighbourhood', 'locality', 'town', 'quarter') or not n or 'lon' not in e: continue
    k = (n.lower(), round(e['lon'], 2), round(e['lat'], 2))
    if k in seen or not area.contains(Point(e['lon'], e['lat'])): continue
    seen.add(k); places.append([n, round(e['lon'], 5), round(e['lat'], 5)])
places.sort()
json.dump(places, open(os.path.join(OUT, 'places.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
print('lookup: %d area names for the tree search' % len(places))
json.dump({'colloquial': colloquial, 'hydVillages': hyd, 'hydCodes': hyd_codes}, open(os.path.join(OUT, 'names.json'), 'w', encoding='utf-8'),
          separators=(',', ':'), ensure_ascii=False)

# House numbers (raw/house_numbers.json, from fetch_house_numbers.py): GHMC's polling-station lists give each stretch of a
# ward-block's house numbers a locality. Each locality is placed on a place of the same name inside its assembly
# constituency (2018 map, widened 1.5 km): an OpenStreetMap area name (osm_places.json, osm_city_names.json), a known-as
# name or one of GHMC's 2022 wards, or failing those what Nominatim found for it (nominatim_localities.json), so the page can name its district, division and mandal; the PIN code there tells
# Secunderabad's numbers from the old city's where both use the same block. The page places a locality with no match at
# its block's nearest placed neighbour.
HN = json.load(open(os.path.join(HERE, 'raw', 'house_numbers.json'), encoding='utf-8'))
hloose = lambda s: re.sub(r'(.)\1+', r'\1', norm(s).replace('gooda', 'guda').replace('palli', 'pally').replace('ee', 'i').replace('oo', 'u'))
pts = {}
for e in json.load(open(os.path.join(HERE, 'raw', 'osm_places.json'), encoding='utf-8'))['elements']:
    t = e.get('tags', {})
    for n in {t.get('name:en'), t.get('name')} - {None}:
        if 'lon' in e: pts.setdefault(hloose(n), []).append((e['lon'], e['lat']))
for n, x, y in json.load(open(os.path.join(HERE, 'raw', 'osm_city_names.json'), encoding='utf-8')):
    pts.setdefault(hloose(re.sub(r'^Ward \d+\s*', '', n)), []).append((x, y))
for f in json.load(open(os.path.join(ROOT, 'docs', 'hyderabad', 'data', 'knownas.geojson'), encoding='utf-8'))['features']:
    pts.setdefault(hloose(f['properties']['name']), []).append(tuple(f['geometry']['coordinates']))
for f in json.load(open(os.path.join(HERE, 'raw', 'oc_ghmc_wards_2022.geojson'), encoding='utf-8'))['features']:
    p = shape(f['geometry']).representative_point()
    pts.setdefault(hloose(f['properties']['ward'].split('-', 1)[-1]), []).append((p.x, p.y))
acs = {hloose(f['properties']['ASSEMBLY_N']): shape(f['geometry']) for f in json.load(open(os.path.join(HERE, 'raw', 'oc_ac_hyd_rr.geojson'), encoding='utf-8'))['features']}
acs[hloose('Yakuthpura')] = acs[hloose('Yakutpura')]
GEOF = os.path.join(HERE, 'raw', 'nominatim_localities.json')
GEO = json.load(open(GEOF, encoding='utf-8')) if os.path.exists(GEOF) else {}
pins = [(prep(shape(f['geometry'])), f['properties']['pin']) for f in json.load(open(os.path.join(ROOT, 'docs', 'hyderabad', 'data', 'pincodes.geojson'), encoding='utf-8'))['features']]
def place(name, ac):
    """A point for a polling-station locality: its first comma part ("Hafeez Baba Nagar, Opp MCH Community Hall"), then without
    a trailing "slum", "colony" or "X road"; the candidate inside the constituency nearest its middle."""
    area = acs[hloose(HN['constituencies'][str(ac)])]; near = prep(area.buffer(0.014)); mid = area.centroid
    first = re.split(r'[,:(]| near | opp', name, flags=re.I)[0]
    for k in (first, re.sub(r'\s+(slum|colony|x\s*-?\s*road|main road|road)$', '', first, flags=re.I)):
        c = [p for p in pts.get(hloose(k), []) if near.contains(Point(p))]
        if c: return min(c, key=lambda p: Point(p).distance(mid))
    c = [tuple(p) for p in GEO.get(first.strip(), []) if near.contains(Point(p))]
    return min(c, key=lambda p: Point(p).distance(mid)) if c else None
locs, lidx, blocks = [], {}, {}
for ac, ps, name, fr, to in HN['rows']:
    if (ac, name) not in lidx:
        at = place(name, ac); pin = next((n for g, n in pins if at and g.contains(Point(at))), None)
        lidx[(ac, name)] = len(locs); locs.append([name, [round(at[0], 5), round(at[1], 5)] if at else None, pin])
    # from and to pair up in order; a from with no to is that house alone (with its sub-numbers); a to in another block
    # (or "end of block") runs to the end of the block, written as ''.
    fr = [a for a in fr if a != 'END']
    for a, b in zip(fr, to + [None] * (len(fr) - len(to))):
        w, b_, rest = a.split('-', 2); key = w + '-' + b_
        end = rest if b is None else '' if b == 'END' or '-'.join(b.split('-', 2)[:2]) != key else b.split('-', 2)[2]
        blocks.setdefault(key, []).append([ac, ps, lidx[(ac, name)], rest, end])
json.dump({'constituencies': HN['constituencies'], 'missing': HN['missing'], 'localities': locs, 'blocks': blocks},
          open(os.path.join(OUT, 'house_numbers.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
print('lookup: %d house-number blocks, %d localities (%d placed)' % (len(blocks), len(locs), sum(1 for l in locs if l[1])))

sys.path.insert(0, os.path.join(ROOT, 'engine'))
from theme import SCRIPT as THEME_SCRIPT, css as theme_css
html = open(os.path.join(HERE, 'lookup', 'page.html'), encoding='utf-8').read()
html = (html.replace('{{CFG}}', json.dumps(CFG, ensure_ascii=False))
        .replace('{{title}}', CFG['title']).replace('{{description}}', CFG['description']).replace('{{lede}}', CFG['lede'])
        .replace('{{credits}}', CFG['credits'])
        .replace('{{hnoTitle}}', CFG['hnoTitle']).replace('{{hnoLede}}', CFG['hnoLede']).replace('{{hnoGapsTitle}}', CFG['hnoGapsTitle'])
        .replace('{{hnoGaps}}', ''.join('<li>%s</li>' % g for g in CFG['hnoGaps'])).replace('{{hnoSource}}', CFG['hnoSource'])
        .replace('{{robots}}', '\n<meta name="robots" content="noindex">' if CFG.get('unlisted') else '')
        .replace('{{themeScript}}', THEME_SCRIPT).replace('{{themeCss}}', theme_css([])))
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(html)
print('lookup: %d checked colloquial names, %d Hyderabad district villages in %d mandals' % (len(colloquial), sum(map(len, hyd.values())), len(hyd)))
