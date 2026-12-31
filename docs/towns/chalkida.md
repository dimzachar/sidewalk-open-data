# Chalkida

`python scripts/build_picture_towns.py <cache_dir> data chalkida` reads figure 18 of the [mobility plan, stage 2](https://dimoschalkideon.gr/wp-content/uploads/2022/06/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF-2_%CE%A3%CE%92%CE%91%CE%9A-%CE%A7%CE%B1%CE%BB%CE%BA%CE%AF%CE%B4%CE%B1%CF%82.pdf), PDF page 66. It is a picture on top of OpenStreetMap, with one line per side of a street: over 1.5 m, under 1.5 m, or no sidewalk. How a picture is placed and read is explained for [Rafina, Acharnes and Elefsina](rafina-acharnes-elefsina.md).

- 33.7 km of streets in the centre. 82% of the street sides have a class: 27.2% over 1.5 m, 63.5% under, 9.3% without a sidewalk. The plan's text (PDF page 64) says about 30% are wide enough.
- The picture lies 0.7 m (median) off today's streets, with 28 of 30 blocks fitting. The two lines of a street stand about 5 m to each side of its middle, on both sides alike.
- On a map drawn on the same streets with made-up classes, stored at the same size with loss of quality, 99.8% of the readings were right. That map is cleaner than the real one, so it is a best case.
- The map's legend says "> 1.5 m". It is stored as `≥1.5`, the class the site already has.
- The text calls 1.5 m the least clear width, but the map does not say how obstacles were counted. It is stored as a sidewalk class, never as clear passage.
- `survey_date` is blank. The plan gives no day for the sidewalks: its traffic counts are from 29 September to 2 October 2020 and its parking counts from 4 and 5 November 2020, in the area where the sidewalks were surveyed (PDF pages 20, 40 and 52).
- OpenStreetMap paints main roads in a pale orange that comes near the plan's pale yellow. It is painted white before reading (`fill`). Until 2026-12-27 it made one side of Konstantinou Karamanli narrow where the plan draws no sidewalk; that side is blank now. One side of M. Papadimitriou is left blank by hand, because the yellow read there belongs to the next street.
- **The map compared by eye**, 29 December 2026: all 797 published stretches, straightened, were looked at beside their class, and about 340 again pixel by pixel. 16 sides (0.46 km) were taken out. Most are footpaths and short links that cross a street or run beside it, and had been given that street's line. No side got another class. They are in `UNCLEAR` in `scripts/build_picture_towns.py`.
- **Streets with a class on one side only**, 30 December 2026: all 166 laid beside the plan again. One side (41 m) had the line of another street and is blank now.
- Some lines in the picture run around squares, along the seafront and into yards, where there is no street to join them to. They are left out. On Eleftheriou Venizelou each carriageway has a sidewalk on one side only, and the side towards the other carriageway is blank.

## Condition of the sidewalks

`python scripts/read_quality.py <cache_dir> data chalkida` reads figure 17 (PDF page 65) of the same streets. `survey_sidewalk_left_quality` and `survey_sidewalk_right_quality` are `both_good` (31.3 km of street sides, «Καλή» in the legend) or `both_not_good` (16.4 km, «Κακή»): the plan rates damaged slabs and obstacles together, and does not say which of them it found. It is on the card of a street, in the letter about it, and as a total in the question for the council and the report of the town (`"state": "quality"`, `on_the_map()` in `scripts/in_the_way.py`): no list or grade reads it. The open dataset has it too.

- The plan says that about 40% are not in good condition or missing. "Missing" is not in the lengths above.
- **Compared by eye**, 30 December 2026: every stretch with a word was looked at beside the plan. Five stretches had a side with the colour of another street, and those sides were taken out, in `WRONG` in `scripts/read_quality.py`.
- A side whose width is unknown, or that has no sidewalk, has no word. "Not good" counts as something in the way of a wheelchair (`worn()` in `site/fit.js`).

## Terms

Municipality of Chalkida, mobility plan, stage 2. Neither the site nor the plan states reuse terms. Only the width classes and the rating of the condition are taken, with credit. Streets: © OpenStreetMap contributors, ODbL.
