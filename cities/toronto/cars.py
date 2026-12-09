"""Cars per household by neighbourhood, from the Transportation Tomorrow Survey 2022 (TTS, Data Management Group,
University of Toronto), plus the parking Reel's numbers. Run after parking.py (run.sh).

Inputs (cities/toronto/raw/):
- tts/hh_vehicles_by_zone_2022.txt: iDRS Household table 2022, expanded, row tts22_hhld (2022 zone of household) x
  column n_vehicle (vehicles available to the household: employer vehicles used for personal travel included;
  motorcycles, uninsured vehicles and car share left out), filter region_hhld In 1 (City of Toronto). Kept as exported.
- tts/zones2022/: DMG's 2022 traffic zone shapefile (tts2022_v1_1_shapefile.zip from dmg.utoronto.ca, survey boundary
  files; NAD83 UTM 17N). Large, gitignored: download it again if missing.
- tts/work_trips_*_2022.txt: Trip table, trips to the usual place of work (purp_dest2022 In 10) by mode: by home PD
  (Toronto residents), into PD 1 by home PD (whole survey area), and into PD 1 by free parking at work.
- tts/workers_free_park_by_pd_2022.txt: Person table 2022, row pd_emp x column free_park (municipalities outside
  Toronto come as whole rows: Mississauga, Vaughan, ...).
- tts/trips_into_pd1_by_hour_mode_2022.txt, trips_out_of_pd1_by_hour_mode_2022.txt: Trip table, made for the
  downtown-weekday explainer.
- vehicles/2025_vps.zip: Ontario vehicle population 2025 (data.ontario.ca, vehicle-population-data), Report 3.

Method: each zone's households split over the neighbourhoods it touches by share of the zone's land (a zone's
homes are assumed spread evenly over it), then cars per household = vehicles / households per neighbourhood.
Writes "cars" (cars per household, 1 decimal), "carsTxt" (the same as text, "1.0"), "noCar" and "twoCars" (% of
households with none, with 2 or more) and "carsBand" to docs/toronto/data/nbhd_profiles.json, and commits the
per-neighbourhood result to raw/tts/cars_nbhd.json: without the shapefile, the script re-applies that file.
raw/tts/cars.json holds the Reel's numbers with their sources.
"""
import json, os, sys, zipfile, io, csv
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw')
TTS = os.path.join(RAW, 'tts')
DATA = os.path.join(HERE, '..', '..', 'docs', 'toronto', 'data')
SHP = os.path.join(TTS, 'zones2022', 'tts2022_v1_1_shapefile')
CUTS = [0.6, 0.9, 1.2]     # carsBand: k0 under 0.6, k1 0.6-0.9, k2 0.9-1.2, k3 1.2 or more


def table(name):
    """An iDRS cross tab export: {row label: {column label: value}}."""
    lines = open(os.path.join(TTS, name), encoding='utf-8-sig').read().splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith(','))
    cols = lines[i].split(',')[1:]
    out = {}
    for l in lines[i + 1:]:
        p = l.split(',')
        if len(p) != len(cols) + 1: continue
        out[p[0]] = {c: float(v or 0) for c, v in zip(cols, p[1:])}
    return out


def band(v):
    return 'k' + str(sum(v >= c for c in CUTS))


# ---- Households and vehicles by zone
hh = table('hh_vehicles_by_zone_2022.txt')
zones = {}
for z, row in hh.items():
    n = sum(row.values())
    if not n: continue
    zones[int(z)] = {'hh': n, 'veh': sum(int(c) * v for c, v in row.items()),
                     'none': row.get('0', 0), 'two': sum(v for c, v in row.items() if int(c) >= 2)}
T = {k: sum(z[k] for z in zones.values()) for k in ('hh', 'veh', 'none', 'two')}

prof_path = os.path.join(DATA, 'nbhd_profiles.json')
prof = json.load(open(prof_path))
cache = os.path.join(TTS, 'cars_nbhd.json')

