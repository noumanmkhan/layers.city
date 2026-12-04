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

sys.path.insert(0, os.path.join(ROOT, 'engine'))
from theme import SCRIPT as THEME_SCRIPT, css as theme_css
html = open(os.path.join(HERE, 'lookup', 'page.html'), encoding='utf-8').read()
html = (html.replace('{{CFG}}', json.dumps(CFG, ensure_ascii=False))
        .replace('{{title}}', CFG['title']).replace('{{description}}', CFG['description']).replace('{{lede}}', CFG['lede'])
        .replace('{{credits}}', CFG['credits'])
        .replace('{{robots}}', '\n<meta name="robots" content="noindex">' if CFG.get('unlisted') else '')
        .replace('{{themeScript}}', THEME_SCRIPT).replace('{{themeCss}}', theme_css([])))
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(html)
print('lookup: %d checked colloquial names, %d Hyderabad district villages in %d mandals' % (len(colloquial), sum(map(len, hyd.values())), len(hyd)))
