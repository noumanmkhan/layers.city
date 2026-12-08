"""Parking tickets: the City's parking ticket data for the newest full year (raw/parking/tickets/, fetch_parking.py),
placed on the map and rolled up by neighbourhood. Needs DuckDB and shapely (pip install duckdb shapely).
Run after parking.py (it reads the published neighbourhoods, permit areas and profiles):
python3 cities/toronto/tickets.py

Writes:
- docs/toronto/data/tickets.geojson: the busiest ticket locations (TOP, about 1,500, each with MIN_MAP tickets or
  more), one point per place. Per point: c "tk", n the address (the City's Address Points spelling) or "A at B",
  pl a place name the Address Points give (e.g. "Bluffer's Park"), k tickets in the year, t class ("st" street,
  "pp" private property, "cl" City lots and parks; whichever most of its tickets are), i the top 3 infractions as
  [plain words, tickets], r its rank in Toronto (top 100 only). Top level: year, count (tickets, spots), asof.
- docs/toronto/data/nbhd_profiles.json: per neighbourhood "tickets" (placed in it), "ticketYear", "ticketRank" (1 = most, of 158),
  "ticketsPer1k" (per 1,000 residents, for the record) and "ticketBand" (the lens: tickets, BANDS). The lens uses
  counts, not a rate per resident: tickets land on visitors' and commuters' cars as much as residents', and a rate
  per resident makes campus and office neighbourhoods with few residents (University, Yonge-Bay Corridor) look extreme.
- cities/toronto/raw/parking/tickets_nbhd.json: the per-neighbourhood fields above, committed, so a rebuild of the
  profiles (run.sh's profiles.py) without the raw ticket files puts them back: with no raw files, this script only
  re-applies that file.
- cities/toronto/raw/parking/tickets.json: the year's numbers for the record and for the Reel (totals, the year
  before, top locations, top infractions, match rates, share in permit areas, set-fine total). Committed.

How a ticket is placed. The ticket's location is as the officer wrote it: LOCATION1 a code (NR near, OPP opposite,
AT at: used for off-street lots, N/S E/S S/S W/S a side of a street), LOCATION2 an address or a street, LOCATION3 and
LOCATION4 a direction and a cross street ("E/S NURSEWOOD RD S/O QUEEN ST E"). Addresses are normalised (upper case, no
punctuation, STREET/ST, AVENUE/AVE, EAST/E and so on, "31 A" as "31A") and matched to the City's Address Points;
"street + cross street" is matched to the Centreline Intersections. A street with no number and no cross street, an
address the Address Points don't have (with no number within NEAR on its side of the street, e.g. Exhibition Place's
Princes' Blvd lots), or one whose spelling matches places more than 500 m apart that its street's other tickets can't
settle, isn't placed. Every
placeable location is placed (a join, cheap); the map shows the busiest, the neighbourhood totals count them all.

Classes come from the infraction code (the by-law the ticket was written under):
- private property: 3 park on private property, 347 park in a fire route, 355 park in an accessible space (off-street;
  the on-street ones are 363 and 367);
- City lots and parks: 4 park on municipal property, 250 park in a park outside the parking area, 257 park contrary
  to a posted condition, 307 park outside a space, 312 pay machine not used, 313 machine not activated, 314 not
  within the paid period (all written at Green P and park lots);
- street: every other code."""
import csv, glob, json, math, os, re, tempfile, zipfile
from collections import Counter, defaultdict
import duckdb
import shapely
from shapely.geometry import shape
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'parking', 'tickets')
DATA = os.path.join(HERE, '..', '..', 'docs', 'toronto', 'data')
TOP, MIN_MAP = 1500, 100
NEAR = 20                    # nearest-number fallback: up to this many house numbers away, same side of the street
BANDS = (4000, 8000, 15000)  # ticketBand, tickets placed in the neighbourhood: t0 under 4,000, t1 4,000-8,000, t2 8,000-15,000, t3 15,000+
PRIVATE = {'3', '347', '355'}
CITYLOT = {'4', '250', '257', '307', '312', '313', '314'}
cls = lambda code: 'pp' if code in PRIVATE else 'cl' if code in CITYLOT else 'st'
K = math.cos(math.radians(43.7))
metres = lambda a, b: math.hypot((a[0] - b[0]) * 111320 * K, (a[1] - b[1]) * 110950)

