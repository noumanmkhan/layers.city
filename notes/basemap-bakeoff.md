# Basemap bake-off (dev prototype, December 1, 2026)

The question: which basemap makes Layers nicer to zoom into and browse around at street level. Toronto only, on
`dev`, never merged to main.

- Page: `docs/toronto/basemaps/` → https://dev-layers-city.nouman-m-khan.workers.dev/toronto/basemaps/ (noindex, linked
  from nowhere). Five synced panes (centre, zoom, bearing, pitch), five preset views, **Solo** (`?only=B`) for the phone,
  with A–E buttons that keep the view, a frame-time counter and a **Bench** button (the scripted zoom below).
- Every pane draws the same overlay: the 158 neighbourhood lines (white case under a dark line, as on the map) and 16
  neighbourhood names. Names use each style's own fonts (Inter on A, Noto Sans on B–D, system font on E), since a
  MapLibre style can have only one glyph server.
- A loads the live map (`/toronto/`) in a frame with its default layers on except Neighbourhoods (the shared overlay
  replaces it), panels hidden, light theme.
- B–D load MapLibre GL JS **6.18.0** as an ES module on this page only (the site stays on 5.24.1). 3D buildings from
  MapLibre zoom 15, tinted by height from warm white to cool grey, with a soft light so they stay pale.
- Screenshots (gitignored): `Claude outputs/basemap-bakeoff/`: `<variant>-<preset>.png` at iPhone size (390×844 @2x)
  and `grid-<preset>.png` (1440×900 @2x), each taken 9 s after the panes were ready, headless Chrome with SwiftShader.

## Results

| | Look | Street-level detail | Our overlay on top | Preset 1 cold load: data, requests (tiles) | Scripted zoom, SwiftShader (GPU) | Cost and limits | Attribution required | Adopting it for real |
|---|---|---|---|---|---|---|---|---|
| **A** Current Layers | Our own curated look: cream city, pink/tan land use, yellow highways, subway and GO lines, landmarks, short name lists | Building outlines from z15 (Overture), main and collector streets only: **no local streets**, no street names on residential blocks, stops at MapLibre z16 (site z17) | Native: it is our look | 4.41 MB, 80 requests (9 tiles, 0.10 MB: building outlines). Most of it is the map’s own layers: 59 GeoJSON/JSON files, 3.4 MB. Measured on the dev Worker | 33.5 fps, p95 50 ms, 21 frames over 50 ms (GPU: 60 fps) | Free (our Worker and R2) | Our Attributions page, already complete | Nothing (baseline) |
| **B** OpenFreeMap Liberty | Classic OSM-ish light map, busy with icons | Every street and footpath, names, house-level buildings with real heights (OpenMapTiles `render_height`), shops and transit icons; tiles stop at z14 (overzoomed past it) | Reads well; the dark lines hold against the grey-beige land, names compete with POI icons | 1.42 MB, 19 requests (5 tiles, 0.79 MB) | 47.7 fps, p95 33 ms, 1 frame over 50 ms (GPU: 60 fps) | Free, no key, no stated limits; volunteer-run, no SLA (donations) | “OpenFreeMap © OpenMapTiles Data from OpenStreetMap” (ODbL + OpenMapTiles CC BY) | A basemap layer under our curated layers, fading in at street zoom; strip business POIs (no-businesses rule); either keep their servers or self-host their planet build |
| **C** VersaTiles Colorful | Brighter, slightly toy-like, pink pedestrian zones | Same OSM detail in the Shortbread schema; buildings **do** carry `height`, `min_height`, `hide_3d`, so the same 3D treatment works (heights missing on most houses: 6 m default); tiles stop at z14 | Good on the pale land; the pink pedestrian fills fight our red accent | 1.23 MB, 24 requests (10 tiles, 0.55 MB) | 43.3 fps, p95 33 ms, 2 frames over 50 ms (GPU: 60 fps) | Public demo server: no SLA, fine only for this test; for real, self-host (free, open data) | “© OpenStreetMap contributors” (ODbL); landcover “ESA WorldCover 2021 (CC BY 4.0)” | Same as B, plus our own hosting (the demo server is not for production) |
| **D** Protomaps, Layers colours | Closest to ours: warm white land, soft blue water, friendly greens, white roads with warm casings, pale rounded extrusions | Full OSM street detail to z15 (one more zoom of real data than B/C), heights where OSM has them; business POIs removed, civic ones kept | Best of B–D: few competing colours, so the dark lines and names read first | 1.07 MB, 20 requests (8 range reads of the PMTiles file, 0.43 MB) | 36.3 fps, p95 50 ms, 11 frames over 50 ms (GPU: 60 fps) | Our R2 + Worker: 151 MB extract (free tier is 10 GB); about 8 range requests a cold street view, ~100–200 in a browsing session, so ~150k Worker requests/day at 1,000 sessions, inside Workers Paid’s 10M/month; edge-cached a day. **Upload blocked, see below** | “Protomaps © OpenStreetMap” (ODbL), link to protomaps.com | A new basemap layer under our curated layers, fading in at street zoom; a monthly re-extract job; self-host the fonts and sprites (today from protomaps.github.io) |
| **E** Apple MapKit JS | Apple Maps: polished, very dense with business POIs | Every street, names, POIs, building footprints; **flat**: MapKit JS has no pitch or tilt, so no 3D buildings on the web at all | Lines and names drawn by MapKit’s own overlays and annotations; readable, but Apple’s POI labels crowd them | 4.13 MB, 331 requests (55 vector tiles, 2.86 MB: separate building, POI and base tiles) | 30.1 fps, p95 83 ms, 37 frames over 50 ms (GPU: 60 fps) | Free up to 250,000 map views and 25,000 service calls a day (Apple Developer Program); past that it errors rather than bills | Apple logo and “Legal” link, drawn by MapKit, must stay visible | Replaces MapLibre entirely: every layer, label and interaction redone in MapKit’s overlay/annotation API (effectively the gl.js port again), and the no-businesses rule needs `pointOfInterestFilter` |

