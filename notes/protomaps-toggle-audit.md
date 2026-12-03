# Protomaps basemap under the Toronto map: toggle and mode audit (dev, December 1, 2026)

The Protomaps basemap (the bake-off's Layers-palette restyle, `notes/basemap-bakeoff.md`) drawn under the real Toronto
map on `dev`. Toronto only, switched on by `"basemap"` in `cities/toronto/city.json`; other cities have no such entry and
draw exactly as before.

## What was built for the audit (first cut)

- `engine/gl.js`: a new pane `bm` between `base` (our land, land use, building outlines) and `fill`. Empty in every
  city without a basemap.
- `engine/map.js`, "Street-level basemap": loads `@protomaps/basemaps@5.7.2` (jsdelivr, like MapLibre), reads the
  PMTiles extract from R2 (`/tiles/toronto/basemap-protomaps.pmtiles`, the bake-off file), and adds its layers to `bm`,
  with its street names at the top of the `hwy` pane: under the region mask and focus dims, and placed after every name of ours.
  - Never drawn: the background and `earth` (our land is the land), places, POIs (no businesses on the website),
    shields, addresses, water and island names, major-road and highway names, names in tunnels (the PATH walkway).
  - Zoom handoff: every basemap layer fades in from site zoom 14 (opacity 0) to 15 (full). City and regional views
    are pixel-identical to today's dev map (screenshot diff: 0.00% at zoom 12 and 10).
  - Theme: a dark-flavour repaint on theme change (Protomaps' own `dark` flavour with our water colour).
- Credits: the map's credit line and the Attributions page name Protomaps and © OpenStreetMap contributors (ODbL).

Screenshots (gitignored): `Claude outputs/protomaps-audit/` — `toggles/t-<id>-<on|off>.png` (each toggle flipped from
its default at a street-level spot where it matters), `modes/m-*.png`, `baseline/` (today's dev map), `first/`.
Headless Chrome with SwiftShader, 1280×820 (phone: 390×844 @2x), 9 s after the map loaded.

## Results

OK = reads as today plus the new detail. **Clash** = the basemap fights a curated layer or undercuts a toggle.
**Fixed** = a small fix already in. Everything is at street zoom (15–17) unless noted; below zoom 14 nothing changes.

### Layer toggles (Places)

| Toggle | Result | Notes |
|---|---|---|
| Neighbourhoods (off) | OK | |
| Neighbourhood badges (off) | OK | |
| Known-as names (off) | OK | Basemap place and neighbourhood names never drawn, so nothing takes their place. |
| Former cities (on) | OK | Translucent fill sits over the basemap; streets read through it. |
| Old Toronto areas (on) | OK | Same. |
| Landmarks (off) | OK | No basemap POIs fill the gap. |
| Hospitals (on) | OK | Basemap hospital grounds are a faint pink under our icons. |
| Skyscrapers (on) | OK | |
| Heritage districts (on) | OK | |
| Heritage buildings (on) | OK | Diamonds and names read over the street grid. |
| Business Improvement Areas (on) | OK | |
| **Buildings (off)** | **Clash** | The basemap's own buildings stay (`t-bldg-off`). Two building sources overlap when on: our Overture outlines (darker) and OSM's (paler), a few metres apart. |
| **Land use (off)** | **Clash** (mild) | The basemap's land-use tints (school, industrial, hydro corridors) stay (`t-landuse-off`). |

### Outdoors, Discover

| Toggle | Result | Notes |
|---|---|---|
| **Parks (off)** | **Clash** | The Don Valley and every park stay green (`t-parks-off`). When on, our City park shapes and the basemap's OSM parks overlap in two greens. |
| Sports & rec (on) | OK | |
| Public art, Local history, Viewpoints, Arts spaces, Nature spots, Community places (on) | OK | Icons read over the detail. |

### Getting around

| Toggle | Result | Notes |
|---|---|---|
| Subway & LRT (off) | OK | The basemap draws no subway (it's in tunnels). |
| **GO Transit trains (off)** | **Clash** (mild) | Thin grey basemap rail lines stay along the corridors (`t-go-off`). |
| GO buses (on) | OK | |
| Ferries (on) | OK | Our routes over the basemap's water; the island parks and Billy Bishop's runways come from the basemap. Faint basemap boundary lines run across the lake (`t-ferry-on`): see "Boundaries" below. |
| **Highways (off)** | **Clash** | The basemap's own pale-yellow highways stay (`t-hwy-off`, and the "Explore downtown" view, which leaves Highways off). |
| Streetcars (on), Bus routes (on) | OK | |
| **Main streets (off)**, **Collector streets (off)** | **Clash** | The basemap's major roads stay, so turning them off changes little (`t-streets-off`, `t-coll-off`). When on, our street and the basemap's road under it are a few metres apart (a doubled edge on curves). |
| Bike lanes, Bike Share (on) | OK | |
| Yonge: East and West (on) | OK | |

### What's changing, Education, Driving, Representation, Community & Faith, Lenses

| Toggle | Result | Notes |
|---|---|---|
| New development, Transit under construction, Road closures, Special events | OK | |
| Schools, Colleges & universities | OK | Basemap campus grounds read as a pale beige under the icons. |
| Green P, Permit parking areas, EV chargers, Red light cameras, Former speed cameras | OK | |
| City wards, Provincial and Federal ridings, School board wards | OK | |
| Libraries & community centres, Places of worship, Halal & kosher food | OK | |
| Neighbourhood lens | OK, with the parks issue | Tint reads; the basemap's greens show through as olive patches in a view that has Parks off. |
| Suburban lens | OK | |

### Modes and views

| Mode | Result | Notes |
|---|---|---|
| City and regional views (zoom 9–13) | OK | Pixel-identical to today's dev map at zoom 10, 12 and 14. |
| Zoom handoff | **Fixed** | Layers with their own zoom ramp (parks) popped in at zoom 14; now every layer fades 14→15. |
| **Doubled street names** | **Fixed** | "Front St W" next to "Front Street West", "Gardiner Expressway" over our shield, "PATH" on the underground walkway. Now only local-street names from the basemap, none in tunnels. Main streets, highways, water, islands and places are named by us alone. |
| Lenses ("Know your city", "Where to live") | **Clash** (from Parks) | Tint reads well over the new colours; the presets turn Parks off but basemap greens stay. |
| Election view (checked with the clock set to November 1) | OK | Ward shading, chips and cards read over the detail. |
| Place focus (dim outside a neighbourhood) | OK | The dim sheet covers the basemap the same way it covers our land. |
| Route focus | OK | |
| **Views: "Who represents me"** | **Clash** | Only Main streets on, yet the basemap's buildings and parks show under the ward shading (`m-view-civic`). |
| Views: "Explore downtown", "Getting around" | **Clash** | Highways off but drawn (as above). |
| Compare pin, pin, What's here | OK | |
| Tour | OK | Starts at the city view, where nothing changes. |
| **3D button** | **Decision** | The basemap's buildings are flat (the bake-off's extrusions aren't in yet): our tower columns and landmark models rise from a flat city. See decision 3 below. |
| **Dark theme** | **Clash** | Protomaps' own dark flavour: cooler, darker and browner than our dark palette (`m-dark-z16`, `m-dark-union`); it re-themes on the switch, but needs a dark restyle to match. |
| Phone layout (390 px) | OK | Street names are a touch small at @2x. |
| **Region view, far edges** | **Clash** | The extract covers `region.json`'s box (43.25–44.55 N, 80.2–78.4 W), but the map can pan to `view.max` (43.05–44.75 N, 80.6–78.2 W): at zoom 15 near the edge there's no street detail (`m-regionview-z15-farnorth`). |
| Save as image | OK | Waits for the basemap tiles (it already waits for every source); the stamped credits include "Street-level basemap: Protomaps, © OpenStreetMap contributors (ODbL)" (`m-save-image`). |
| Locate, Along the way links | OK by construction | Locate pans the map (same as a pin); the Along links are panel rows. Neither draws on the map. |
| **Boundaries** | **Clash** (mild) | Basemap municipal boundary lines (thin grey) across the lake and between towns, beside our own boundaries. |

### Speed (scripted zoom regional → street, iPhone viewport 390×844 @3x, two runs each)

| | SwiftShader (stand-in for a weak GPU) | Mac GPU (Apple M4) |
|---|---|---|
| Today's dev map | 13.2–13.5 fps, median 67 ms, p95 100–117 ms | 60 fps, no frame over 17 ms |
| With the basemap | 11.7 fps, median 83 ms, p95 217–233 ms | 58–60 fps, one 233 ms frame (first tiles) |

About 13% fewer frames on a CPU renderer, with the worst frames doubled as the street detail fades in. On a real GPU
both hold 60 fps. Worth an iPhone run once the decisions below cut the layer count.

## Decisions to sign off (the big fixes)

1. **Who draws what (duplicates).**
   - Ours: land and shoreline, highways, main and collector streets, rail and transit, ferries, boundaries, every place name.
   - Basemap: local and service streets, paths, their names, water detail (ponds, streams, slips) in our water colour,
     the runway and pier shapes.
   - Basemap highways, major roads, rail lines and boundaries never drawn.
2. **Tie basemap classes to our toggles**, so a toggle off makes the class disappear.
   - Basemap parks, woods and green space follow **Parks**.
   - Land-use tints (school, hospital, industrial, pedestrian, beach, aerodrome) follow **Land use**.
3. **Buildings: one source.** Drop the basemap's buildings; ours (Overture) stay the Buildings layer. Overture has a
   height on more buildings than OSM, so ours would also be the 3D source: extruded only in 3D mode, from zoom 15,
   pale and tinted by height like the bake-off.
   - Rounded corners need MapLibre 6; the site stays on 5.24.1, so square corners.
   - With a shaded mode on (lens, election, focus dim), the extrusions flatten.
4. **Dark theme:** a hand-made dark flavour from our dark palette (land `--city`, water `--water`, roads a step lighter
   than land, greens muted), switched with the theme as now.
5. **Coverage:** re-cut the extract to `view.max` (about 25% more area; est. 190–200 MB, well inside R2's free 10 GB).
   No world low-zoom file is needed, since the basemap is hidden below zoom 14.
6. **Zoom crossover stays at 14 → 15** (site zoom).
   - Below 14 our main and collector grid carries the map, and local streets would be clutter at city scale.
   - Zoom 15 is where our building outlines already start and blocks become readable, so local streets and their
     names arrive with them.

## Signed off (December 3, 2026) and what was done

1. **Who draws what:** as proposed. The basemap adds only local, service and other streets and paths (with their
   casings and bridges), local-street names (none in tunnels), water detail, piers, runways and taxiways. Its
   background, earth, highways, major roads, links, rail, boundaries, buildings and every other name are never drawn
   (`BM_KEEP` in map.js lists what is).
2. **Tied to our toggles:** parks, urban green and zoo grounds join the Parks layer's group; hospital, school,
   industrial, beach, pedestrian, aerodrome, runway and taxiway join Land use. Turning either off (or a view or lens
   preset that does) hides them. The civic view is now clean.
3. **Buildings:** ours only. Toronto's Buildings layer has `"extrude": true`: in 3D the Overture outlines rise to their
   height (`h`, else floors × 3.2 m, else 6 m) from site zoom 15, pale, cooler as they get taller (`--bldg` →
   `--bldg-tall`), square corners (MapLibre 5). Flat again whenever a lens, the suburban lens, the election view or a
   focus dim is on, and hidden with the Buildings toggle. Other cities' 3D is unchanged (no `extrude`).
4. **Dark theme:** a hand-made flavour from our dark palette (`--bm-*` variables in template.html, re-read on the
   theme switch). Three options were drawn for the user (`Claude outputs/protomaps-audit/dark-options/`); option 1,
   "Lifted streets", is in until one is chosen.
5. **Coverage:** `basemap-tiles.yml` now cuts `view.max` from city.json (-80.6,43.05,-78.2,44.75).
6. **Crossover:** unchanged, 14 → 15.

Checked locally after the fixes: zoom 10, 12 and 14 are 0.00% different from today's dev map.

## Refreshing the extract (by hand, about quarterly)

On the Mac, with the `pmtiles` CLI (`brew install pmtiles`) and a Wrangler login (`npx wrangler login`), one command.
It takes yesterday's daily build, since today's may not be published yet:

```bash
D=$(date -v-1d +%Y%m%d) && pmtiles extract https://build.protomaps.com/$D.pmtiles /tmp/basemap.pmtiles --bbox=-80.6,43.05,-78.2,44.75 --maxzoom=15 && npx wrangler@4 r2 object put layers-city-tiles/toronto/basemap-protomaps.pmtiles --file /tmp/basemap.pmtiles --content-type application/octet-stream --remote
```

- The bbox is Toronto's `view.max` in city.json (west, south, east, north), the farthest the map can pan.
- The Worker edge-caches tiles for a day, so a new file shows within 24 hours.
- The dev-only workflow `.github/workflows/basemap-tiles.yml` does the same in Actions with the deploy token. It stays
  manual: nothing schedules it.
