# City Layers: notes for Claude sessions

This repo is the **map** (live at https://layers.city/toronto/) and the small
maps hub page at https://layers.city/. The landing page for
noumankhan.ca is a separate repo and a separate project. If you were opened to work on
the landing page, stop and say so; don't change this repo.

## Branches: work on `main`; `dev` only for experiments
- Since October 19 the user works directly on `main` (his decision): commit and push finished, tested work to
  main. `main` is the live site: every push to it that touches docs/ deploys to layers.city, so test in a browser
  (desktop and phone, light and dark, every city an engine change touches) before each push, as always.
- Keep `dev` for truly experimental features only, and only when the user says a feature is experimental (or asks
  for it on dev). Pushes to dev run no workflows and deploy nothing. To release such a feature: on dev, merge
  origin/main, rebuild and test, then `git checkout main && git merge --ff-only dev` (or a normal merge if main
  has moved) and push main.
- The fetch jobs keep committing data to main every day: `git pull --rebase origin main` before starting and
  again right before pushing. If a built file (docs/<city>/data/*) conflicts, take main's copy and rebuild that
  city rather than hand-merging it.
- An unlisted city (`"unlisted": true` in its city.json) is live at its URL but kept off the hub
  page and sitemap, so it can be built on main.
- **Fact sheets** (printable neighbourhood profiles: `engine/profiles/`, `docs/<city>/profiles/`, at
  /toronto/profiles/ and /nyc/profiles/) launched October 18 (New York October 19, Chicago November 7). Each city's settings and wording
  are in `cities/<city>/factsheet.json` (and badge colours in `factsheet.css`); keep the engine free of city names.
  The sheets are linked from the hub card and each Guide page (places.py writes those
  links and the sitemap entry). `.github/workflows/refresh-fact-sheets.yml` rebuilds them after the routes, parking
  and bike-lane fetch jobs and monthly re-fetches the walk network, walk times, ramps and drive times; deploy.yml
  lists it, so its commits go live. By hand: `python3 engine/profiles/build.py <city>` after the map's data changes.
- **Routes from here** (`engine/routes/build.py` and `page.html`, `cities/<city>/routes.json`, pages at
  `docs/<city>/routes/`; Toronto October 27, Chicago November 7 with timetable times only): nearby stops and where each route goes from them. Linked from the hub
  card, the sitemap (places.py) and the map's Getting around group (city.json `pageLinks`, rows that open a page).
  Built from `raw/surface/` and the map's published layers; the engine names no city.
  `refresh-fact-sheets.yml` rebuilds it with the fact sheets. By hand: `python3 engine/routes/build.py <city>`.
  Live next-bus times come from `worker/arrivals.js`, which the site's Worker (`worker/index.js`) runs for
  /api/arrivals (it was a Cloudflare Pages Function until December 2026 and keeps that `onRequestGet({request, env})`
  shape). It reads the agency's GTFS-realtime trip updates through a 20 s edge cache with a hand-written protobuf scan
  (keep it lean for speed; since November 14, 2026 the Workers Paid plan allows 30 s of CPU a request, not the free
  plan's 10 ms). A city turns it on with `"live": {"api": ...}` in routes.json and
  a feed URL in the function's FEEDS (Melbourne, November 14: bus, tram and metro feeds with the PTV_GTFSR_KEY secret
  in a KeyID header; its bus route ids come from the trip id via `data/route_numbers.json`, routes.json `live.numbers`).
  Chicago has no GTFS-realtime feed: FEEDS.chicago.provider asks the CTA's Bus Tracker and Train Tracker for the stops
  asked about (keys CTA_BUS_KEY, CTA_TRAIN_KEY; 'L' platforms are stop ids 30000-30999). Vancouver: TransLink's feed
  (TRANSLINK_KEY), buses only; SkyTrain is in routes.json `live.none`.
  Worker secrets are set by deploy.yml from main only (list them in its "Publish the Worker" step). Test it on a preview branch first (deploy.yml with `-f branch=<name>`).
  Subway and LRT come from `raw/surface/rapid_*.json` (fetch_surface.py, surface.json `rapid`: each shape lists its
  platforms in order); the function reads the subway feed only when the page sends `rapid=1`. The TTC publishes no
  live data for Lines 5 and 6 (routes.json `live.none`): the page shows their frequency. A route that isn't running shows its next
  scheduled departure from `docs/<city>/routes/data/sched/<bucket>.json`, which the build splits out of
  `raw/surface/sched.json` (fetch_surface.py writes it when surface.json has `"sched": true`; contract section 15). surface.json `gtfs.fallback`
  ends with the Mobility Database's archived October 27 schedule while the City's file is an empty zip: drop it
  once the City's file is fixed.
  The iOS app rebuilds this page natively (its 1.1 Transit tab) from `city.json` `transit` (assemble.py writes it
  from routes.json) and contract section 15: a change to the page's files, their fields, the arrivals API or how
  the page words things goes in that section too, and the contract is copied to the app repo.
- **Along the way** (`engine/along/build.py`, `router.js` and `page.html`, `cities/<city>/along.json`, page at `docs/<city>/along/`;
  Toronto November 16, 2026; public November 17 with its own "Along the way" card on the hub, above Transit history, a
  link in Toronto's phone panel, and the sitemap; `"unlisted": true` would write noindex and drop it from the sitemap; no map link yet):
  two places in, a few likely transit routes out (no schedules; routing in the browser), with what's a short walk from each
  stop and each end. Built from the Routes page's data (`docs/<city>/routes/data/`), so it runs after `engine/routes/build.py`
  (refresh-fact-sheets.yml does both). By hand: `python3 engine/along/build.py <city>`. Notes: the project's claude/along-the-way.md.
  For the iOS app it also publishes `docs/<city>/along/router.js` (a copy of `engine/along/router.js`, which must stay
  DOM-free) and writes city.json's `along` block (`engine/along/along_meta.py`, also written by assemble.py); contract section 18.
  Chicago (November 18, 2026, public the same day: a second "Along the way" hub card, a link in its phone panel, the sitemap): the first city after Toronto;
  Melbourne (November 19, 2026; on main since November 21, still `"unlisted": true` until the user has heard from testers): trams, Metro trains and
  buses (V/Line, coaches and Night Network buses left out);
  bringing another city: `engine/along/NEW_CITY.md` (the workflow, what Chicago and Melbourne taught, a sheet per city).
- **Discovery places** (`engine/discover/build.py`, `cities/<city>/discover.json` and `viewpoints.json`, published as
  `docs/<city>/data/discover.geojson`; Toronto November 17, 2026, Chicago November 18: murals, Chicago Landmarks, National Register; Melbourne November 19 (main November 21): the City's public art and memorials, the Victorian Heritage Register without private homes and shops): the places a city government describes in its own open
  data (Toronto: StrollTO, Public Art, Cultural Hotspot) with its descriptions quoted word for word with credit, plus
  hand-checked viewpoints. Along the way reads it (along.json's last `pois` source; tapping a place opens the text);
  so does the map's "Discover" menu (discover.json `map` writes `discover_pts.geojson`, the words in `discover_about/`,
  and `discover_attach.json` so parks, libraries and places of worship quote the words in their own popups;
  map.js `kind: "discover"`, city.json `about`);
  contract section 17. **No businesses on the website** (the user, November 17, 2026): cafés, bakeries, restaurants and
  shops are for the iOS app only. `fetch-discover.yml` refreshes it weekly and rebuilds Along; deploy.yml lists it.
  Adding a city: `scouting/discovery/BRIEF.md`, "Adding a city". By hand: `python3 engine/discover/build.py <city> --fetch`.
- **Venues** (`cities/<city>/venues.json`, `engine/venues.py`, pages at `docs/<city>/venues/`; Toronto October 18, New York
  October 19, Chicago November 7): each city's big live venues, what's on at each this fortnight from Ticketmaster's Discovery API
  (`engine/fetch_venue_events.py <city>`, secret `TICKETMASTER_KEY`) and how to get to each from across the region
  (`engine/fetch_venue_drives.py <city>`, OSRM). Each city's words, files and fares are in its venues.json "page",
  "feed" and "fares"; the engine names no city. `.github/workflows/refresh-venues.yml` fetches nightly and rebuilds the pages;
  deploy.yml lists it. Facts only: no images, prices, copy or affiliate links (the API terms forbid deriving
  revenue from it). The venue list and the fare figures in venues.json are hand-kept; `engine/places.py` adds the
  pages to the sitemap. By hand: `python3 engine/venues.py <city>`. Notes in the project's claude/venues.md.
- **Weekend brief** (`engine/weekend.py`, `docs/<city>/data/weekend.json`, October 21, 2026): what's closed and what's
  on this weekend, for the iOS app only (no web page yet). Built for every city that has inputs (planned subway closures
  from the TTC's GTFS-RT alerts via `cities/toronto/fetch_subway_alerts.py`, `events.geojson`, `raw/closures/major.json`, the Venues listing) at the
  end of *Fetch transit closures* and *Refresh venues*. Contract section 14.
- **Events** (`engine/events_page.py`, `cities/<city>/events_page.json`, page at `docs/<city>/events/`; Toronto November 3,
  2026, Chicago November 7: library programs and Park District events): the next 30 days of the City's Festivals & Events Calendar and the library's branch programs, with filters
  and "Near me" (the position stays in the browser). The page renders in the browser from `docs/<city>/events/events.json`,
  which `fetch_happening.py` writes daily with happening.json (placeless events kept, each placed one's neighbourhood), so
  the HTML is rebuilt only when its words or chrome change: `python3 engine/events_page.py <city>`.
  Since November 15, 2026 the page also shows the big venues' shows (venues.py writes `docs/<city>/venues/shows.json`
  nightly; events_page.json `shows` holds the switch's words and the merged title). The hub has one Events column; the
  Venues pages stay as the getting-there pages. The app's weekend brief is unaffected: it reads weekend.json.
- **Transit history** (`engine/history/build.py` and `page.html`, `cities/<city>/history.json`, page at
  `docs/toronto/ttc-history/`; November 7, 2026, public the same day: its own feature card on the hub, below the city
  table, and in the sitemap (places.py). `"unlisted": true` in history.json would write a noindex tag and keep it out of the sitemap). One SVG map (land, former municipalities, main streets) with
  every subway and LRT line Toronto opened, closed, cancelled or is building, and a timeline that sets each line's stage
  by year. Lines are geometry recipes plus dated, sourced events in history.json (its "_about" explains both); built
  lines are cut from the published subway layers, unbuilt ones traced along streets.geojson. Facts only, in our own
  words, never anyone's scanned plan maps; our own style, not the TTC map's. run.sh rebuilds it; by hand:
  `python3 engine/history/build.py toronto`. Research notes: the project's claude/transit-history-scouting.md.
  New York (`cities/nyc/history.json`, page `docs/nyc/mta-history/`, November 7, public the same evening; the hub shows
  both history pages as a row of two cards, `.feats`, below the city table): 123 segments from three
  sourced research passes (IRT, BMT, IND; researchers' doubts kept in each line's `_notes`). Engine additions it uses:
  `{"route": id, "from", "to"}` cuts the agency's GTFS shape (`raw/surface/rapid_routes.json`); station names can take
  `|<line>` where they repeat; `colourBy` adds a "colour by" switch (today's route colours vs the company that built it, `op`);
  page `frame: "lines"`, `units: "mi"`, `scale` years. Both cities: `badges` (official route colours; badges on built
  stretches from GTFS overlap, or a line's own `badges`; `skip` for express variants). Notes: the project's claude/mta-history-scouting.md.
- **Commute explainer** (`engine/commute/build.py` and `page.html`, `cities/toronto/commute.json`, page at
  `docs/toronto/downtown-weekday/`; November 10, 2026, public the same day with an Explainers card on the hub): people downtown hour by hour
  (residents + trips in - trips out) with a moving-dots map over the chart (commute.json `flow`: corridors cut from the
  map's published layers, each half running inward to the hub; one dot per `dots` trips), how they arrived, and a map of where downtown's workers live. Built from
  Transportation Tomorrow Survey 2022 cross-tabs the user exports by hand from the DMG's iDRS (`cities/toronto/raw/tts/`,
  kept exactly as downloaded) and the TTS 2022 planning-district boundaries (`raw/tts/pd2022.geojson`). Words and the
  mode groups are in commute.json; `"videos"` takes YouTube ids to embed. `"unlisted": false` puts it in the sitemap
  (places.py); a hub card is added by hand. run.sh rebuilds it; by hand: `python3 engine/commute/build.py toronto`.
  Notes: the project's claude/reel-downtown-daily-population.md. It was at /toronto/downtown-day/ for its first day; a hand-written redirect page stays there.
- **Ride-hail explainer** (`engine/rideshare/build.py` and `page.html`, `cities/toronto/rideshare.json`, page at
  `docs/toronto/rideshare-day/`; November 10, 2026, public the same day with an Explainers card on the hub; `"unlisted": false` puts it in the sitemap via places.py): pickups by hour and ward for
  four day types (Mon-Thu, Fri, Sat, Sun; a day runs 4 a.m. to 4 a.m.), average waits, drivers logged in city-wide,
  top ward-to-ward flows and monthly totals since 2018. Data: the City's Private Transportation Companies open data,
  downloaded by hand into `cities/toronto/raw/ptc/` (gitignored, ~4 GB; now a symlink to the external drive, see "Large raw downloads") and reduced by `cities/toronto/rideshare.py`
  (DuckDB) to the small files in `cities/toronto/rideshare/`, which are committed; the page build reads only those. Refresh:
  download the newer yearly files, edit START/END and SUPPLY_MONTHS in rideshare.py, run it, then `python3 engine/rideshare/build.py toronto`.
  Wording rules (no "surge", no "demand", drivers never placed in a ward, no Uber vs Lyft) are in rideshare.json's _about.
  Notes: the project's claude/rideshare-scouting.md and claude/reel-rideshare-day.md.
- To let the user try an experiment on dev on a phone: run the "Deploy" workflow by
  hand with branch `dev`; it publishes a preview version of the Worker at
  https://dev-layers-city.nouman-m-khan.workers.dev (live times work there too, but without the edge cache). The branch is the
  workflow's `branch` input, not the ref it runs from: `gh workflow run deploy.yml --ref dev -f branch=dev`.
  Without `-f branch=dev` it publishes main to the live site.

## Before changing anything
- Other sessions may have pushed since you last looked. Run `git fetch origin main dev` and
  rebase or merge onto the latest first, and fetch again right before pushing.
- If a push is rejected, rebase onto the new commits and keep both sets of changes.
  Never force-push.
- Before editing a file, read its current version from the repo, not from memory or an
  earlier copy.

## How the site is built
- `docs/` is the published site, served as the static assets of the Cloudflare Worker `layers-city` (`wrangler.jsonc`,
  `worker/`; custom domain layers.city; www.layers.city and maps.noumankhan.ca redirect to it). The Worker's code runs
  only for /api/* (live arrivals) and /tiles/* (map tiles from the R2 bucket `layers-city-tiles`); everything else is a
  plain file. It moved from Cloudflare Pages in November 2026 (cutover November 14, Pages deleted December 1; the
  project's claude/pages-to-workers.md). `.github/workflows/deploy.yml` (the "Deploy" workflow) publishes it with
  `wrangler deploy` on pushes to main that touch docs/, worker/ or wrangler.jsonc, and after each fetch job that commits
  to docs/ (listed in its `workflow_run`): a new fetch job that writes to docs/ must be added to that list, or its data
  won't go live until the next push. Its CLOUDFLARE_API_TOKEN can deploy only this Worker (plus Workers Routes on the
  layers.city zone).
  - `docs/index.html`, `docs/fonts/` and the icons are the **maps hub**, hand-written and
    laid out like the noumankhan.ca landing page, in the Layers.City brand (red #C8102E, pin logo).
    The plain pin is the default everywhere; the maple-leaf version (the `-ca` logo, touch icon and
    social image) is only for Canadian cities' pages, picked from `search.country` by assemble.py and places.py.
    Edit them directly, except the logo files and `docs/thumbs/`, which `assets/brand/build.py` and
    `assets/brand/outlines.py` draw: change those scripts and re-run. Print maps get
    added there as cards (a template is commented out in the HTML), with images in `docs/prints/`.
  - `docs/about/` (the "How it's built" write-up for readers such as employers), `docs/privacy/`,
    `docs/attributions/` and `docs/terms/` are hand-written pages; edit them directly. Keep about/ in step
    with the README when the architecture or principles change. The repo is public (since October 30, 2026, to keep
    GitHub Actions free; it was private October 14–30) but still all rights reserved: don't link the site's pages to
    GitHub unless the user asks. The one approved exception (the user, November 17, 2026): a place's "report an
    issue" link to the place-report issue form (`.github/ISSUE_TEMPLATE/place-report.yml`, built by `reportUrl()` in
    `engine/report.js`); issues are public, so the form asks readers not to include personal information.
    Discovery places carry a "checked" date (shown as "last checked"); `scouting/discovery/stale.py` lists those over
    180 days old and fails on any without one.
  - `docs/<city>/` is each city's map (Toronto's is `docs/toronto/`). Don't hand-edit
    `docs/<city>/index.html` or `docs/<city>/data/*`; they are build output.
    The place pages (`docs/<city>/<place>/`, the index page, `docs/sitemap.xml`, `docs/robots.txt`)
    are build output too, from `engine/places.py`.
- The map is one engine with a folder per city:
  - `engine/template.html` (page and styles) and `engine/map.js` (behaviour) are shared by every
    city. Keep them free of city names, places and data sources.
  - The map draws with **MapLibre GL JS** (since November 13, 2026; Leaflet before). `engine/gl.js` is inserted into map.js
    by assemble.py: a facade answering the Leaflet-style calls map.js makes (`map.getZoom()` etc. count zoom the Leaflet
    way, one more than MapLibre's), groups (`grp()`, addTo/remove), shapes (`geo()`), point items in shared sources
    (`label`, `icon`, `dot`, `shield`, `box`, `chip`), line `badges()`, HTML markers (`mk`) and popups. Every look is read
    from the CSS: gl.js styles hidden elements with the same class names (`.leaflet-tooltip.lbl …`, kept for that) at each
    zoom class z9–z16, so colours, widths and "#map:not(.z13) .x{display:none}" rules keep working; style new layers in
    the CSS as before. GeoJSON for MapLibre must be [lng, lat] with closed rings. Names and icons are placed by MapLibre in
    LABEL_PRIORITY order. Map labels need glyph files for each font weight used (`docs/glyphs/`, `engine/glyphs.py`).
    Notes and pitfalls: the project's claude/maplibre-migration.md.
  - `cities/<city>/city.json` holds everything city-specific on the page: text, layer list and
    files, lenses, "What's here" rows, representatives, search area. `city.css` holds the city's
    own colours (fill layers, transit lines, their swatches).
  - `cities/<city>/` also holds that city's fetch and build scripts, `raw/` inputs, `run.sh` and
    `SOURCES.md`.
  - **Large raw downloads** (multi-GB dumps used once for an explainer or Reel, e.g. `raw/ptc/`,
    `raw/bikeshare_rides/`): the user's Mac has a small internal disk and a slow external drive that is always
    attached. Work from the internal disk while a dataset is in use (the drive is slow at random reads). Once
    the build is done and its small outputs are committed, the user moves the folder to the same path under
    `/Volumes/Seagate/Developer/layers.city/` and leaves a symlink in the repo (copy with `rsync -rt`, verify
    with a dry run, then delete and `ln -s`). Gitignore such folders without a trailing slash
    (`cities/*/raw/ptc`, not `.../ptc/`) so the rule also matches the symlink. Run the move in the
    user's Terminal, not through the device bridge (about 1 MB/s).
- Rebuild a city with `cities/<city>/run.sh` (needs Python with shapely, and Node; it runs
  `npm install` at the repo root for mapshaper). After a page-only or config-only
  change, `python3 engine/assemble.py <city>` is enough.
- An engine change affects every city: rebuild and check each one.
- **Scheduled jobs are grouped by what they do, not by city** (the user's preference; consolidated November 15, 2026;
  the project's claude/actions-consolidation.md). `fetch-representatives.yml`, `fetch-voting.yml`, `fetch-parking.yml`,
  `fetch-fun.yml` and `fetch-places.yml` each cover every city, one step per city with `continue-on-error`, one commit
  at the end and a last step that fails the run if any city failed (deploy.yml and refresh-fact-sheets.yml still run
  after a failed run, since the other cities' updates were committed). A new city joins these by adding its step (and
  its name to the job's city list), not a new workflow file. When the voting-place runs and the daily election-results
  runs happen comes from `.github/elections.json` (`.github/elections.py`): add each new election there. One-off
  scouting scripts in `scouting/<folder>/` run through `scout.yml` (add the folder to its push paths).
- The City of Toronto GIS server (gis.toronto.ca) can't be reached from most sandboxes.
  `.github/workflows/fetch-streets.yml` shows the pattern: fetch it in GitHub Actions and
  commit the raw file. It also rejects bursts of parallel requests, so fetch one layer at a time.

## Apps that read this data
- An iOS app (separate repo, built with Claude Code) reads the published `docs/<city>/data/` files and
  `docs/<city>/data/city.json` (written by `engine/assemble.py`). `app-contract/DATA_CONTRACT.md`
  describes them.
- The app's repo is `noumanmkhan/layers.city.ios`; its product brief (`APP_BRIEF.md`) and `CLAUDE.md`
  live only there (restarted October 20, 2026). Features in the brief that need new published data
  (such as `weekend.json`) are built here first, then added to the contract.
- The app repo keeps a copy of `DATA_CONTRACT.md` at its root: when the contract changes here, copy
  it over there too (`app-contract/README.md`).
- When a change alters a published file, field or card row, update the contract in the same
  commit. Adding things is fine. Renaming, removing or changing the meaning or units of a field or
  file is a breaking change: bump `"schema"` in every `cities/*/city.json` and add a migration
  note at the top of the contract.

## Licence
- The repo is all rights reserved (see `LICENSE`, and `docs/terms/` for visitors); it was MIT before
  October 14, 2026. Don't add licence headers or files that grant reuse rights. Third-party data keeps its own
  licences, so keep the Attributions page and map credit lines complete.
- Non-commercial data (the user, November 7, 2026): the site earns nothing, so a feed or file its owner offers for
  non-commercial use may be used. "Offered" means a feed or download the owner publishes, or terms that allow it: not
  scraping a site whose terms forbid automated access, and not a source with no licence stated. Every such source goes
  in `NONCOMMERCIAL.md` (what it is, its terms, where it's used, what replaces it) and is marked on the Attributions
  page, so it can be removed or licensed before the site makes money.

## Conventions
- One change per commit, with a plain-English message saying what changed and why.
- Test in a browser at desktop and phone widths, and in light and dark themes, before pushing.
- Keep the map uncluttered. Landmarks and known-as names are deliberately short, curated
  lists, not exhaustive databases.
- Address search uses OpenStreetMap Nominatim, whose usage policy forbids
  autocomplete-as-you-type. Live suggestions come only from the local landmark list.
- Feature detail goes in `FEATURES.md` (per-city sections, How it's built, limitations, data sources): update it when
  features change. `README.md` is the short portfolio write-up for hiring managers (about 100 lines): touch it only
  for a new city, a new principle, a new kind of page or a change to the architecture, and keep it short.

## Project log in Notion
The user keeps a history and roadmap of this project in a Notion database, "Layers.City Project"
(https://app.notion.com/p/3fc17fd4917e80f088c4f4368c2868f8, data source
`collection://3fc17fd4-917e-80d6-a41a-000b73bcf9bb`). Keep it current as part of finishing work:
- Add a row when something reaches dev or main, is reverted, or is parked, and when the user parks or
  floats an idea in conversation. One row per change the user would recognise (the level of a CHANGELOG
  heading), not per commit; data refreshes by the fetch jobs never get a row.
- When a row moves on (On dev → Shipped, Idea → On dev), update its Status rather than adding a duplicate.
- Small engine fixes, wording tweaks and follow-ups to a change go in the Notes of that change's row,
  not a row of their own.
- Features and their sub-items (since November 15, 2026): a New feature, Milestone, Scouting or
  Infrastructure row is a top-level item. An Iteration, Fix, Reversal or Idea row sets **Parent item** to
  the feature it belongs to, like a story under an epic.
- Fields: **Name** (what changed, in plain words), **Date** (the day it landed; leave empty for ideas),
  **Thread** (an existing option where one fits; Notion select options can't contain commas), **Type**
  (New feature, Iteration, Fix, Reversal, Scouting, Milestone, Infrastructure or Idea), **Cities**,
  **Status** (Shipped, On dev, Parked, Reverted or Idea), **Parent item** (as above) and **Notes** (why,
  in a sentence).
- Don't set **Step** or **Evolved from step**. They are the historical numbering, and parallel sessions
  each taking "highest Step + 1" left duplicate numbers. Notion assigns each row an **ID** (LAYERS-123)
  itself; refer to rows by that ID, and find a parent by searching its name.
- Read the database first for the Thread options. If the session has no Notion connector, say so at the
  end of the work and list the rows that should be added (Name · Type · Parent · Cities · Status · Date).
- Conventions and background: the project doc `claude/notion-log.md`.
