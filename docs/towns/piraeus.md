# Piraeus

`scripts/build_piraeus.py` makes one record per street stretch, 72 in all and 4.4 km, from the [accessibility plan](https://piraeus.gov.gr/wp-content/uploads/2024/09/sap-dimou-peiraia-paradoteo-p2.pdf) of the Municipality of Piraeus (deliverable 2, February 2024, by VMC Techniki). The plan inspected chosen walking routes on site, and its first deliverable, with those inspections, was submitted in November 2023. **The rest of Piraeus is unknown, and these routes do not represent the city**: they were chosen because they are busy and need work.

- `piraeus_readings.csv` holds the 134 rows of the tables on PDF pages 60 to 181, one per side of a block. `at_obstacles` is the plan's own wording and `narrowest_m` the smallest figure in it. It is 0 where the plan says in words that nothing is left. Street names are spelled as in OpenStreetMap.
- `survey_sidewalk_*_min_m` and `_max_m`: total sidewalk width. Two equal values are one printed figure.
- `survey_at_obstacles_*_m`: the plan's column "Πλάτος πεζοδρομίου στα εμπόδια", the width left at poles, trees, steps and shop furniture. The plan's notes call it "ελεύθερη όδευση". It is a reading at single points, so **under 1.50 m shows a problem on the block, and 1.50 m or more does not show that the block meets the rule**. Blank means that the plan gives no reading, not that there is no obstacle. 0 often stands for steps or level changes in the sidewalk. Where the plan says that the sidewalk itself ends there, the side is under `ends` in `data/towns/piraeus.json`, and the letter does not ask to clear anything on it.
- `survey_block_*`, `survey_page_*`: the block a side's figures cover, and the PDF page. The plan does not say where on the block the narrow point is. A line is cut where the blocks of its two sides end at different places, so one reading can stand on two stretches. Count blocks, not stretches.
- The plan does not say what the widths were measured with.
- Three rows are not on the map: Dilaveri street, whose block is too short to find and whose sidewalk width (6.8 m) looks like the road's, and both sides of Dafniou from Gravias to Dragatsaniou, which do not meet in OpenStreetMap.
- No reuse terms were found for the plan. The site's rules turn several automated readers away, so the scripts and nightly checks do not fetch from it. To check a figure, open the PDF yourself.

## Terms

Piraeus widths: Municipality of Piraeus, accessibility plan, deliverable 2, February 2024, by VMC Techniki. No reuse terms were found; only the measurements are taken from it. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