Load figures: the variant’s own bytes on the wire (compressed, headers included) from a cold cache, from page load
until the map was idle plus 9 s, at 1000×800. They leave out what every pane shares (the bake-off page and the
neighbourhood GeoJSON, 0.32 MB). B–D include MapLibre 6 and its helpers (389 kB, loaded once whichever basemap is
used). A was measured on the dev Worker (compressed, as served); B–E against localhost, where only the page and the
overlay (left out above) come from the local server. E leaves MapLibre out. D was measured against a local range server serving the same file R2 would.

Smoothness: the page’s **Bench** flies from preset 5 (GTA) to preset 1 (Union, pitch 55) over 8 s, setting the camera
every frame, and reads `requestAnimationFrame` gaps. On the Mac’s GPU (Apple M4, Chrome) every variant held 60 fps with
no frame over 17 ms, so it can’t separate them. The SwiftShader figures (CPU rendering) stand in for a weak GPU; read
them as an order, not as phone numbers. **Run Bench on the iPhone in Solo for the real figure.**

## Notes per variant

- **A** is honest about today: at preset 4 (a Scarborough street) it shows buildings on a land-use tint and no streets
  at all, and it stops one zoom short of the others.
- **B and C** tiles end at z14; MapLibre overzooms them, so lines and labels stay sharp but there’s no extra detail
  past z14. Both show cafés, restaurants and shops: adopting either means filtering them out (the website’s
  no-businesses rule, November 17, 2026).
- **D** uses `fill-extrusion-rounded-corner-distance` (1.5 m; a layout property, MapLibre ≥ 6.2). The corners are subtle
  at these zooms. Building heights come from OSM, so many houses get the 6 m default.
- **E** sync: MapKit JS has `center`, `cameraDistance` (metres) and `rotation`, no pitch, so E always stays flat and
  ignores the shared pitch. Zoom maps to `cameraDistance` through a factor measured once per load (set a region exactly
  as tall as the pane at zoom 14, read back the distance). At pitch 0 and zoom 16.6 its scale matched B–D within a few pixels
  (Nassau to St Andrew Street: 300 px vs 296 px); at zoom 13 it comes out about 15% wider, so the mapping drifts away from
  the zoom it was measured at. Names are added from zoom 10, as on the MapLibre panes. MapKit fires only `region-change-start`/`-end`, so the page polls in between
  to keep the other panes following during a drag. Rotation sign checked by eye (grid-aligned streets at bearing −17°).
  The tokens: `mapkit-config.js` (gitignored, localhost), or pasted once per browser into pane E (kept in
  `localStorage`). The dev token is limited to `*.nouman-m-khan.workers.dev`.

## Blocked: Protomaps tiles on R2

`.github/workflows/basemap-tiles.yml` (dev only) cuts `cities/toronto/region.json`’s GTA box out of the latest
Protomaps daily build (20261201, max zoom 15, 151 MB, 84 range requests to make) and uploads it to
`layers-city-tiles/toronto/basemap-protomaps.pmtiles`, which the Worker already serves at `/tiles/` (the same
Worker-and-R2 setup as the Protomaps Cloudflare guide, so no new bucket or Worker code was needed). The extract worked;
the upload failed with **403 Authentication error**: `CLOUDFLARE_API_TOKEN` was narrowed on December 1 to deploying the
Worker only. Until a token with R2 write is available (or the file is uploaded by hand), pane D on the dev preview says
the tiles aren’t there; on localhost it reads a local copy. To finish: give the token R2 Object Write on
`layers-city-tiles` (or upload the file in the dashboard under that key), then re-run the workflow.

## Reading the numbers

- Lightest street view: **D** (1.07 MB), then C and B. A spends 3.4 MB on its own layers, which stay whichever basemap
  goes underneath, so a basemap under A would add roughly B–D’s figures to A’s, minus the 0.1 MB of building outlines
  it would replace. E is the heaviest by far (331 requests).
- On a CPU renderer B and C (tiles end at z14, fewer features per tile) are the smoothest, D a little behind (z15 tiles
  carry more), A and E the roughest. On a real GPU all five hold 60 fps. The iPhone run decides it.
- Free and ours to keep: D (our R2) and B/C self-hosted. B is free as a service but volunteer-run. E is free under
  250k views a day but takes MapLibre and the curated look with it.
