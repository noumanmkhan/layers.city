#!/usr/bin/env bash
# Rebuild docs/toronto/data/*.geojson and docs/toronto/index.html from the inputs in cities/toronto/raw/.
# Needs: python3 with shapely; node (npm install at the repo root brings mapshaper).
set -euo pipefail
cd "$(dirname "$0")"
[ -d ../../node_modules ] || (cd ../.. && npm install --silent)
mkdir -p tmp ../../docs/toronto/data
python3 regions.py
python3 subway.py
python3 build.py
python3 streets.py
python3 landmarks.py
python3 go.py
python3 ferries.py           # Island and airport ferries from the City centreline (raw/ferries/, fetch_ferries.py by hand)
python3 profiles.py
[ -f raw/canopy/canopy.json ] && python3 ../../engine/canopy.py toronto   # after profiles: tree canopy per unit (fetch-canopy.yml)
python3 parking.py            # after profiles: Green P, EV chargers, permit areas and each neighbourhood's permit share (fetch-toronto-parking.yml)
python3 tickets.py            # after parking: parking ticket hotspots and each neighbourhood's tickets (needs duckdb; without raw/parking/tickets/ it re-applies tickets_nbhd.json)
python3 cars.py               # after tickets: cars per household by neighbourhood (TTS 2022; without raw/tts/zones2022/ it re-applies raw/tts/cars_nbhd.json)
python3 ../../engine/facts.py toronto   # after profiles: what makes each unit stand out
python3 ../../engine/skyscrapers.py toronto   # towers 150 m+ from raw/skyscrapers/wiki.json (fetch-skyscrapers.yml)
python3 heritage.py
python3 institutions.py       # universities, colleges, hospitals: points, written straight to docs
python3 faith.py              # places of worship and halal/kosher shops: points, written straight to docs
python3 french_schools.py     # French-language and immersion schools: points, written straight to docs
[ -f raw/schools/ontario_schools.csv ] && python3 schools.py   # every public school, by level, with French programs (fetch-toronto-schools.yml)
python3 nearby.py             # after institutions: points for the card's Nearby section
[ -f raw/nearby/green_spaces.geojson ] && python3 parks.py   # park outlines with their amenities, written straight to docs (fetch-toronto-nearby.yml)
[ -f raw/nearby/rec_facilities.json ] && python3 sports.py   # pools, rinks, fields and courts for Sports & rec, written straight to docs (fetch-toronto-nearby.yml)
[ -d raw/gta_basemap ] && python3 gta_basemap.py   # after streets and parks: OSM roads, parks and land use beyond the city (fetch-gta-basemap.yml)
OUT=../../docs/toronto/data
simplify () { npx mapshaper -i "tmp/$1.geojson" -simplify interval="$2" keep-shapes -o "$OUT/$1.geojson" precision=0.00001 format=geojson -quiet; }
simplify areas 10; simplify base 40; simplify bia 5; simplify boroughs 10; simplify heritage 3
simplify federal 10; simplify neighbourhoods 10; simplify wards 10
npx mapshaper -i tmp/highways.geojson -simplify interval=6 -o $OUT/highways.geojson precision=0.00001 -quiet
npx mapshaper -i tmp/streets.geojson -simplify interval=6 keep-shapes -o $OUT/streets.geojson precision=0.00001 -quiet
npx mapshaper -i tmp/collectors.geojson -simplify interval=6 -o $OUT/collectors.geojson precision=0.00001 -quiet
[ -f tmp/gta_streets.geojson ] && npx mapshaper -i tmp/gta_streets.geojson -simplify interval=8 -o $OUT/gta_streets.geojson precision=0.00001 -quiet
[ -f tmp/gta_collectors.geojson ] && npx mapshaper -i tmp/gta_collectors.geojson -simplify interval=8 -o $OUT/gta_collectors.geojson precision=0.00001 -quiet
[ -f tmp/landuse.geojson ] && npx mapshaper -i tmp/landuse.geojson -simplify interval=20 -filter-slivers min-area=15000 -o $OUT/landuse.geojson precision=0.0001 -quiet
npx mapshaper -i tmp/gta_highways.geojson -simplify interval=15 -o $OUT/gta_highways.geojson precision=0.00001 -quiet
npx mapshaper -i tmp/go_lines.geojson -simplify interval=40 -o $OUT/go_lines.geojson precision=0.00001 -quiet
npx mapshaper -i tmp/go_lines_416.geojson -simplify interval=40 -o $OUT/go_lines_416.geojson precision=0.00001 -quiet
npx mapshaper -i tmp/subway_lines.geojson -simplify interval=5 -o $OUT/subway_lines.geojson precision=0.00001 -quiet
python3 school_wards.py      # after wards are simplified: trustee wards are unions of City wards
[ -d raw/gta_card ] && python3 gta_card.py   # after base and gta_parks: Nearby points and ridings beyond the city (fetch-gta-card.yml)
[ -f raw/gta_tracts/profile.json ] && python3 tracts.py   # the lens beyond the city, by census tract (fetch_gta_tracts.py)
python3 representatives.py   # after the boundaries above (and gta_card.py): it matches names against them
python3 gta_places.py        # likewise: names each community's municipality from base
[ -f raw/drive_times.json ] && python3 ../../engine/drive.py build toronto   # after base is simplified: adds drive times to it
python3 ../../engine/regions.py toronto   # outlines for Focus on a county / region
[ -f raw/construction/osm.json ] && python3 ../../engine/construction.py toronto   # after streets: lines being built (fetch-construction.yml)
[ -f raw/closures/permits.json ] && python3 ../../engine/closures.py toronto       # after construction: closures from that work (fetch-closures.yml, daily)
[ -f raw/closures/events.json ] && python3 ../../engine/events.py toronto         # special-event closures (races, parades), also daily
[ -f raw/surface/routes.json ] && python3 ../../engine/surface.py toronto       # streetcars and buses from the agency GTFS (fetch-surface.yml)
[ -d raw/changes ] && python3 ../../engine/changes.py toronto   # what's changing: applications and permits (fetch-changes.yml, weekly)
[ -f raw/heritage_buildings.json ] && python3 ../../engine/heritage_buildings.py toronto   # protected buildings (fetch-heritage-buildings.yml, monthly)
[ -f raw/bikes.geojson ] && python3 ../../engine/bikes.py toronto   # bike lanes (fetch-bikes.yml, monthly)
[ -f raw/voting/places.geojson ] && python3 voting.py   # where to vote: subdivisions and voting places (fetch-voting.yml, daily in October)
[ -f raw/collection/areas.geojson ] && python3 collection.py   # curbside collection areas and calendar for the card (fetch-toronto-collection.yml, monthly)
[ -f raw/cameras/rlc_charges.json ] && python3 cameras.py   # red light cameras and former speed cameras (fetch-cameras.yml, monthly)
python3 ../../engine/addresses.py toronto   # after streets and collectors: how addresses work (cities/toronto/addresses.json)
python3 ../../engine/badges.py toronto    # neighbourhood badges: drawings in badges/, the rest as fitted names
python3 ../../engine/assemble.py toronto
python3 ../../engine/places.py toronto   # a static page per place for search and link previews, plus the site's sitemap.xml
[ -f history.json ] && python3 ../../engine/history/build.py toronto   # after the published layers: the transit history page (ttc-history/)
[ -f buildline.json ] && python3 ../../engine/buildline/build.py toronto   # after the published layers and profiles: Build the Line (build-the-line/)
[ -f commute.json ] && python3 ../../engine/commute/build.py toronto   # the commute explainer (downtown-weekday/), from the TTS exports in raw/tts/
[ -f rideshare.json ] && python3 ../../engine/rideshare/build.py toronto   # the ride-hail explainer (rideshare-day/), from rideshare/*.json; rebuild those with rideshare.py after downloading raw/ptc/
[ -f cycling.json ] && python3 ../../engine/cycling/build.py toronto   # the cycling explainer (cycling-since-2016/), from cycling/*.json; rebuild those with cycling.py after downloading raw/bikeshare_rides/
echo "Done. Preview: cd docs && python3 -m http.server 8000"
