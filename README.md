# Street and sidewalk widths: Agios Nikolaos, Elounda, Athens, Thessaloniki, Lamia, Chania, Heraklion, Nikaia-Rentis, Patras, Agrinio, Messolonghi, Kalamata, Ilion, Egaleo, Agia Paraskevi, Keratsini-Drapetsona, Maroussi, Rafina, and parts of Piraeus, Chalandri, Acharnes and Elefsina

One record per street stretch of at most 60 m, for Agios Nikolaos and Elounda, Crete (not the whole municipality). The `settlement` column says which. Athens, Thessaloniki, Piraeus, Lamia, Chania, Chalandri and Heraklion have datasets of their own, described under [Athens](#athens), [Thessaloniki](#thessaloniki), [Piraeus](#piraeus), [Lamia](#lamia), [Chania](#chania), [Chalandri](#chalandri) and [Heraklion](#heraklion), which has planned widths only. So do Patras, Agrinio, Messolonghi, Kalamata, Ilion, Egaleo, Agia Paraskevi, Keratsini-Drapetsona and Maroussi: see [below](#towns-with-planned-widths-only).

| Path | What it is |
|---|---|
| `data/segments.csv`, `data/segments.geojson` | The dataset |
| `data/heraklion.csv`, `data/heraklion.geojson` | Heraklion: planned street widths only, see "Heraklion" |
| `data/patras.*`, `data/agrinio.*`, `data/messolonghi.*`, `data/kalamata.*`, `data/ilion.*`, `data/egaleo.*`, `data/agia-paraskevi.*`, `data/keratsini-drapetsona.*`, `data/maroussi.*` | Planned street widths only, see "Towns with planned widths only" |
| `data/nikaia-rentis.*` | Planned street widths only, see "Nikaia-Rentis" |
| `data/athens.csv`, `data/athens.geojson` | The Athens dataset |
| `data/thessaloniki.csv`, `data/thessaloniki.geojson` | Thessaloniki: widths measured on the municipality's base map, see "Thessaloniki" |
| `data/piraeus.csv`, `data/piraeus.geojson` | Piraeus: the blocks its accessibility plan inspected, see "Piraeus" |
| `data/piraeus_readings.csv` | The rows of that plan's tables, with page numbers |
| `data/athens-access.geojson` | Crossings and kerb ramps in Athens |
| `data/lamia.csv`, `data/lamia.geojson` | The Lamia dataset, with [terms of its own](#licence) |
| `data/lamia-names.json` | OpenStreetMap street names for the Lamia stretches, by id |
| `data/chalandri.csv`, `data/chalandri.geojson` | The Chalandri dataset, 53 city blocks of Kato Chalandri |
| `data/chania.csv`, `data/chania.geojson` | The Chania dataset, see "Chania" |
| `data/rafina.*`, `data/acharnes.*`, `data/elefsina.*` | Sidewalk classes read from maps that are pictures, see "Rafina, Acharnes and Elefsina" |
| `data/chania-access.geojson` | Ramps in Chania, with the rating of the mobility plan |
| `data/towns.json` | The places on the map: where each starts, which views it has data for, and which file it loads. The town search and the map of Greece are made from it, with the names `area.<town>` in `site/text.json` |
| `data/open_data.json` | What each town covers, its terms, credit and sources, for the [open dataset](#one-open-dataset) |
| `data/mobility_plan_2020.geojson` | The width classes lifted from the municipality's mobility plan drawings, before joining to streets |
| `data/published_widths.json` | Exact figures found in text sources, with links. Edit this to add figures, with each title, extent and note also in Greek (`_el`) |
| `data/osm_tags.json` | OpenStreetMap lane, sidewalk and width tags used |
| `data/thesis_2009.json` | Road widths at 30 cross-sections in the NTUA thesis, with page numbers |
| `data/osm_places.json`, `data/places.json` | OpenStreetMap places as fetched, and the schools, health services and bus stops the ranking uses |
| `data/access.geojson` | Steps, crossings, kerbs and the guide path for blind people, each with its source |
| `data/footpaths.geojson` | OpenStreetMap footpaths that join the mapped streets, for the walking routes only |
| `data/drone_photo_trial.json` | Sidewalk widths read from the drone photo as a test. They failed and are not in the dataset |
| `site/` | The map page. `text.json` holds all its text, in English and Greek, `base.json` the building and water shapes, `route.js` works out the walking routes, `summary.js` the town summaries and what is printed, and `towns.js` the town search and the map of Greece |
| `worker/`, `migrations/`, `cloudflare.config.ts` | The small Cloudflare Worker behind the page: visitor reports, faults, nightly checks and backups, and the MCP server |
| `docs/mcp.md` | How to ask the data from Claude or from a program, with an example for a block in Athens |
| `scripts/` | Everything that makes the dataset and the site, and puts it online |
| `tests/` | The data rules, and tests of the map, the Worker and the deploy |

## How a change goes online

1. Each change is a pull request. GitHub builds the site and runs all the tests.
2. After a merge into `master` the tests run again, and only then does that same build go to Cloudflare. If a test fails or does not run, the site stays as it was.
3. The deploy checks the live site, asks the MCP server for a street, and sends a test report, which it then deletes. If the new version is not healthy, it puts the version before it back.

It needs one repository secret, `CLOUDFLARE_API_TOKEN`, with permission to edit Workers Scripts and D1 and to read Account Settings. Everything fits Cloudflare's free plan. The nightly jobs are started by GitHub (`.github/workflows/nightly.yml`), because a free Cloudflare account has only five schedules for all its sites together.

To try it locally:

```
pip install -r requirements.txt && npm ci
playwright install chromium
npm run build && npm run check && npm test && python -m pytest
npm run dev
```

## What the live site tells us

The database `sidewalk-reports` holds:

- `reports`: "Report a wrong width" messages from visitors. No name, address or IP address is stored. A report is a lead, not a source: a width changes only when a source for it is recorded.
- `faults`: errors in the page or the Worker, one row per fault per day with a count.
- `checks`: every night, whether the municipality's layers have a new number of features and whether the source pages are still online. A new `changed_at` means there is newer data to fetch.

Each night GitHub also prints the new reports, recent faults and changed checks in its log, encrypted because that log is public (`scripts/signals.sh`).

`sidewalk-backups` gets a copy of the reports each night. The copy is restored and compared with the original every time, and the result is the `backup` row in `checks`. Copies are kept for 30 days.

## Limits against floods and spam

| What | Limit |
|---|---|
| Map and dataset files | None. Cloudflare serves them free without the Worker, also when the Worker's day is used up |
| `/mcp` | 120 requests a minute per visitor |
| Reports | 5 a minute per visitor, 30 a minute from everybody, 300 a day. The same report on the same day is kept once |
| Faults | 10 a minute per visitor, 30 a minute from everybody, 50 different ones a day |
| `/api/health`, `/api/nightly/*` | 30 a minute per visitor. Each nightly job runs once a day |

- A visitor is an IPv4 address, or the first half of an IPv6 address, because one connection has the whole second half. It is counted for a minute and never stored. The limits a minute are approximate, and each Cloudflare location counts for itself.
- `assets.runWorkerFirst` in `cloudflare.config.ts` lists paths with `!` that never start the Worker, even when there is no such file. A new folder of files belongs there.
- What the free plan cannot stop: a flood of requests from many addresses uses up the 100,000 a day, which all Workers of the account share. A program can also imitate the page and send reports until the 300 of the day are full. They are never shown on the site.

## The MCP server

`/mcp` answers questions about the widths for Claude and for other programs. [docs/mcp.md](docs/mcp.md) says how to connect.

- `worker/open-data.ts` reads the published files under `/data/v1/`, `worker/geometry.ts` turns lines into metres and suggests widths, and `worker/mcp.ts` holds the tools. None of them may use the databases, because everybody can ask.
- What a source recorded and what is suggested for drawing stay in separate fields. A suggestion is never data.
- An area is at most 450 m wide, so that it lies in four tiles. Reading more would not fit in the 10 ms of processor time that a free Worker has.
- One address may ask 120 times a minute, one question in each request. Refused requests still count towards the account's 100,000 a day. If strangers use those up, the map and the dataset files stay online, because they are served without the Worker, but reports, the nightly jobs and a deploy fail until midnight UTC.

## Rebuilding the dataset

For Athens, see the usage at the top of `scripts/build_athens.py`. For Lamia, run `scripts/build_lamia.py` and then `scripts/fetch_lamia_names.py`. For Agios Nikolaos and Elounda:

Run `fetch_osm_places.py`, `extract_study.py` (below), `build_dataset.py`, `add_city_gis.py`, `add_priority.py` and `add_plan_comparison.py` in that order. Each file starts with its usage. They need the mobility plan PDF and Overture Maps extracts, which are too large to keep here, so the finished dataset is stored instead. `add_city_gis.py`, `add_priority.py` and `add_plan_comparison.py` download the municipal layers themselves. `fetch_access.py` makes `access.geojson` and can be run on its own at any time.

## One open dataset

`scripts/build_open_data.py` puts the widths of all towns in one format, for researchers, journalists and other programs. It runs with every build, so the files are always those of the map. The page [`/data`](https://sidewalk-map.q2wz0v.workers.dev/data) describes every column and word in Greek and English, and links the download.

| Address | What it is |
|---|---|
| `/data/v1/greece-street-widths.zip` | Everything: `widths.csv`, `stretches.csv`, the street lines and the description |
| `/data/v1/index.json` | Towns with their terms, sources, columns and all addresses |
| `/data/v1/towns/<town>.json`, `-widths.csv`, `-stretches.csv` | One town |
| `/data/v1/tiles/16/<x>/<y>.json`, `/data/v1/tiles/16/index.json` | The stretches in one web map square, and the list of squares |
| `/data/v1/streets/<town>.json` | Street names, with their squares and ids |

- They are plain files, so they cost nothing on Cloudflare's free plan however often they are read. A file may be 25 MiB at most; the build stops above that.
- **`v1` is a promise.** Columns and words may be added, never renamed, removed or given another meaning. Such a change goes to `/data/v2/`, and `v1` stays.
- A stretch without a width says `unknown`. `none` means that a source says there is no sidewalk. Planned widths have `state` `planned`. A range keeps its open end blank.
- **A new town needs an entry in `data/open_data.json`**: what it covers, its terms in both languages, its credit, and which source each kind of width comes from. Without it the build stops, so no town goes online without terms. A new width column needs a line in `WIDTHS` or `LEFT_OUT` in the script.
- There is no single licence. Each town carries its own terms. A town whose terms rule out some use has `in_combined_file` `false`: it stays out of the common tables and has a folder of its own in the download. That is Lamia today. `not stated` means that the source says nothing, not that the use is allowed.
- Sums and differences made here (`today_street_width_*`, `plan_gap_*`) and the ranking are not in it.

## Reading another study

`scripts/extract_study.py` reads street and sidewalk width maps out of a municipal study in PDF. When they are vector drawings, it finds the pages, reads the legend (colours, thicknesses, classes, scale, date) itself. It places the drawing on the streets by their shape. It refuses a drawing that does not fit clearly better than chance.

```
python scripts/extract_study.py scan study.pdf
python scripts/extract_study.py streets 25.70,35.165,25.74,35.285 streets.geojson
python scripts/extract_study.py extract study.pdf streets.geojson widths.geojson
```

`data/mobility_plan_2020.geojson` comes from the third command with `--pages 250,251,252,253 --name 250,252=agios-nikolaos --name 251,253=elounda`.

Tried on 2026-12-26:

| Study | Result |
|---|---|
| Agios Nikolaos, deliverable 2 | Same 2,771 lines and classes as the script written for it alone, at most 2.3 m apart |
| Agios Dimitrios (Athens), existing situation maps, drawing 9 | 4,744 pieces in 7 classes, 99% within 5 m of a street. 639 of 697 street names printed on it lie beside the same street in OpenStreetMap |
| Agioi Anargyroi-Kamatero, stage 2, road widths (a picture) | Part of the map: 31.2 of the 42.1 km in the study's own table. See below |
| Agioi Anargyroi-Kamatero, stage 2, sidewalk widths (a picture) | Refused |

None of the other studies in this table is on the map. `scripts/read_sides.py` reads sidewalk pictures in another way, for the towns under "Rafina, Acharnes and Elefsina". Another town is a new data source, and its terms need checking first.

A street map that is a picture can be read in part. Someone has to set it up first: save the picture, look up the pixel of each legend sample in it, and write those in a settings file.

```
python scripts/extract_study.py picture study.pdf 29 map.png
python scripts/extract_study.py extract study.pdf streets.geojson widths.geojson --pages 29 --settings settings.json
```

Do not treat the result as complete. Against the study's own table, 26% of the road length is missing:

| Class | Study's table | Traced |
|---|---|---|
| under 5.5 m | 5.2 km, 12.2% | 3.4 km, 11.0% |
| 5.5-7.5 m | 21.7 km, 51.5% | 16.2 km, 52.0% |
| 7.5-11 m | 13.0 km, 31.0% | 9.4 km, 30.2% |
| over 11 m | 2.2 km, 5.3% | 2.1 km, 6.7% |

The study measured each direction of a divided road, so its table probably counts both, while the picture often shows one line; counting both gives 35.2 km. The tracing was adjusted on this same map, so this is not a blind check. Roads under the black municipal boundary cannot be seen. On pictures made from the Agios Nikolaos and Elounda road drawings, where the answer is known, 99% of the traced length had the right class. Sidewalk pictures are refused, because the two sides of a street run together, and so are legends in which one colour is a tint of another.

Not read: DWG files, maps turned away from north, and widths written as text beside a street. A legend that is not readable text can be described in a settings file; the script's first lines say how.

## Reading a record

- `survey_*_class_m`: width class (a range) from the municipality's survey, drawings dated April 2020. This covers most of Agios Nikolaos and the centre of Elounda.
- `existing_*`: exact widths from a study published January 2021.
- `outline_road_width_m`: road width in metres, measured every 4 m across the road outlines in the municipality's map system (gis.dimosagn.gr). Undated, and missing on the main avenues. `outline_check` compares it with the survey: use values marked `agrees` or `not surveyed`; treat `differs` and `may include sidewalks` with care.
- `city_plan_street_width_m`: distance between the legal street lines in the same system. It is the whole street as planned, sidewalks included, and may not be built. Agios Nikolaos only.
- `plan_state`: `city_plan_street_width_m` against the street today. `narrower` and `wider` hold for every value in today's range; `overlap` means no difference can be shown; `unknown` means a part of today's width is missing or its sources disagree; `unclear` means the legal lines do not frame the stretch, as at squares and junctions. Pedestrian streets and steps are not compared.
- `today_street_width_*`: road plus both sidewalks. `today_basis` says from what: the 2021 `study`, the road `outline` (give or take 0.5 m) with surveyed sidewalks, or the `survey` alone. Open ground beyond the sidewalk is not counted.
- `plan_gap_min_m`, `plan_gap_max_m`: planned minus today. A blank end is open. A gap does not say why it exists.
- `thesis_2009_road_width_m`: from an NTUA thesis. Against the outlines it matched on 6 of 11 stretches and was 2.5 to 5 m too wide on 5.
- `planned_*`: a proposal, tender or city-plan width.
- `osm_width_m`, `lanes`, `osm_sidewalk`: OpenStreetMap tags, method not recorded.
- `estimated_frontage_gap_*`: distance between facing building outlines. It includes sidewalks and front yards, so it is not a street width.
- `best_evidence`: the strongest current-state source, or `unknown`.
- Left and right follow the direction the line is drawn; `left_side_is` and `right_side_is` give the compass side.
- `need_level`: how little sidewalk the better side has. 3 none, 2 under 1.0 m, 1 1.0-1.5 m, 0 at least 1.5 m on one side. Blank when `need_state` is `unknown` (too little could be read) or `not applicable` (pedestrian streets and steps). The 2021 study is used where it exists, otherwise the 2020 survey.
- `near_school`, `near_health`, `near_bus_stop`, with `_m`: nearest one within 150 m in a straight line. Schools and the hospital are the municipality's; OpenStreetMap adds bus stops, a few schools and care homes. Its bus stops may be incomplete. Doctors' offices and pharmacies are not counted.
- `clear_passage_m` is always empty: no source measures it along a street. For Piraeus, `survey_at_obstacles_*` has the width left at obstacles.

Blank means unknown. Nothing has been filled in by assumption.

Krousta street has planned widths but is unnamed in OpenStreetMap, so it is only in `published_widths.json`.

## Heraklion

**No official width of a road or a sidewalk as it is today was found for Heraklion.** Its records say `best_evidence` `unknown`, and `survey_*` and `clear_passage_m` are blank.

What they do have is `city_plan_street_width_m`: the distance between the legal city blocks on each side, which is the whole street as planned, sidewalks included. It may not be built that way.

- Source: layer `tsp_pol_ot` (legal city blocks) of the municipality's map server. `python scripts/build_city_plan.py heraklion <cache_dir> data` downloads it with the OpenStreetMap street lines and writes both files.
- A width is kept only where the blocks run along the street on both sides, no other street line lies between them, and at least three readings and half of the stretch agree. That gives 287 of 421 km. Divided avenues, squares and streets with a block on one side only stay blank.
- The page shows Heraklion in the "plan" view only, coloured by planned width instead of by the difference from today. It has no summary, routes or ranking, because those need a survey.
- Looked for on 2026-12-26 without result: the municipality's map server has no sidewalk layer and no width in its road layers. The mobility plan's files are no longer on its website. The accessibility plan approved in 2025 is described there, but its maps are not published. The Municipality of Heraklion holds both plans.

## Towns with planned widths only

Planned street widths only, made and shown the same way as [Heraklion](#heraklion)'s. `python scripts/build_city_plan.py <town> <cache_dir> data` writes both files of a town. A new town of this kind needs a line in `TOWNS` there, an entry in `data/towns.json` and its texts.

| Town | City blocks | Planned width for |
|---|---|---|
| Patras | [Open geodata page](https://gissrvweb.geopatras.gr/webapps/g-opengeodata/), 2025 version, row 43 | 425 of 621 km |
| Agrinio, with the villages next to it | [`agriniovec:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-agrinio-wms-agriniovec-tsp_pol_ot) | 204 of 304 km |
| Messolonghi, Aitoliko, Neochori and Katochi | [`mesvec:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-messolonghi-wms-mesvec-tsp_pol_ot) | 73 of 125 km |
| Kalamata, with Paralia Vergas and Thouria | [`klmtvec:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-kalamata-wms-klmtvec-tsp_pol_ot) | 145 of 241 km |
| Ilion | [`ilionvec:tsp_pol_oikodomika_tetragona`](https://data.europa.eu/data/datasets/gis-ilion-wms-ilionvec-tsp_pol_oikodomika_tetragona) | 100 of 228 km |
| Egaleo | [`gis:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-egaleo-wms-gis-tsp_pol_ot), titled “approved, not applied” | 119 of 160 km |
| Agia Paraskevi | [`vec:tsp_pol_ot_xoris_tropop_ex`](https://data.europa.eu/data/datasets/gis-agia-paraskevi-wms-vec-tsp_pol_ot_xoris_tropop_ex) and [`vec:tsp_pol_ot_tropop_ex`](https://data.europa.eu/data/datasets/gis-agia-paraskevi-wms-vec-tsp_pol_ot_tropop_ex) | 93 of 133 km |
| Keratsini-Drapetsona | [`vec:ydom_pol_ot`](https://data.europa.eu/data/datasets/gis-keratsini-drapetsona-wms-vec-ydom_pol_ot) | 128 of 185 km |
| Maroussi | [`maroussi:mar_ot_pl_geom_new_kxkf_v2`](https://data.europa.eu/data/datasets/gis-maroussi-wms-maroussi-mar_ot_pl_geom_new_kxkf_v2) | 143 of 231 km |

- **Patras is approximate.** The municipality says its blocks suit scales of 1:5,000 or smaller. As a check, 58% of the length has a planned width under 10 m; an earlier traffic study, quoted in the municipality's [charging plan](https://e-patras.gr/sites/default/files/2022-03/%CE%A0%CE%AC%CF%84%CF%81%CE%B1%20-%20%CE%A0%CE%B1%CF%81%CE%B1%CE%B4%CE%BF%CF%84%CE%AD%CE%BF%201%CE%B1.pdf) (page 92), gives 56% of its network.
- Left out: 47 blocks that Agrinio marks as repealed, and the polygons that Patras marks as traffic islands, because the street goes on past them.
- **Annulled plans are left out.** Ilion's layer marks 682 of its 1,670 blocks as annulled, mostly «Άκυρο ΣτΕ» (annulled by the Council of State), or as outside the plan. The measured distance beside them, about 78 km in all, is not published. `NO_PLAN` in the script holds the words it looks for; a block that was approved again counts. In Kalamata only a second layer, [`klmtvec:tsp_pol_ot_rymotomika_oria_final`](https://data.europa.eu/data/datasets/gis-kalamata-wms-klmtvec-tsp_pol_ot_rymotomika_oria_final), says so: the plan of Paralia Vergas (264 blocks) was struck down at the Council of State, and 7 km there are left out.
- What else exists for these towns, and why it is not used, is in `data/inventory/central-west.json`, `data/inventory/south-islands.json` and `data/inventory/attica.json`.

## Nikaia-Rentis

Planned street widths only, made and shown the same way as [Heraklion](#heraklion)'s, with `python scripts/build_city_plan.py nikaia-rentis <cache_dir> data`.

- Source: layers `ot_polygon_NIKAIA` and `ot_polygon_RENTI` (legal city blocks) of the municipality's map server. Streets outside its boundary, layer `orio_dimou`, are left out. A width was clear for 166.6 of 238.0 km.
- **Not used:** the municipality's mobility plan has tables of road and sidewalk widths for some streets. [Its website](https://nikaia-rentis.sump.gr/copyright/) allows reuse with credit but not new works made from the material, so none of its figures are here. The map server's own road layer has no width.

## Steps, crossings and kerbs

`data/access.geojson` has one record per thing that a source records, kept out of `segments.csv` because nobody has mapped them all. **A street with nothing here is unknown. It does not mean there is no ramp, crossing or step.** Nothing in it says that a street is wheelchair accessible.

- `steps`, `crossing`, `kerb`: OpenStreetMap, with the element and the date it was last edited. Crossings are far more complete than kerbs: fewer than a dozen kerbs are recorded, all in Agios Nikolaos.
- `markings`: blank when OpenStreetMap does not say, or when its tags contradict each other.
- `ramp`: whether a flight of steps has a ramp. OpenStreetMap says `no` for some flights, and has no flight with one.
- `guide_path`: the "Διαδρομή Τυφλών" layer of the municipality's geoportal, dated 20 December 2019 in its metadata, Agios Nikolaos only. Its lines are the edges of the paving strip. The layer does not say what condition the strip is in, and this was not checked on the ground.
- `stretches`: the ids in `segments.csv` that it lies on.

Slope is left out. OpenStreetMap gives a percentage on three paths only, and the geoportal has no heights for these two towns. It would take an elevation model, which is a new source. One line in OpenStreetMap tagged only `ramp=yes` (way 1501666111) is left out too, because nothing says what kind of ramp it is.

## Where to fix first

The page scores a stretch as `need_level` plus 2 for a school, 2 for a health service, 1 for a bus stop and 1 for a main road. A stretch with `need_level` 0 scores 0. A street's score is the average over its judged length, and streets with under 100 m judged are not listed. These points are a choice made for this map, not an official method, and a score of 0 does not mean a street meets the 1.50 m clear-passage rule.

## Athens

`scripts/build_athens.py` makes one record per street stretch, 16,727 in all, from [Walkable Athens](https://walkable.cityofathens.gr/), the walkability survey that NTUA made for the Municipality of Athens. The images were assessed in 2022 and the project finished in March 2024. It covers the whole municipality, about 1,013 km of streets.

- `survey_sidewalk_*_class_m`: `none`, `<1.0`, `1.0-2.0` or `>2.0`. The survey judged the mean width of each block side by how many people fit side by side, so the limits are approximate. `1.0-2.0` says nothing about 1.5 m.
- `survey_road_width_m`: mean road width in metres from kerb to kerb, nearly always a whole number. A central island is not taken off. It is the mean of the survey's whole line, also where a line longer than 120 m is cut at its junctions here (ids like `ath-1787.3`).
- `road_class`: the survey's kind of street. `more_lanes` is what it calls more than three lanes; the page says more than two, because the survey has no class for exactly three.
- `district`, `neighbourhood`: the survey's own. A street name is the OpenStreetMap name beside at least 60% of the stretch.
- The survey describes sides of blocks. A side of a street has a class when block sides run along at least half of it and 60% of their length agrees. Otherwise it is blank. Pedestrian streets and steps get no sidewalk class.
- `survey_sidewalk_*_condition`: `poor`, `fair`, `good` or `works` (under works when the images were taken), the survey's mean for the block side. It is matched to streets by the same rule as the width class. It is blank where there is no sidewalk, and where the survey says nothing.
- `data/athens-access.geojson` holds 16,914 places to cross and 6,245 kerb ramps, as the survey drew them. `ramps` and `markings` are `none` only where the survey says there is none. Where it recorded nothing they are blank, which means unknown. `turning_space` is the survey's judgement, from images, of whether a wheelchair can turn beside the ramp. `stretches` is the street a crossing crosses, within 10 m of its middle; 678 crossings match none.
- The survey contradicts itself on ramps. Its strategy says 41% are in good condition, but its map files mark 41% as poor and 59% as good. The map files are followed: the nearest block side is in poor condition for 50% of the ramps marked poor, and 30% of those marked good.
- Condition, crossings and ramps show 2022. Nothing newer was found.
- `clear_passage_m` is empty here too. The survey notes obstacles, but does not measure the space between them.
- The project's strategy reports 1,918 km of sidewalk. The same lines measure 1,509 km on the ground, and 1,917 km on the web map projection they are stored in, which stretches lengths by 27% at this latitude. Shares are not affected.

On the page, `data/towns.json` says that Athens has only the sidewalk, condition, crossing and road views. The browser loads one municipal district at a time, and its crossings and ramps only when that view is opened.

The project's deliverables 4 and 5 describe the data on the platform as open data, for engineers and researchers to build new applications with, and for citizens. They name no licence. The Athens open data portal has no sidewalk layer, and `gis.cityofathens.gr` did not respond on 2026-12-26.

## Thessaloniki

`python scripts/build_thessaloniki.py <cache_dir> data` makes one record per street stretch, 11,499 in all (441 km), for the whole Municipality of Thessaloniki. It needs `pip install mapbox-vector-tile`. **The municipality publishes no widths. These were measured for this map on its topographic base map, which it calls indicative and gives no survey date for.** So they are in columns of their own, `basemap_*`, and not in `survey_*`.

- `basemap_road_width_m`: from kerb to kerb, for 263 km. On a divided road, each carriageway has its own width.
- `basemap_sidewalk_left_m`, `basemap_sidewalk_right_m`: from the kerb to the first wall, fence or building behind it. `basemap_sidewalk_*_to` says which. 334 of 819 km of street sides have one.
- `basemap_*_readings`: how many places, 4 m apart, the width comes from. It is their median, kept only where at least three readings and half of the stretch agree.
- **A building behind an open front yard reads too wide.** Where a wall and a building-only front followed each other on the same side of a street, the building read over 1 m wider in 25% of 498 cases. Such buildings are now left out, and so is any sidewalk over 6 m. A yard with no wall anywhere near cannot be told apart, so some widths may still be too large.
- A blank side is unknown. The base map does not say whether a sidewalk is missing or its kerb was not drawn. Nothing here says "no sidewalk".
- Checks on 2026-12-26: on 12 random stretches the numbers matched the drawing. No published survey was found to compare with. OpenStreetMap gives a road width on 16 of these streets, and 11 are within 1 m of the measured one.
- The page shows the sidewalk and road views only. No ranking, summary or routes, because the widths are not surveyed.

## Piraeus

`scripts/build_piraeus.py` makes one record per street stretch, 72 in all and 4.4 km, from the [accessibility plan](https://piraeus.gov.gr/wp-content/uploads/2024/09/sap-dimou-peiraia-paradoteo-p2.pdf) of the Municipality of Piraeus (deliverable 2, February 2024, by VMC Techniki). The plan inspected chosen walking routes on site, and its first deliverable, with those inspections, was submitted in November 2023. **The rest of Piraeus is unknown, and these routes do not represent the city**: they were chosen because they are busy and need work.

- `piraeus_readings.csv` holds the 134 rows of the tables on PDF pages 60 to 181, one per side of a block. `at_obstacles` is the plan's own wording and `narrowest_m` the smallest figure in it. It is 0 where the plan says in words that nothing is left. Street names are spelled as in OpenStreetMap.
- `survey_sidewalk_*_min_m` and `_max_m`: total sidewalk width. Two equal values are one printed figure.
- `survey_at_obstacles_*_m`: the plan's column "Πλάτος πεζοδρομίου στα εμπόδια", the width left at poles, trees, steps and shop furniture. The plan's notes call it "ελεύθερη όδευση". It is a reading at single points, so **under 1.50 m shows a problem on the block, and 1.50 m or more does not show that the block meets the rule**. Blank means that the plan gives no reading, not that there is no obstacle. 0 often stands for steps or level changes in the sidewalk.
- `survey_block_*`, `survey_page_*`: the block a side's figures cover, and the PDF page. The plan does not say where on the block the narrow point is. A line is cut where the blocks of its two sides end at different places, so one reading can stand on two stretches. Count blocks, not stretches.
- The plan does not say what the widths were measured with.
- Three rows are not on the map: Dilaveri street, whose block is too short to find and whose sidewalk width (6.8 m) looks like the road's, and both sides of Dafniou from Gravias to Dragatsaniou, which do not meet in OpenStreetMap.
- No reuse terms were found for the plan. The site's rules turn several automated readers away, so the scripts and nightly checks do not fetch from it. To check a figure, open the PDF yourself.

## Rafina, Acharnes and Elefsina

`python scripts/build_picture_towns.py <cache_dir> data` reads the sidewalk maps in three mobility plans. They are pictures, drawn on top of OpenStreetMap, with one coloured line per side of a street. The script lays each picture on today's OpenStreetMap streets and reads the colour beside them, every 3 m on each side. It keeps a class when at least half of the places show one and 70% of those agree. Everything else is blank.

| | Source | Streets | Sides with a class | Misfit (median) | Right on test maps |
|---|---|---|---|---|---|
| Rafina and Pikermi | [Chapter 8](https://rafina-pikermi.gr/wp-content/uploads/2023/02/%CE%9A%CE%95%CE%A6-8-%CE%95%CE%9D%CE%91%CE%9B%CE%9B%CE%91%CE%9A%CE%A4%CE%99%CE%9A%CE%97-%CE%9C%CE%95%CE%A4%CE%91%CE%9A__%CE%95%CE%9A%CE%942.pdf), September 2021, PDF page 7 | 214.5 km | 79% | 0.5 m | 97% |
| Acharnes, centre | [Deliverable B](https://acharnes.gr/sites/default/files/%CE%A3%CE%92%CE%91%CE%9A%20%CE%A3%CE%A4%CE%91%CE%94%CE%99%CE%9F2.zip), 2022, figure 49, PDF page 120 | 17.7 km | 89% | 0.4 m | 99% |
| Elefsina and Magoula, centres | [Stage 2](https://elefsina.gr/sites/default/files/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%95%CE%BB%CE%B5%CF%85%CF%83%CE%AF%CE%BD%CE%B1%CF%82.pdf), survey of 2022, figures 17 and 18, PDF pages 46 and 47 | 38.3 km | 89% | 0.4 m and 0.2 m | 98% and 97% |

- **Right on test maps**: maps drawn on the same streets with made-up classes, then stored at the same size with the same loss of quality, and read back. They are cleaner than the real pictures, so take the figure as a best case.
- Rafina's plan prints its own shares: 52.92% with no sidewalk, 34.46% under 1.5 m, 7.74% from 1.5 to 2.1 m, 2.81% from 2.1 to 3 m and 1.71% over 3 m. The lengths read here give 65.1%, 26.4%, 4.7%, 3.0% and 0.9%. Taken only among the streets that have a sidewalk, under 1.5 m is 74% in the plan and 76% here.
- The difference in Rafina was checked and does not come from the reading. The picture alone, counting coloured pixels and dividing by the width of the lines, gives about 70% with no sidewalk. Unread sides would raise the share, not lower it: most lie opposite a wide line, which hides the thin grey line for no sidewalk. Counting blocks between junctions instead of metres gives 59 to 61%, which is part of the way. The plan does not say what it counted.
- Acharnes' plan says that about 21% of the sidewalks are wide enough, and Elefsina's says 10%. Here 17.3% and 9.0% of the length read is in the class of 1.5 m or more.
- In Rafina's picture one pixel is 4.4 m and the lines of the two sides run together. Only the outer edge of a side is read, and a missing sidewalk opposite a wide line often stays blank. The plan's class for an unformed sidewalk (0.36%) is left blank too.
- Elefsina's maps are titled "usable width" (ωφέλιμο πλάτος). The plan does not say how obstacles were counted, so it is stored as a sidewalk class and never as clear passage. The island between two carriageways is left out.
- A street without any class is listed as unknown when streets that were read lie around it. Farther out, streets are not in the files.

## Lamia

`scripts/build_lamia.py` makes one record per street stretch, 400 in all (18.5 km), from the municipality's [accessibility plan](https://www.lamia.gr/sites/default/files/field/file/article/2023-11/%CE%A0%CE%91%CE%A1%CE%91%CE%94%CE%9F%CE%A4%CE%95%CE%9F%201_%CE%A3%CE%91%CE%A0%20%CE%94%CE%97%CE%9C%CE%9F%CE%A5%20%CE%9B%CE%91%CE%9C%CE%99%CE%95%CE%A9%CE%9D.pdf) (deliverable 1, June 2023, map 10 on PDF page 152). It covers the centre and the main axes leading to it, not the whole town.

- `survey_sidewalk_*_class_m`: `none`, `<1.5`, `1.5-2.1`, `2.1-3.0` or `>3.0`, from an on-site survey. `survey_date` is the date of the plan, which does not say when the survey was made.
- The plan has no road widths, so Lamia has only the sidewalk view.
- The map draws one line per side of a block. Two sides that face each other at most 36 m apart become one stretch, drawn halfway between them. A side with nothing facing it is a stretch whose other side is blank. Ends that reach into a junction are left out, about 5% of the length.
- The drawing is placed by the Greek Grid printed on its frame. The result was compared with OpenStreetMap afterwards: half of it lies within 1.4 m of a street line there, and 93% within 5 m.
- The plan's chart 15 counts block sides: 3% without a sidewalk, 32% under 1.5 m, 25% from 1.5 to 2.1 m, 18% from 2.1 to 3 m, 10% of 3 m or more, and 12% pedestrian streets. The 606 lines read from the map give 3.3, 31.8, 24.8, 18.6, 10.1 and 11.4%.
- Street names are not in the dataset. They are OpenStreetMap's, in `data/lamia-names.json`, and the page puts them beside the widths.

## Chalandri

`python scripts/build_chalandri.py <cache_dir> data` makes one record per street stretch, 301 in all (12.3 km), from the layer `sw_walkability` ("Βαδισιμότητα") on the municipality's map server, services.chalandri.gr. **The layer covers 53 city blocks of Kato Chalandri. The centre and every other neighbourhood are unknown.** Both sidewalks have a width on 8.6 km and one on 3.2 km, mostly along the edge of the area, where only the inner side was mapped.

- `outline_sidewalk_*_width_m`: the usual width in metres. It is the median of readings every 2 m across the sidewalk outline, kept only where they cover half of the stretch. The map is coloured by it.
- `outline_sidewalk_*_widest_m`: the layer's own `a2_width_m`. For 583 of 586 outlines it equals, within 5 cm, the widest circle that fits inside, so it is the width at the widest point. Taken as the width of the street side, it would hide narrow stretches.
- A blank side means that no outline lies beside it. The layer never says that a sidewalk is missing. Two outlines that it marks as not being a sidewalk are left out.
- The layer has no survey date and does not say how the outlines were drawn. The municipality put the project on its committee's agenda for 2 April 2026, so the layer is probably from that year, but the data does not say so.
- The layer's crossings, ramps and benches are not used: every row says there are none.

`scripts/map_layer.py` holds the steps that towns with a map server share.

## Chania

`scripts/build_chania.py` makes one record per street stretch, 3,110 in all, from layers of the municipality's map server, `gisservices.chania.gr`. Widths come from the street network of its mobility plan (`svak_lin_net_road_study_area`). They cover 820 stretches of main street, about 45 km. The other 125 km of streets are drawn with unknown widths. Streets that the layer calls unopened are left out.

The layer has no survey date and no description of its columns. Each was checked against another municipal layer before use:

| Column | Read as | Check |
|---|---|---|
| `wid_road` | Road, kerb to kerb: `survey_road_width_m` | Against the kerb survey, on 487 stretches: middle difference 0.02 m, 66% within 1 m |
| `wid_sxed` | Whole street in the city plan: `city_plan_street_width_m` | Against the plan's blocks, on 559 stretches: 93% within 0.5 m |
| `pez_l_min`, `pez_l_max`, `pez_r_min`, `pez_r_max` | Narrowest and widest point of each sidewalk: `survey_sidewalk_*_min_m`, `_max_m` | Against the distance from kerb to planned block, which is rougher: about half within 0.5 m |

So a street whose `wid_sxed` is below its road width is not an error. The plan is narrower than the street.

- The sidewalk widths are metres, not the ranges of Agios Nikolaos, and have columns of their own. The page colours a side by its narrowest point.
- Left and right follow the drawn line. `side_check` compares them with the municipality's other layers: the distance from the kerbs (`mbm_lin_kraspedo`) or the drawn sidewalks (`svak_pol_pezodromia`) to the planned blocks, where it shows one sidewalk clearly wider. A side without a sidewalk is checked against the obstacle layer.
  - The sides differ on 623 stretches: `agrees` on 48, `contradicted` on 13, `unchecked` on 562. It is blank where both sides are the same or unknown.
  - Nothing in the layers explains the 13. They do not share a drawing direction, and the municipality's other street layers draw their lines differently. So the source's sides are kept, and the street's card says that they may be swapped or are not confirmed.
- Left blank: 5 sides whose narrowest point is above the widest, 93 sides with a width where the plan's obstacle layer says there is no sidewalk, 75 sides and 2 roads with nothing entered, and 23 planned widths that differ from the blocks by more than 0.5 m.
- A zero counts as no sidewalk only where the obstacle layer says so too.
- `confidence` is `low` where the road width is more than 2 m from the kerb survey.
- `today_basis` is `mobility_plan`: the road, give or take 0.5 m, plus both sidewalks. `plan_state` works as in Agios Nikolaos.
- `data/chania-access.geojson` holds the 870 ramps of `svak_lin_rampes_amea` (872 lines, two of them drawn twice). Each is a line, mostly round a street corner, so one line may stand for more than one ramp. The page marks its middle. `stretches` are the streets nearest to its ends and middle, within 10 m.
  - `rating` is the plan's own: 468 `adequate`, 402 `not_adequate`. The layer and its catalogue entry do not say who rated the ramps, when, or what counts as adequate, so `date` is blank.
  - An adequate ramp does not say that a street is accessible. No ramp means unknown.
- `road_class` is a reading of the layer's class numbers, by what OpenStreetMap calls most of the same streets.

The municipality's traffic study of January 2020 gives shares of streets by width (69.7% up to 7 m) that do not match this layer (36%). It does not say which streets it counted, so it neither confirms nor corrects these widths.

`scripts/map_layer.py` holds the steps that another town with a map server can use: download with a count check, distances between facing lines, and writing both files.

## Town summaries and printing

"Summary to quote or print" gives a few figures for each town. "Print this street" prints one street with every stretch.

- The figures use the April 2020 survey only, and only stretches where both sidewalks could be read. Pedestrian streets and steps are left out. The headline at the top of the page uses the same figures.
- A share is of the length that could be read, never of the town. The unknown length stands beside every figure, and no share is given when under 1 km could be read.
- "At least" holds because the unknown streets can only add to a length.
- The five streets to look at first come from the ranking above, with every reason switched on.
- A sidewalk under 1.5 m in total cannot meet the 1.50 m rule. The summary never says that a street meets it.
- Repair costs are left out, because no source here gives them.

## Walking routes

"Compare two walking routes" finds the shortest way between two points and a way with more sidewalk, inside one town. It runs in the visitor's browser and asks no routing service.

- For the second route, each metre with no sidewalk, each metre of steps and each unknown metre counts as three. With "Avoid unknown streets" off, unknown metres count as one. The number three is a choice made for this map.
- A stretch counts as having a sidewalk when the 2020 survey or the 2021 study shows one on at least one side, whatever its width. If one side has none and the other could not be read, the stretch is unknown. OpenStreetMap sidewalk tags are not used.
- Streets connect where their drawn lines share a point. Stretch ends less than 1 m apart are treated as one junction.
- Footpaths come from OpenStreetMap (`data/footpaths.geojson`, made by `fetch_footpaths.py`, which can be run on its own at any time) and count as ordinary metres. They are labelled as footpaths, never as a street with a sidewalk, and are in no width figure or ranking. Pedestrian streets were already in the dataset. Left out: sidewalks and crossings drawn as separate lines, paths closed to the public or for customers only, squares drawn as an area, and paths that no mapped street leads to.
- The route does not say where to cross. The table counts the OpenStreetMap crossings within 3 m of the route's line, and there may be more.
- No route is called safe or wheelchair accessible, because clear passage, kerbs and slope are not measured.

## Sources for other Greek towns

`data/inventory/` lists, region by region, the official width data that was looked for in every regional capital and every municipality with 30,000 or more residents (2021 census). Each entry names the exact file, what it covers, its date, its terms as stated, and whether the file was opened or only seen in a text reader or a search. "Nothing found" lists where the search looked. A town in this list is not on the map until it is added.

## Checked without result

Drone photo: 33 of 51 sidewalk readings landed within 0.3 m of the 2020 survey, against the 80% set beforehand. Roofs, awnings, trees and parked cars hide the edges.

The geoportal's own width fields (`platos_odou`, `platos_pezodromoy`) are empty. The 2023 accessibility plan page holds only a press release. e-poleodomia.gov.gr and gis.ktimanet.gr did not respond on 2026-12-26.

## Licence

The dataset, except the Lamia widths, is under the [Open Database License](LICENSE-DATA.txt), because it is derived from OpenStreetMap. If you use it, credit the sources below. Leaflet, in `site/vendor/leaflet`, keeps its own BSD licence. The outline in `site/greece.json` is from Natural Earth (public domain) and is only a backdrop: `scripts/build_greece.py` makes it.

Width classes: Municipality of Agios Nikolaos, sustainable mobility plan, deliverable 2, drawings X.6.1, X.6.2, X.7.1 and X.7.2.

Athens widths and street lines: Walkable Athens, Municipality of Athens and National Technical University of Athens (NTUA), 2024.

Lamia widths and street lines (`data/lamia.csv`, `data/lamia.geojson`): Municipality of Lamia, accessibility plan, deliverable 1, June 2023, by Com&Com. They are not under the Open Database License. The [municipality's terms](https://www.lamia.gr/basiki-selida/oroi-hrisis-prostasia-prosopikon-dedomenon) allow non-commercial use and reproduction when the result is freely available online and names the source; any other use needs its written permission. Nothing in these two files comes from OpenStreetMap. The names in `data/lamia-names.json` do, and are under the ODbL.

Rafina widths: Municipality of Rafina-Pikermi, mobility plan, chapter 8, September 2021, by VMC Techniki. The [site's terms](https://rafina-pikermi.gr/oroi-chrisis/) offer its content under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/gr/). Changed here: read from a map and joined to OpenStreetMap streets.

Acharnes widths: Municipality of Acharnes, mobility plan, deliverable B, 2022. Elefsina widths: Municipality of Elefsina, mobility plan, stage 2. Neither the sites nor the plans state reuse terms; only the width classes are taken from them. Streets of all three towns: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.

Chania widths, ramps and street lines: Municipality of Chania, layers `svak_lin_net_road_study_area`, `svak_lin_rampes_amea`, `svak_pol_pezodromia`, `mbm_lin_kraspedo`, `svak_lin_empodia_grammika` and `v6_ot_egkekrimenosxedio_praxeisefarmogis`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), adapted here.

Road outlines and street lines: Municipality of Agios Nikolaos geoportal, layers `roa_pol_odiko_diktyo_entos_oikismon`, `roa_pol_odiko_diktyo_ektos_oikismon`, `roa_pol_pezodromos`, `epo_lin_poleodomiki_grammi`, `edu_poi_scholikes_monades`, `cprot_las_choroi_parochis_ygeias` and `ugs_lin_diadromi_tyflon`. Its terms (March 2020) offer the data free of charge, for use and further processing, as is; a named licence was still to come.

Thessaloniki widths: Municipality of Thessaloniki, [indicative topographic base map](https://data.europa.eu/data/datasets/19fc9e2c-7ebd-40a3-8158-f925c5226ffb), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between its lines were measured and joined to OpenStreetMap streets.

Piraeus widths: Municipality of Piraeus, accessibility plan, deliverable 2, February 2024, by VMC Techniki. No reuse terms were found; only the measurements are taken from it. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.

Chalandri sidewalk outlines: Municipality of Chalandri, layer `sw_walkability`. The service states no fees and no access constraints. The national open data catalogue offers the same map server under CC BY 4.0 in its entries for the municipality's other layers, such as `gis-chalandri-wms-pezodromos`; it has no entry for this layer. Changed here: widths were read across the outlines and joined to OpenStreetMap streets.

Heraklion planned widths: Municipality of Heraklion, layer [`herakliovect:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-heraklion-wms-herakliovect-tsp_pol_ot), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets.

Patras, Agrinio, Messolonghi, Kalamata, Ilion, Egaleo and Agia Paraskevi planned widths: the municipalities' city blocks, linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as listed on [data.europa.eu](https://data.europa.eu/data/datasets/e1283d0c-7bff-4d6b-9d8b-109fc9aab476). Changed in the same way.

Nikaia-Rentis planned widths: Municipality of Nikaia-Agios Ioannis Rentis, layers [`ot_polygon_NIKAIA`](https://data.europa.eu/data/datasets/a55eca78-e69f-426d-9c64-78f3478587aa) and [`ot_polygon_RENTI`](https://data.europa.eu/data/datasets/a44eae5a-ffcf-4c45-bb74-dfc1134dfb91), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed in the same way.

Streets and buildings: © OpenStreetMap contributors and Microsoft building footprints, through Overture Maps release 2026-12-16, under the Open Database License (ODbL). A database derived from them must be shared under the same licence.

Chalandri streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.

Steps, crossings, kerbs and bus stops: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.

Road widths at 30 cross-sections: K. Goniotakis, NTUA diploma thesis, 2009, quoted with page numbers. No reuse terms were found for the thesis itself, and only these figures are taken from it.
