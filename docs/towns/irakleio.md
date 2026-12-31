# Irakleio (Attica)

`python scripts/build_irakleio.py <cache_dir> data` makes one record per street section, 322 in all, 24.6 km, from phase A of the municipality's [mobility plan](https://iraklio.gr/el/sbak-irakleioy-attikis) (December 2019). The page links a [folder on Google Drive](https://drive.google.com/drive/folders/1Hp8NhZCNDqxvsHMOSb4M-rMXx6VQ9YS7) with the files. **Only the main streets were surveyed. The rest of the town is unknown.**

- Annex II (`9668-Α-ΤΕ-01-Α_ΠΑΡΑΡΤΗΜΑ_Α' ΦΑΣΗ.pdf`, PDF pages 41 to 55) is a table: street, from, to, road width, width of the island, and the width of the sidewalk on the left and on the right.
- Drawing A-03 (`9668-Α-ΣΧ-03-Α_ΓΕΩΜΕΤΡΙΚΑ ΧΑΡΑΚΤΗΡΙΣΤΙΚΑ ΟΔΙΚΟΥ ΔΙΚΤΥΟΥ.pdf`) writes the same figures across each street, as "sidewalk-road-sidewalk", on a map at 1:3,000.

## How a section finds its street

The table has neither coordinates nor lengths. The drawing was laid on OpenStreetMap by its street names: 217 of them fit within 8 m and give a scale of 1.059 m to the point, which is 1:3,000.

| What happened to the 378 sections | |
|---|---|
| OpenStreetMap has the street between the same two cross streets, and the drawing has the section's figures there | 273 |
| A cross street is missing or has another name, but one place on the street has these figures. The block around it gets them | 65 |
| No place with its figures | 32 |
| Two places with its figures | 8 |

16 of the 338 that found a place lie over another one and are left out, so 322 are on the map.

## What the columns mean

- `survey_road_width_m` is the road from kerb to kerb. It is blank where an island divides the road, because the table's figure then includes the island.
- 0 means that there is no sidewalk. The table has a dash there, and the drawing a 0.
- `survey_sidewalk_left_*` and `_right_*` are filled only where both sidewalks have the same width (5.5 km). Where they differ (19 km), the two widths are in `survey_sidewalk_narrower_m` and `survey_sidewalk_wider_m`.
- `survey_sidewalk_*_condition` is the table's rating of the same sidewalk: good (Κ), worn (Φ) or good with obstacles (ΚΕ). The narrower and the wider one have their own. It is blank where there is no sidewalk, and on the few sections where both have the same width and not the same rating, because no side can be named.
- `survey_page` is the PDF page of the row.

## Why no side is named

The table says left and right, but not of what. Dafni-Ymittos has the same kind of table, and there left and right are those of a person walking from the first cross street to the second. Here nothing confirms that. The drawing always writes the left one first, whichever way the street runs, so read as a map it agrees with that rule on one half of the streets and contradicts it on the other. The distance from the middle of the street to the buildings does not settle it either: read by that rule, the side with the wider sidewalk has its buildings further away on only 56 of 110 sections.

## Not used

The table also has the slope, the direction of traffic, the lanes, the surface, and the state of the road.

## Proposed works

"Sidewalk works that the town's plan proposes", under "More" (`site/features/plan-works.js`), has three things from the final proposal of the municipality's accessibility plan (deliverable P2, March 2023, linked on the [page of the consultation](https://iraklio.gr/el/node/2393)): new sidewalks on 3 parts of streets (256 m), sidewalks to rebuild on 13 (4,143 m), and places for 105 new ramps, with 15 existing ones to improve. `scripts/read_irakleio_works.py` reads them into `data/works/irakleio.json`.

- They are proposals of March 2023. No source found says what was carried out, so nothing here says "built" or "not built". The plan itself says that the works need a study and money first.
- **Ramps**: their coordinates are printed in the plan (table 3, Greek Grid).
- **Lines**: the plan gives street and cross streets in tables 1 and 2, and draws the works on two maps. A line follows the street in OpenStreetMap where the map has the colour of the work within 10 m. Both maps were laid under the result and compared by eye. The ramps, placed by their numbers, fall on the ramp signs of the maps.
- The lengths are the plan's own sums and count sidewalks, so a street with works on both sides counts twice. The lines here do not say which side.
- Not used: the plan's crossings, pedestrian streets, shared streets and better surfaces. The volume with the state of today (P1) is not linked on that page.
- The question for the municipal council gives the three sums and asks which of the works were carried out, and when the rest will be (`about_works()` in `scripts/build_question.py`).
- They are in no letter, list or file of the open dataset.

## Terms

The municipality's site and the plan state no reuse terms. The widths and the condition of the sidewalks are used, on the map and in the open dataset, with credit to the municipality. Streets: © OpenStreetMap contributors, ODbL. No terms were found for the accessibility plan either. Its works are shown with credit to the municipality.