# Plain words for the common infractions (the City's descriptions are 30-character abbreviations). Others are shown
# as the City writes them, in sentence case.
PLAIN = {
    '1': 'Meter not paid', '2': 'Parked over 3 hours', '3': 'Parked on private property without permission',
    '4': 'Parked on City property contrary to signs', '5': 'Parked in a no-parking time', '6': 'Parked without a permit in a permit time',
    '8': 'Standing in a no-standing time', '9': 'Stopped in a no-stopping time', '14': 'Blocking a driveway or laneway',
    '15': 'Within 3 m of a fire hydrant', '16': 'Within 9 m of an intersection', '28': 'Overnight on a North York street, Dec–Mar',
    '29': 'Parked overnight without a permit', '30': 'Stopped on a sidewalk', '48': 'Not parallel to the curb',
    '134': 'Parked in a signed laneway', '192': 'Standing at a transit stop', '207': 'Pay-and-display fee not paid',
    '250': 'Parked in a park outside the parking area', '257': 'Parked against the lot’s posted conditions',
    '307': 'Parked outside a marked space', '312': 'Lot pay machine not used', '313': 'Lot pay machine not activated',
    '314': 'Parked past the paid time', '337': 'Parked on the boulevard', '347': 'Parked in a fire route',
    '355': 'Accessible space, no permit', '363': 'Accessible space, no permit', '367': 'Accessible space, no permit',
    '383': 'Stopped in a cycle track', '384': 'Stopped in a bike lane', '403': 'Stopped in a rush-hour route',
    '415': 'Commercial loading zone, not loading', '419': 'In a taxi stand', '90': 'Parked in a motorcycle space',
}
plain = lambda code, desc: PLAIN.get(code) or (desc or '').strip().capitalize()

# ---- address normalisation
SUF = {'STREET': 'ST', 'STR': 'ST', 'AVENUE': 'AVE', 'AV': 'AVE', 'AVE': 'AVE', 'ROAD': 'RD', 'DRIVE': 'DR', 'DRV': 'DR',
       'BOULEVARD': 'BLVD', 'BLVD': 'BLVD', 'BL': 'BLVD', 'BOUL': 'BLVD', 'CRESCENT': 'CRES', 'CRESC': 'CRES', 'CR': 'CRES',
       'COURT': 'CRT', 'CT': 'CRT', 'PLACE': 'PL', 'TRAIL': 'TRL', 'TR': 'TRL', 'SQUARE': 'SQ', 'LN': 'LANE',
       'CIRCLE': 'CRCL', 'CIR': 'CRCL', 'TERRACE': 'TER', 'TERR': 'TER', 'GARDENS': 'GDNS', 'GDN': 'GDNS', 'GROVE': 'GRV',
       'PARKWAY': 'PKWY', 'PKY': 'PKWY', 'GATE': 'GT', 'HEIGHTS': 'HTS', 'PATHWAY': 'PTWY', 'CIRCUIT': 'CRCT', 'PK': 'PK'}
DIR = {'EAST': 'E', 'WEST': 'W', 'NORTH': 'N', 'SOUTH': 'S', 'E': 'E', 'W': 'W', 'N': 'N', 'S': 'S'}
_cache = {}


def street(s):
    """A street name as a key: 'LAKE SHORE BLVD. EAST' -> 'LAKE SHORE BLVD E'."""
    if s in _cache: return _cache[s]
    u = re.sub(r'\bMC ', 'MC', re.sub(r'\bLAKESHORE\b', 'LAKE SHORE', (s or '').upper().replace("'", '')))
    w = re.sub(r"[^A-Z0-9 ]", ' ', u).split()
    if w and w[-1] in DIR and len(w) > 2: w[-1] = DIR[w[-1]]; d = 1
    else: d = 0
    i = len(w) - 1 - d
    if i > 0 and w[i] in SUF: w[i] = SUF[w[i]]
    r = _cache[s] = ' '.join(w)
    return r


