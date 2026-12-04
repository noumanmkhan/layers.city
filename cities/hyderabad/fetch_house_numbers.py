"""House-number ranges by locality, from GHMC's lists of polling stations (Annexure-IV, 2nd Special Summary Revision 2023).

Each assembly constituency's list gives, for every polling station, its locality and the range of house numbers it covers
("4-1-897 to 4-1-1063"). Hyderabad's old municipal numbers are ward-block-house (11-6-841: ward 11, block 6, house 841; a
number after a slash is a sub-number), so the lists say which locality each stretch of a block is in. The lookup page (lookup.py) publishes them.

Run by hand (ghmc.gov.in answers from a home connection; untested from GitHub Actions), with pdfplumber installed:
    python3 cities/hyderabad/fetch_house_numbers.py [--osm]   (--osm: fetch the area names again)
Downloads the PDFs to raw/house_numbers/ (gitignored) and writes raw/house_numbers.json (committed): one row per polling
station, [constituency number, station number, locality, [from numbers], [to numbers]], with "END" for "end of block".
Also writes raw/osm_city_names.json from OpenStreetMap's Overpass API: named places, residential areas, wards and railway
stations in and around Hyderabad district, [name, lon, lat], which lookup.py uses (with osm_places.json and the old GHMC
ward map) to put each locality on the map, and raw/nominatim_localities.json: what OpenStreetMap's Nominatim finds for
each locality name inside the district's box (one query a second, as its usage policy asks; names already asked are
kept, so a re-run asks only new ones).

GHMC publishes no index of these files (the folder answers 403); the names below were found by trying the pattern. 60
Khairatabad and 71 Secunderabad Cantonment aren't there under any spelling tried (December 4, 2026)."""
import json, os, re, sys, time, urllib.parse, urllib.request
import pdfplumber

HERE = os.path.dirname(os.path.abspath(__file__))
PDFS = os.path.join(HERE, 'raw', 'house_numbers')
os.makedirs(PDFS, exist_ok=True)
BASE = 'https://www.ghmc.gov.in/Elections_Docs/'
ACS = {57: 'Musheerabad', 58: 'Malakpet', 59: 'Amberpet', 61: 'Jubilee Hills', 62: 'Sanathnagar', 63: 'Nampally', 64: 'Karwan',
       65: 'Goshamahal', 66: 'Charminar', 67: 'Chandrayangutta', 68: 'Yakuthpura', 69: 'Bahadurpura', 70: 'Secunderabad'}
MISSING = {60: 'Khairatabad', 71: 'Secunderabad Cantonment'}
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'

# A house number: ward-block-house with any sub-numbers (stray dots, apostrophes and spaces after the dashes are typing slips).
HNO = re.compile(r"(\d{1,2})\s*-\s*[.'’]?\s*(\d{1,2})\s*-\s*[.'’]?\s*(\d+(?:\s*/\s*[0-9A-Za-z]+)*)")
loose = lambda s: re.sub(r'[^a-z]', '', (s or '').lower())


def numbers(cell):
    out = []
    for a, b, c in HNO.findall(cell):
        parts = re.sub(r'\s+', '', c).upper().split('/')
        while len(parts) > 1 and re.fullmatch(r'[A-Z]{3,}', parts[-1]): parts.pop()   # "/ALL BY NOS" read as a sub-number
        out.append('%d-%d-%s' % (int(a), int(b), '/'.join(parts)))
    if re.search(r'end\s*of', cell, re.I): out.append('END')
    return out


def locality(cell, building):
    """The locality column wraps long names mid-word ("RAMGOPALPE\nT"): join a line to the next when the next starts with a
    fragment of one or two letters, or when the joined word is a word of the building's address."""
    lines = [l.strip() for l in (cell or '').split('\n') if l.strip()]
    out = lines[:1]
    for l in lines[1:]:
        head = l.split()[0]
        joined = out[-1] + head
        word = loose(out[-1].split()[-1] + head)
        if (len(head) <= 2 and head.isalpha() and head.upper() not in ('X', 'NO')) or (len(word) > 5 and word in re.findall(r'[a-z]+', building.lower())):
            out[-1] = joined + l[len(head):]
        else:
            out.append(l)
    name = ' '.join(out)
    name = re.sub(r'\s+', ' ', name).strip(' ,.')
    return name.title() if name.isupper() or name.islower() else name