if os.path.exists(SHP + '.shp'):
    import shapefile
    from shapely.geometry import shape
    import numpy as np, shapely
    from shapely.strtree import STRtree
    from pyproj import Transformer
    T84 = Transformer.from_crs(26917, 4326, always_xy=True)
    to84 = lambda c: np.column_stack(T84.transform(c[:, 0], c[:, 1]))
    r = shapefile.Reader(SHP)
    zg = {}
    for sr in r.iterShapeRecords():
        d = sr.record.as_dict()
        if d['Reg_no'] != 1: continue
        zg[d['TTS2022']] = shapely.transform(shape(sr.shape.__geo_interface__), to84).buffer(0)
    nb = json.load(open(os.path.join(DATA, 'neighbourhoods.geojson')))['features']
    ng = [shape(f['geometry']).buffer(0) for f in nb]
    tree = STRtree(ng)
    acc = {str(f['properties']['code']): Counter() for f in nb}
    lost = 0
    for z, v in zones.items():
        g = zg.get(z)
        if g is None or g.is_empty: lost += v['hh']; continue
        parts = [(i, g.intersection(ng[i]).area) for i in tree.query(g)]
        tot = sum(a for _, a in parts)
        if not tot: lost += v['hh']; continue
        for i, a in parts:
            if a <= 0: continue
            c = acc[str(nb[i]['properties']['code'])]
            for k in ('hh', 'veh', 'none', 'two'): c[k] += v[k] * a / tot
    print(f"Zones with households: {len(zones)}; households not placed: {round(lost)}")
    res = {}
    for code, c in acc.items():
        if c['hh'] < 1: continue
        res[code] = {'cars': round(c['veh'] / c['hh'], 2), 'noCar': round(100 * c['none'] / c['hh']),
                     'twoCars': round(100 * c['two'] / c['hh']), 'hhTTS': round(c['hh'])}
    json.dump(res, open(cache, 'w'), indent=0, sort_keys=True)
else:
    print('No zone shapefile: re-applying raw/tts/cars_nbhd.json')
    res = json.load(open(cache))

for code, d in prof.items():
    v = res.get(code)
    for k in ('cars', 'carsTxt', 'noCar', 'twoCars', 'carsBand'): d.pop(k, None)
    if not v: continue
    c1 = round(v['cars'], 1)
    d.update({'cars': c1, 'carsTxt': f"{c1:.1f}", 'noCar': v['noCar'], 'twoCars': v['twoCars'], 'carsBand': band(v['cars'])})
json.dump(prof, open(prof_path, 'w'), separators=(',', ':'))
print('Cars per household bands:', dict(sorted(Counter(d.get('carsBand') for d in prof.values()).items(), key=lambda kv: str(kv[0]))))

# ---- The Reel's numbers (raw/tts/cars.json)
reel = {'toronto': {'households': round(T['hh']), 'vehicles': round(T['veh']), 'carsPerHome': round(T['veh'] / T['hh'], 2),
                    'noCarPct': round(100 * T['none'] / T['hh'], 1), 'twoPlusPct': round(100 * T['two'] / T['hh'], 1),
                    'source': 'TTS 2022 Household table, n_vehicle by tts22_hhld, region_hhld 1'}}
pd1 = [z for z in zones if 1001 <= z < 1100]   # PD 1 zones are numbered 1001-1099 (zone shapefile PD_no 1)
if os.path.exists(SHP + '.shp'):
    pd1 = [d['TTS2022'] for d in (s.as_dict() for s in shapefile.Reader(SHP).records()) if d['Reg_no'] == 1 and d['PD_no'] == 1]
P = {k: sum(zones[z][k] for z in pd1 if z in zones) for k in ('hh', 'veh', 'none', 'two')}
reel['pd1'] = {'households': round(P['hh']), 'carsPerHome': round(P['veh'] / P['hh'], 2),
               'noCarPct': round(100 * P['none'] / P['hh'], 1), 'twoPlusPct': round(100 * P['two'] / P['hh'], 1),
               'source': 'same table, zones in PD 1 (downtown)'}

fp = table('workers_free_park_by_pd_2022.txt')
def share(rows):
    y = sum(fp[r]['Yes'] for r in rows); n = sum(fp[r]['No'] for r in rows)
    return {'freePct': round(100 * y / (y + n), 1), 'yes': round(y), 'no': round(n),
            'workers': round(sum(sum(fp[r].values()) for r in rows))}
reel['freeParking'] = {
    'note': 'Share of workers with a usual workplace who have free parking there: Yes / (Yes + No); Unknown and Not applicable left out. TTS 2022 Person table, free_park by pd_emp.',
    'pd1': share(['PD 1 of Toronto']),
    'restOfToronto': share([f'PD {i} of Toronto' for i in range(2, 17)]),
    **{m.lower(): share([m]) for m in ('Mississauga', 'Vaughan', 'Markham', 'Brampton')}}

lic = table('pd1_workers_by_home_pd_licence_2022.txt')   # Person table: pd_hhld x driver_lic, pd_emp In 1
def licence(rows):
    y = sum(lic[r]["Has a driver's licence"] for r in rows); n = sum(lic[r]["Does not have a driver's licence"] for r in rows)
    return {'licencePct': round(100 * y / (y + n), 1), 'workers': round(sum(sum(lic[r].values()) for r in rows))}