NUM = re.compile(r'^\s*(\d+)\s*([A-Z])?\b[\s,.\-]*(.*)$')


def address(s):
    """(number, suffix letter, street key) from a written address, or None when it has no number."""
    m = NUM.match((s or '').upper().replace(',', ' ').replace('.', ' '))
    if not m or not m.group(3).strip(): return None
    rest = m.group(3).strip()
    if re.match(r'^[A-Z]\s', rest) and not m.group(2) and len(rest.split()) > 2:   # "31 A PARLIAMENT ST"
        return m.group(1), rest[0], street(rest[2:])
    return m.group(1), m.group(2) or '', street(rest)


ROLLUP = os.path.join(HERE, 'raw', 'parking', 'tickets_nbhd.json')
FIELDS = ('tickets', 'ticketYear', 'ticketRank', 'ticketsPer1k', 'ticketBand')


def reapply():
    """No raw ticket files (a fresh checkout, run.sh): put the committed per-neighbourhood fields back."""
    if not os.path.exists(ROLLUP): print('tickets: no raw files and no', os.path.basename(ROLLUP), '- skipped'); return
    profp = os.path.join(DATA, 'nbhd_profiles.json')
    prof, roll = json.load(open(profp)), json.load(open(ROLLUP))
    for c, d in prof.items(): d.update(roll.get(c, {}))
    json.dump(prof, open(profp, 'w'), separators=(',', ':'))
    print('tickets: re-applied', os.path.basename(ROLLUP), 'to', len(prof), 'neighbourhoods')