# Area names for placing the localities: Hyderabad district and a margin (osm_places.json has few of the old city's mohallas).
Q = ('[out:json][timeout:120];(nwr["place"]["name"]({b});nwr["landuse"="residential"]["name"]({b});'
     'nwr["boundary"="administrative"]["name"]({b});nwr["railway"="station"]["name"]({b}););out center tags;').format(b='17.28,78.36,17.50,78.58')
def overpass(tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request('https://overpass-api.de/api/interpreter', data=urllib.parse.urlencode({'data': Q}).encode(),
                                         headers={'User-Agent': 'layers.city-build'})
            return json.load(urllib.request.urlopen(req, timeout=200))['elements']
        except Exception as e:
            print('Overpass:', e); time.sleep(30 * (i + 1))
    sys.exit('Overpass failed; try again later')
NAMES = os.path.join(HERE, 'raw', 'osm_city_names.json')
if '--osm' in sys.argv or not os.path.exists(NAMES):
    names = []
    for e in overpass():
        c = e.get('center') or e; n = e.get('tags', {}).get('name:en') or e.get('tags', {}).get('name')
        if n and 'lon' in c: names.append([n, round(c['lon'], 5), round(c['lat'], 5)])
    json.dump(sorted(names), open(NAMES, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('%d OpenStreetMap area names' % len(names))

rows = []
for ac, name in ACS.items():
    fn = '%d - %s_Ann-IV_2nd SSR-2023.pdf' % (ac, name)
    path = os.path.join(PDFS, fn)
    if not os.path.exists(path):
        req = urllib.request.Request(BASE + urllib.parse.quote(fn), headers={'User-Agent': UA})
        data = urllib.request.urlopen(req, timeout=120).read()
        if not data.startswith(b'%PDF'): sys.exit('not a PDF: ' + fn)
        open(path, 'wb').write(data)
    n = 0
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables():
                for r in t:
                    r = [c or '' for c in r]
                    if len(r) < 5 or not r[0].strip().isdigit() or r[1].strip() == '2': continue
                    fr, to = numbers(r[3]), numbers(r[4])
                    if not fr: continue
                    rows.append([ac, int(r[0]), locality(r[1], r[2]), fr, to]); n += 1
    print('%d %s: %d polling stations with house numbers' % (ac, name, n))

# Nominatim, for the localities no area name above matches: up to three results each, inside the district's box.
GEO = os.path.join(HERE, 'raw', 'nominatim_localities.json')
geo = json.load(open(GEO, encoding='utf-8')) if os.path.exists(GEO) else {}
first = lambda name: re.split(r'[,:(]| near | opp', name, flags=re.I)[0].strip()
for q in sorted({first(r[2]) for r in rows} - set(geo)):
    url = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode({'q': q + ', Hyderabad', 'format': 'jsonv2', 'limit': 3,
          'viewbox': '78.36,17.50,78.58,17.28', 'bounded': 1, 'countrycodes': 'in'})
    try:
        res = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'layers.city-build (https://layers.city)'}), timeout=60))
        geo[q] = [[round(float(r['lon']), 5), round(float(r['lat']), 5)] for r in res]
    except Exception as e:
        print('Nominatim:', q, e)
    time.sleep(1.1)
json.dump(geo, open(GEO, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
print('%d locality names asked of Nominatim, %d found' % (len(geo), sum(1 for v in geo.values() if v)))

json.dump({'_about': 'GHMC lists of polling stations (Annexure-IV, 2nd SSR 2023), parsed by fetch_house_numbers.py: '
           '[constituency, station, locality, from, to]. Fetched December 4, 2026.',
           'constituencies': {str(k): v for k, v in ACS.items()}, 'missing': {str(k): v for k, v in MISSING.items()}, 'rows': rows},
          open(os.path.join(HERE, 'raw', 'house_numbers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('%d rows' % len(rows))