torPd = [r for r in lic if r.endswith('of Toronto')]
reel['pd1Licence'] = {'note': "Downtown (PD 1) workers with a driver's licence, by where they live: Has / (Has + Does not have). TTS 2022 Person table, driver_lic by pd_hhld, pd_emp In 1.",
                      'all': licence(list(lic)), 'liveInPd1': licence(['PD 1 of Toronto']),
                      'liveRestOfToronto': licence([r for r in torPd if r != 'PD 1 of Toronto']),
                      'liveOutsideToronto': licence([r for r in lic if r not in torPd])}

# ---- Who drives to work (TTS 2022 Trip table, purp_dest2022 In 10: trips to the usual place of work)
NONCAR = ('Transit excluding GO rail', 'Cycle', 'E-scooter', 'GO rail only', 'Joint GO rail and local transit', 'Walk')
def modes(t, rows):
    tot = sum(sum(t[r].values()) for r in rows); g = lambda cols: sum(t[r].get(c, 0) for r in rows for c in cols)
    return {'trips': round(tot), 'drivePct': round(100 * g(['Auto driver']) / tot, 1),
            'byCarPct': round(100 * g(['Auto driver', 'Auto passenger']) / tot, 1),
            'transitWalkBikePct': round(100 * g(NONCAR) / tot, 1),
            'walkBikePct': round(100 * g(['Walk', 'Cycle', 'E-scooter']) / tot, 1)}
# Planning districts that lie wholly in one former city (zone shapefile Mun_name); PDs 2, 3, 4 and 6 mix several.
GROUPS = {'Downtown (PD 1)': [1], 'Old city around downtown (PD 2, 4, 6)': [2, 4, 6], 'North York (PD 5, 10-12)': [5, 10, 11, 12],
          'Etobicoke (PD 7-9)': [7, 8, 9], 'Scarborough (PD 13-16)': [13, 14, 15, 16]}
a1 = table('work_trips_by_home_pd_mode_2022.txt')
reel['workTripsByHome'] = {'note': 'Toronto residents\' trips to their usual workplace by where they live. TTS 2022 Trip table, mode_prime by pd_hhld, purp_dest2022 In 10, region_hhld In 1.',
    'byPd': {r: modes(a1, [r]) for r in a1},
    'byGroup': {g: modes(a1, ['PD %d of Toronto' % n for n in pds]) for g, pds in GROUPS.items()},
    'toronto': modes(a1, list(a1))}
a2 = table('work_trips_into_pd1_by_home_mode_2022.txt')
tor2 = [r for r in a2 if r.endswith('of Toronto')]
reel['workTripsIntoPd1'] = {'note': 'Trips to a usual workplace downtown (PD 1) by where the worker lives. TTS 2022 Trip table, mode_prime by pd_hhld, pd_dest In 1, purp_dest2022 In 10.',
    'all': modes(a2, list(a2)), 'liveInPd1': modes(a2, ['PD 1 of Toronto']),
    'liveRestOfToronto': modes(a2, [r for r in tor2 if r != 'PD 1 of Toronto']),
    'liveOutsideToronto': modes(a2, [r for r in a2 if r not in tor2]),
    **{m.lower(): modes(a2, [m]) for m in ('Vaughan', 'Mississauga', 'Markham', 'Brampton', 'Richmond Hill', 'Oakville') if m in a2}}
b = table('work_trips_into_pd1_by_free_park_mode_2022.txt')
reel['freeParkVsMode'] = {'note': 'Trips to a usual workplace downtown (PD 1) by whether the worker has free parking there. TTS 2022 Trip table, mode_prime by free_park, pd_dest In 1, purp_dest2022 In 10. An association, not a cause.',
    'yes': modes(b, ['Yes']), 'no': modes(b, ['No'])}

