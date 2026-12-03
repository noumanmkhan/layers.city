"""Revenue village shapes for Ranga Reddy, Medchal–Malkajgiri and Sangareddy -> raw/villages.geojson.

Run by hand, rarely (the source is a 2022 snapshot): it downloads 352 MB and unpacks to about 4 GB.
    python3 cities/hyderabad/fetch_villages.py [cache folder, default cities/hyderabad/tmp/villages_src]

Sources (see SOURCES.md):
- The Telangana Remote Sensing Applications Centre's Bhunaksha cadastral map (every land parcel, tagged with its
  district, revenue division, mandal and village as of 2022), collected by ramSeraph/indian_cadastrals (release
  "telangana"; CC0, crediting DataMeet and the Government of Telangana). Parcels are merged into one shape per village.
- The Local Government Directory's village list (lgdirectory.gov.in), from ramSeraph/opendata's daily mirror (release
  "lgd-latest"; the directory's own site sits behind a CAPTCHA), for each village's LGD code and its official name.

Hyderabad district has no villages in the cadastral map (or any other open source), so it stays at mandal level.
Mandal and division names here are the 2022 ones; build.py places each village in today's mandals by its shape."""
import csv, datetime, json, os, re, subprocess, sys, urllib.request
from collections import defaultdict
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'tmp', 'villages_src')
os.makedirs(CACHE, exist_ok=True)
CAD = 'https://github.com/ramSeraph/indian_cadastrals/releases/download/telangana/TRACGIS_Bhunaksha_Cadastrals.geojsonl.7z'
LGD = 'https://github.com/ramSeraph/opendata/releases/download/lgd-latest/villages.{d}.csv.7z'
DISTRICTS = {'Rangareddy': 'Ranga Reddy', 'Medchal_Malkajgiri': 'Medchal–Malkajgiri', 'Sangareddy': 'Sangareddy'}
LGD_DISTRICT = {'Ranga Reddy': 'Ranga Reddy', 'Medchal Malkajgiri': 'Medchal–Malkajgiri', 'Sangareddy': 'Sangareddy'}


def get(url, path):
    if not os.path.exists(path):
        print('downloading', url)
        urllib.request.urlretrieve(url, path + '.part'); os.rename(path + '.part', path)
    return path


def unpack(archive, name):
    out = os.path.join(CACHE, name)
    if not os.path.exists(out):
        try: import py7zr
        except ImportError: subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'py7zr']); import py7zr
        with py7zr.SevenZipFile(archive) as z: z.extractall(CACHE)
    return out


# ---------- LGD villages: code and official name, by Census 2011 code and by name ----------
lgd_csv = None
for back in range(10):
    d = (datetime.date.today() - datetime.timedelta(days=back)).strftime('%d%b%Y')
    name = 'villages.%s.csv' % d
    if os.path.exists(os.path.join(CACHE, name)): lgd_csv = os.path.join(CACHE, name); break
    try: lgd_csv = unpack(get(LGD.format(d=d), os.path.join(CACHE, name + '.7z')), name); break
    except Exception as e: print('  no LGD file for', d, '(%s)' % e)
assert lgd_csv, 'no LGD village file in the last ten days'
norm = lambda s: re.sub(r'[^a-z]', '', re.sub(r'\(.*?\)|[-_ ]?\d+$', '', (s or '').lower()))
by_census, by_name = {}, defaultdict(list)
for r in csv.DictReader(open(lgd_csv, encoding='utf-8')):
    if r['State Name(In English)'] != 'Telangana' or r['District Name (In English)'] not in LGD_DISTRICT: continue
    v = {'lgd': int(r['Village Code']), 'name': r['Village Name (In English)'].strip(), 'district': LGD_DISTRICT[r['District Name (In English)']]}
    if r['Census 2011 Code'] not in ('', '0'): by_census[r['Census 2011 Code']] = v
    by_name[(v['district'], norm(v['name']))].append(v)

# ---------- Cadastral parcels, merged per village ----------
src = unpack(get(CAD, os.path.join(CACHE, 'cad.geojsonl.7z')), 'TRACGIS_Bhunaksha_Cadastrals.geojsonl')
parts, census = defaultdict(list), {}
with open(src, encoding='utf-8') as fh:
    for line in fh:
        if not any(k in line for k in DISTRICTS): continue
        f = json.loads(line); p = f['properties']
        if p.get('New_District') not in DISTRICTS: continue
        try: g = shape(f['geometry']).buffer(0)
        except Exception: continue
        k = (DISTRICTS[p['New_District']], p['New_Revenue_Division'], p['New_Mandal'], p['New_Villagename'])
        parts[k].append(g); census[k] = str(p.get('Census_Code_2011') or '')
print('villages in the cadastral map', len(parts))

clean = lambda s: re.sub(r'\s+', ' ', re.sub(r'\(.*?\)|[-_ ]?\d{3,}$|_U$', '', s).replace('_', ' ')).strip().title()
out, unmatched = [], []
for k, gs in sorted(parts.items()):
    district, division, mandal, village = k
    g = unary_union(gs).buffer(0.00005).buffer(-0.00005).simplify(0.00004)   # close ~5 m slivers between parcels
    v = by_census.get(census[k])
    if not v:
        c = by_name.get((district, norm(village)), [])
        v = c[0] if len(c) == 1 else None
    if not v: unmatched.append(village)
    out.append({'type': 'Feature', 'geometry': mapping(g), 'properties': {
        'name': v['name'] if v else clean(village), 'lgd': v['lgd'] if v else None, 'census2011': census[k] or None,
        'district': district, 'division2022': division, 'mandal2022': mandal, 'cadastral': village, 'parcels': len(gs)}})
print('matched to LGD', len(out) - len(unmatched), 'of', len(out), '· unmatched:', ', '.join(unmatched))
txt = json.dumps({'type': 'FeatureCollection', 'features': out}, separators=(',', ':'), ensure_ascii=False)
txt = re.sub(r'(-?\d+\.\d{5})\d+', r'\1', txt)   # about 1 m
open(os.path.join(HERE, 'raw', 'villages.geojson'), 'w', encoding='utf-8').write(txt)