def main():
    if not os.path.exists(os.path.join(RAW, 'meta.json')): return reapply()
    meta = json.load(open(os.path.join(RAW, 'meta.json')))
    year, prev = max(meta['years']), min(meta['years'])
    tmp = tempfile.mkdtemp()
    db = duckdb.connect()

    def load(y):
        d = os.path.join(tmp, str(y))
        zipfile.ZipFile(os.path.join(RAW, f'parking-tickets-{y}.zip')).extractall(d)
        files = sorted(glob.glob(os.path.join(d, '**', '*.csv'), recursive=True))
        # Latin-1: a few addresses carry stray bytes. Header rows repeated inside a file, and rows outside the year,
        # are dropped by the date check.
        db.execute(f"""create table t{y} as select upper(trim(LOCATION1)) l1, upper(trim(LOCATION2)) l2, upper(trim(LOCATION3)) l3,
                       upper(trim(LOCATION4)) l4, trim(INFRACTION_CODE) code, upper(trim(INFRACTION_DESCRIPTION)) d,
                       try_cast(SET_FINE_AMOUNT as integer) fine
                       from read_csv({files!r}, all_varchar=true, header=true, null_padding=true, encoding='latin-1')
                       where regexp_full_match(DATE_OF_INFRACTION, '{y}(0[1-9]|1[0-2])(0[1-9]|[12][0-9]|3[01])')""")
        return db.execute(f'select count(*) from t{y}').fetchone()[0]

    total, total_prev = load(year), load(prev)
    print(f'Tickets: {total:,} in {year}, {total_prev:,} in {prev}')

    # ---- Address Points and intersections
    pts = defaultdict(list)       # (number+suffix, street key) -> [(lon, lat, label, place)]
    names = {}                    # street key -> the City's spelling ("Brimley Rd S")
    with open(os.path.join(RAW, 'address-points-4326.csv'), newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            st = r['LINEAR_NAME_FULL']
            if not st or not r['ADDRESS_NUMBER']: continue
            key = street(st)
            names.setdefault(key, st)
            try: xy = json.loads(r['geometry'])['coordinates'][0]
            except Exception: continue
            pl = r['PLACE_NAME'] if r['PLACE_NAME'] not in ('', 'None') else ''
            pts[(r['ADDRESS_NUMBER'].upper().replace(' ', ''), key)].append((xy[0], xy[1], r['ADDRESS_FULL'], pl))
    ix = {}
    with open(os.path.join(RAW, 'centreline-intersection-4326.csv'), newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            parts = [street(p) for p in (r['INTERSECTION_DESC'] or '').split(' / ') if p.strip()]
            try: xy = json.loads(r['geometry'])['coordinates'][0]
            except Exception: continue
            for a in parts:
                for b in parts:
                    if a < b: ix.setdefault((a, b), (xy[0], xy[1]))
    print(f'Address points: {sum(map(len, pts.values())):,} at {len(pts):,} addresses; intersections: {len(ix):,} street pairs')

    nums = defaultdict(list)      # street key -> [(number, point)] for plain numbers, for the nearest-number fallback
    for (num, st), c in pts.items():
        if num.isdigit(): nums[st].append((int(num), c))

    def place_addr(a):
        """Exact address; else the same address without its letter; else the nearest number on the same side of the
        same street within NEAR (the Address Points lack some lots and campus addresses, e.g. 241 Jarvis St).
        A key whose points are more than 500 m apart (a street name used in two former cities) comes back as
        'ambiguous' with its candidates, settled later by where that street's other tickets fall."""
        num, suf, st = a
        for k in ((num + suf, st), (num, st)) if suf else ((num, st),):
            c = pts.get(k)
            if not c: continue
            if len(c) > 1 and max(metres(c[0][:2], x[:2]) for x in c) > 500: return ('?', k, c), 'ambiguous'
            x = c[0]
            return ('a:' + k[0] + ' ' + k[1], x[0], x[1], x[2], x[3]), 'address'
        n = int(num)
        near = [(abs(m - n), m, c) for m, c in nums.get(st, ()) if m % 2 == n % 2 and abs(m - n) <= NEAR]
        if near:
            d, m, c = min(near, key=lambda x: x[:2])
            if len(c) == 1 or max(metres(c[0][:2], x[:2]) for x in c) <= 500:
                x = c[0]
                return ('a:' + num + ' ' + st, x[0], x[1], num + ' ' + (names.get(st) or st.title()), ''), 'nearest number'
        return None, 'no such address'

    def key_of(l2):
        a = address(l2)
        return (a[0] + ' ' + a[2]) if a else street(l2 or '')

    def title(key):
        return names.get(key) or key.title()

    # ---- every distinct location, placed once
    locs = db.execute(f'select l2, l4, code, any_value(d), count(*) n, sum(fine) fine from t{year} group by l2, l4, code').fetchall()
    where, why = {}, Counter()
    per = defaultdict(Counter)            # place id -> code -> tickets
    desc, unplaced, written, unwhy = {}, Counter(), defaultdict(Counter), {}
    amb = []
    fines = 0
    for l2, l4, code, d, n, fine in locs:
        fines += fine or 0
        desc.setdefault(code, d)
        k = (l2, l4)
        if k not in where:
            a = address(l2)
            if a: where[k] = place_addr(a)
            elif l4 and l2:
                s1, s2 = street(l2), street(l4)
                p = ix.get((min(s1, s2), max(s1, s2)))
                where[k] = (('x:' + min(s1, s2) + '|' + max(s1, s2), p[0], p[1], title(s1) + ' at ' + title(s2), ''), 'intersection') if p else (None, 'no such intersection')
            else: where[k] = (None, 'street with no number' if l2 else 'no location')
        p, how = where[k]
        if how == 'ambiguous': amb.append((k, code, d, n)); continue
        why[how] += n
        if p:
            per[p[0]][code] += n
            written[p[0]][l2] += n
        else:
            unplaced[key_of(l2)] += n
            unwhy[key_of(l2)] = how
    # Ambiguous addresses: the candidate with the most tickets on the same street within 800 m wins, if it has at least
    # three times the runner-up's; else the ticket stays unplaced.
    street_load = defaultdict(Counter)
    for i, c in per.items():
        if i.startswith('a:'): street_load[i.split(' ', 1)[1]][i] = sum(c.values())
    pos = {v[0][0]: v[0][1:3] for v in where.values() if v[0] and v[0][0] != '?'}
    settled = {}
    for k, code, d, n in amb:
        if k not in settled:
            _, key, cands = where[k][0]
            st = key[1]
            score = sorted(((sum(t for i, t in street_load[st].items() if metres(pos[i], x[:2]) <= 800), x) for x in cands), key=lambda s: -s[0])
            if score[0][0] > 0 and score[0][0] >= 3 * (score[1][0] if len(score) > 1 else 0):
                x = score[0][1]
                settled[k] = (('a:' + key[0] + ' ' + key[1] + '@' + x[2] + str(round(x[0], 3)), x[0], x[1], x[2], x[3]), 'ambiguous, settled by nearby tickets')
            else: settled[k] = (None, 'ambiguous')
        p, how = settled[k]
        why[how] += n
        if p:
            per[p[0]][code] += n
            written[p[0]][k[0]] += n
        else:
            unplaced[key_of(k[0])] += n
            unwhy[key_of(k[0])] = how
    where.update(settled)
    place = {v[0][0]: v[0] for v in where.values() if v[0] and v[0][0] != '?'}
    for i, p in list(place.items()):     # "A at B": A is the street most tickets name first
        if i.startswith('x:') and written[i]:
            a, b = i[2:].split('|'); s1 = street(written[i].most_common(1)[0][0])
            place[i] = p[:3] + (title(s1) + ' at ' + title(b if s1 == a else a), p[4])
    placed = sum(v for h, v in why.items() if h not in ('ambiguous', 'no such address', 'no such intersection', 'street with no number', 'no location'))
    print(f'Placed {placed:,} of {total:,} tickets ({100 * placed / total:.1f}%): ' + ', '.join(f'{h} {v:,} ({100 * v / total:.1f}%)' for h, v in why.most_common()))

    # ---- neighbourhoods and permit areas
    nb = json.load(open(os.path.join(DATA, 'neighbourhoods.geojson')))['features']
    polys = [shape(f['geometry']).buffer(0) for f in nb]
    tree = shapely.STRtree(polys)
    ids = list(place)
    xy = shapely.points([(place[i][1], place[i][2]) for i in ids])
    hit = tree.query(xy, predicate='within')
    nb_of = {ids[a]: nb[b]['properties']['code'] for a, b in zip(*hit)}
    permit = unary_union([shape(f['geometry']).buffer(0) for f in json.load(open(os.path.join(DATA, 'permit_areas.geojson')))['features']])
    shapely.prepare(permit)
    inpermit = {i for i, inside in zip(ids, shapely.contains(permit, xy)) if inside}

    tot = {i: sum(c.values()) for i, c in per.items()}
    mix = {}
    for i, c in per.items():
        m = mix[i] = Counter()
        for code, n in c.items(): m[cls(code)] += n
    klass = {i: m.most_common(1)[0][0] for i, m in mix.items()}
    # Rank places and unplaced addresses together, so an address we couldn't place still takes its rank.
    board = sorted([(n, i) for i, n in tot.items()] + [(n, 'u:' + k) for k, n in unplaced.items() if k], reverse=True)
    rank = {i: r + 1 for r, (n, i) in enumerate(board)}

    feats = []
    for n, i in board[:TOP]:
        if n < MIN_MAP or i.startswith('u:'): continue
        p = place[i]
        top3 = [[plain(c, desc.get(c)), v] for c, v in per[i].most_common(3)]
        q = {'c': 'tk', 'n': p[3], 'k': n, 't': klass[i], 'i': top3}
        if p[4]: q['pl'] = p[4]
        if rank[i] <= 100: q['r'] = rank[i]
        feats.append({'type': 'Feature', 'properties': q, 'geometry': {'type': 'Point', 'coordinates': [round(p[1], 5), round(p[2], 5)]}})
    json.dump({'type': 'FeatureCollection', 'year': year, 'asof': {'tk': str(year)},
               'count': {'tickets': total, 'spots': len(feats), 'year': year}, 'features': feats},
              open(os.path.join(DATA, 'tickets.geojson'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'Map: {len(feats)} places with {MIN_MAP}+ tickets ({sum(f["properties"]["k"] for f in feats):,} tickets); classes',
          dict(Counter(f['properties']['t'] for f in feats)))

    # ---- neighbourhood roll-up
    profp = os.path.join(DATA, 'nbhd_profiles.json')
    prof = json.load(open(profp))
    by_nb = Counter()
    for i, n in tot.items():
        if i in nb_of: by_nb[nb_of[i]] += n
    order = sorted(prof, key=lambda c: -by_nb.get(int(c), 0))
    for r, c in enumerate(order):
        d = prof[c]
        d['tickets'] = by_nb.get(int(c), 0)
        d['ticketYear'] = year
        d['ticketRank'] = r + 1
        d['ticketsPer1k'] = round(1000 * d['tickets'] / d['pop']) if d.get('pop') else None
        d['ticketBand'] = 't' + str(sum(d['tickets'] >= b for b in BANDS))
    json.dump(prof, open(profp, 'w'), separators=(',', ':'))
    json.dump({c: {k: d[k] for k in FIELDS} for c, d in prof.items()}, open(ROLLUP, 'w'), separators=(',', ':'))

    # ---- the record (and the Reel's numbers)
    codes = db.execute(f'select code, any_value(d), count(*) n, sum(fine) from t{year} group by code order by n desc').fetchall()
    by_cls = Counter()
    for code, d, n, f in codes: by_cls[cls(code)] += n
    inp = sum(tot[i] for i in inpermit)
    inp_st = sum(n for i in inpermit for code, n in per[i].items() if cls(code) == 'st')
    st_placed = sum(n for i in tot for code, n in per[i].items() if cls(code) == 'st')
    top = []
    for n, i in board[:25]:
        if i.startswith('u:'):
            top.append({'rank': rank[i], 'tickets': n, 'address': i[2:].title(), 'placed': False, 'why': unwhy.get(i[2:])}); continue
        p = place[i]
        top.append({'rank': rank[i], 'tickets': n, 'address': p[3], 'place': p[4] or None, 'class': klass[i],
                    'classTickets': dict(mix[i]),
                    'top': [[c, desc.get(c), v] for c, v in per[i].most_common(3)],
                    'written': [[w, v] for w, v in written[i].most_common(4)], 'neighbourhood': prof.get(str(nb_of.get(i)), {}).get('name')})
    nbs = [{'rank': prof[c]['ticketRank'], 'name': prof[c]['name'], 'tickets': prof[c]['tickets'], 'per1k': prof[c]['ticketsPer1k']} for c in order]
    rec = {'year': year, 'previousYear': prev, 'tickets': total, 'ticketsPrevious': total_prev,
           'setFines': fines, 'setFinesNote': 'Sum of SET_FINE_AMOUNT as listed (some private-property rows list 0); an estimate, not money collected.',
           'byClass': dict(by_cls), 'classCodes': {'pp': sorted(PRIVATE, key=int), 'cl': sorted(CITYLOT, key=int)},
           'placed': placed, 'placedShare': round(placed / total, 4), 'placedHow': dict(why),
           'inPermitAreas': inp, 'inPermitAreasShareOfPlaced': round(inp / placed, 4),
           'streetInPermitAreas': inp_st, 'streetInPermitAreasShareOfPlacedStreet': round(inp_st / st_placed, 4) if st_placed else None,
           'topUnplaced': [[k, n, unwhy.get(k)] for k, n in unplaced.most_common(30)],
           'topInfractions': [{'code': c, 'description': d, 'plain': plain(c, d), 'tickets': n, 'share': round(n / total, 4), 'setFines': f} for c, d, n, f in codes[:15]],
           'topLocations': top,
           'topNeighbourhoods': nbs[:10],
           'topNeighbourhoodsPer1k': sorted([x for x in nbs if x['per1k'] is not None], key=lambda x: -x['per1k'])[:10],
           'mapped': {'places': len(feats), 'minTickets': MIN_MAP}}
    json.dump(rec, open(os.path.join(HERE, 'raw', 'parking', 'tickets.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'Top location: {top[0]["address"]} {top[0]["tickets"]:,}; in permit areas {100 * inp / placed:.1f}% of placed tickets '
          f'({100 * inp_st / st_placed:.1f}% of placed street tickets)')
    print('Neighbourhoods by ticketBand:', dict(sorted(Counter(d.get('ticketBand') for d in prof.values()).items(), key=lambda kv: str(kv[0]))))


if __name__ == '__main__':
    main()