def hourly(name):
    t = table(name); out = Counter()
    for k, v in t.items():
        if k.strip().isdigit(): out[int(k) // 100] += v['Auto driver']
    return out
a, o = hourly('trips_into_pd1_by_hour_mode_2022.txt'), hourly('trips_out_of_pd1_by_hour_mode_2022.txt')
net, run = {}, 0
for h in range(4, 28):
    run += a[h] - o[h]; net[h + 1] = round(run)   # cars driven in and still there at the end of hour h
reel['downtownCars'] = {'at13': net[13], 'peakHour': max(net, key=net.get), 'peak': max(net.values()), 'byHour': net,
                        'note': 'Auto-driver trips into PD 1 from elsewhere minus auto-driver trips out, from 4 a.m. (TTS 2022 Trip table, start_time x mode_prime). Cars driven in, not cars of downtown residents.'}

gp = json.load(open(os.path.join(DATA, 'parking.geojson')))['features']
pdg = json.load(open(os.path.join(TTS, 'pd2022.geojson')))['features']
from shapely.geometry import shape as _s, Point
from shapely.ops import unary_union
PD1 = unary_union([_s(f['geometry']) for f in pdg if f['properties']['PD_no'] == 1 and f['properties']['Reg_no'] == 1])
lots = [f for f in gp if f['properties'].get('c') == 'gp' and PD1.contains(Point(f['geometry']['coordinates']))]
reel['greenpPd1'] = {'lots': len(lots), 'garages': sum(f['properties']['t'] == 'g' for f in lots),
                     'spaces': sum(f['properties']['cap'] for f in lots), 'source': 'parking.geojson Green P (City list, 2019) inside PD 1'}

# ---- Parking supply (raw/parking/supply/)
SUP = os.path.join(RAW, 'parking', 'supply')
occ = list(csv.DictReader(open(os.path.join(SUP, 'occupancy.csv'), encoding='utf-8-sig')))
lastq = max((r['Year'], r['Quarter']) for r in occ)
gpos = {'CP' + f['properties']['id']: f['geometry']['coordinates'] for f in gp if f['properties'].get('c') == 'gp'}
def occsum(rows):
    w = [(float(r['Total Available Spaces'] or 0), float(r['Average Daily Peak Occupancy %'].strip('%'))) for r in rows if r['Average Daily Peak Occupancy %'].strip('%')]
    return {'carParks': len(rows), 'spaces': round(sum(float(r['Total Available Spaces'] or 0) for r in rows)),
            'peakOccupancyPct': round(sum(a * b for a, b in w) / sum(a for a, _ in w)), 'carParks85plus': sum(1 for _, o in w if o >= 85)}
cur = [r for r in occ if (r['Year'], r['Quarter']) == lastq]
reel['greenpOccupancy'] = {'quarter': ' '.join(lastq), 'citywide': occsum(cur),
    'pd1': occsum([r for r in cur if r['Car Park Number'] in gpos and PD1.contains(Point(gpos[r['Car Park Number']]))]),
    'note': "City of Toronto Open Data 'Parking Occupancy' (Toronto Parking Authority): car parks with counts, average daily peak occupancy, weighted by spaces. Placed with the 2019 Green P list by car park number; car parks not on that list are counted citywide only.",
    'source': 'raw/parking/supply/occupancy.csv'}
fy = list(csv.DictReader(open(os.path.join(SUP, 'front_yard.csv'), encoding='utf-8-sig')))
reel['frontYardLicences'] = {'licences': len(fy), 'spaces': round(sum(float(r['LICENSED_SPACES'] or 0) for r in fy)),
    'byType': dict(Counter(r['PARKING_TYPE'] for r in fy)),
    'source': "City of Toronto Open Data 'Residential Front Yard Parking': homes licensed to park on the front yard, a widened driveway or the boulevard"}
reel['tpaInventory'] = {'onStreetSpaces': 21677, 'offStreetSpaces': 41000, 'offStreetLocations': 307, 'onStreetAdded2024': 750,
    'source': 'Toronto Parking Authority 2024 Budget Notes (City of Toronto, backgroundfile-241938): "21,677 on-street, and over 41,000 off-street parking spaces at 307 locations"; TPA 2024 Annual Report: 750 new on-street spaces in 2024. No downtown split is published.'}

vz = os.path.join(RAW, 'vehicles', '2025_vps.zip')
old = os.path.join(TTS, 'cars.json')
if not os.path.exists(vz) and os.path.exists(old):   # the zip is gitignored: keep the last run's figure
    prev = json.load(open(old)).get('registered2025')
    if prev: reel['registered2025'] = prev
if os.path.exists(vz):
    z = zipfile.ZipFile(vz)
    name = next(n for n in z.namelist() if 'Report3' in n)
    for row in csv.DictReader(io.TextIOWrapper(z.open(name), encoding='latin-1'), delimiter='\t'):
        if row['COUNTY'].strip() == 'METRO TORONTO' and row['VEHICLE_CLASS'].strip() == 'PASSENGER':
            reel['registered2025'] = {'passengerFitActive': int(row['FIT-ACTIVE']), 'passengerAllStatuses': int(row['TOTAL']),
                                      'source': 'Ontario vehicle population 2025, Report 3, county METRO TORONTO (the City), class PASSENGER, status FIT-ACTIVE'}
json.dump(reel, open(os.path.join(TTS, 'cars.json'), 'w'), indent=1)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ('byHour', 'note', 'source')} if isinstance(v, dict) else v for k, v in reel.items()}, indent=1))
