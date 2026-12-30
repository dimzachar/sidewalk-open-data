# Ilioupoli

`python scripts/build_picture_towns.py <cache_dir> data ilioupoli` reads the maps on pages 4 and 5 of the municipality's [mobility plan slides](https://drive.google.com/file/d/1M_UhUtjZE5sR7kVBJxscswXCisY0GRPs/view) (analysis of the existing situation, file of May 2020). It lays each picture on today's OpenStreetMap streets. What is not clear stays blank.

## Sidewalks, page 5

The colour on each side of a street is read every 3 m. A class is kept when at least half of the places show one and 70% of those agree.

- `survey_sidewalk_*_class_m`: `≤0.8`, `0.85-1.5`, `1.55-2.0`, `2.05-3.7` or `≥3.7`. 232.4 of 382.9 km of street sides have one.
- The map is 516 pixels wide, and one pixel is 5.4 m. On test maps with made-up classes, about 99% of the readings were right. Those maps are cleaner than the real one, so take that as a best case.
- **The map compared by eye**, 29 December 2026: all 3,493 published stretches, straightened, were looked at beside their class, and about 600 again pixel by pixel. 123 sides (3.0 km) had the colour of another street, mostly short links between two streets or beside a square, and were taken out, in `UNCLEAR` in `scripts/build_picture_towns.py`.
- **Streets with a class on one side only**, 30 December 2026: the 1,364 were compared with a drawing of every possible answer, and the doubtful ones again by eye. 23 sides (1.0 km) are blank now: most had the pale edge of a dark line, or the light blue of a street that crosses, as `2.05-3.7`. On Anastaseos, a divided road, 12 more (0.6 km) are blank: one yellow band lies along the southern carriageway, and which side it stands for can't be told.
- **It is the full width.** The slide says that signs, lamps, planters, benches and trees usually block people walking there. The plan has no class for a missing sidewalk.
- The slide says that most sidewalks are 2.05 m wide or more. Here 70.1% of the length read is.

## Roads, page 4

- `survey_road_class_m`: `3.5-7.0` or `≥7.0` on the main streets, `3.25-6.5` or `≥6.5` on the others, as in the legend. 152.5 of 191.4 km have one.
- The legend also has classes up to 3.5 and up to 3.25 m, in one orange that can't be told from the brown of the steps. No width is taken from it. The same holds for pedestrian streets and a closed road.
- A line is one or two pixels wide on a grey photo, so a thin red line looks brown. Looking up colours, as on page 5, gave wrong classes. Instead `single()` in `scripts/read_sides.py` draws every possible colour on every street, stores the picture as the slides do, and keeps the colour that comes nearest.
- **Checks.** Test maps with made-up classes on the same streets: 99.0% of the length read was right, on two maps. They are cleaner than the real one, so take that as a best case. 60 streets of the real map, 15 of each class, were judged by eye before looking at the reading: 59 agreed. The one that did not, and others like it (the black border, a printed name, the end of another street), were then looked for and are left blank: `ILIOUPOLI` in `scripts/build_picture_towns.py`.
- **The road map compared by eye**, 29 December 2026: all 3,541 published stretches were looked at beside their class, and the doubtful ones again pixel by pixel. 39 of them (1.1 km) were taken out, mostly short links with the colour of a street they join, and a few on the black border or beside an orange block. They are in `ILIOUPOLI` in `scripts/build_picture_towns.py`. No stretch got another class.
- **Divided roads.** The map draws a line for each direction. The plan does not say whether the width is that of one direction. It is taken so, because many of these lines are in the class 3.5 to 7 m, which would be too narrow for both directions together.
- The text of the slide says that most local streets are 5.5 to 7.0 m and most main ones 6.0 to 8.0 m wide. Its classes split those ranges, so it can't be held against the lengths read here.

## Terms

Widths: Municipality of Ilioupoli, mobility plan. The [municipality's page](https://ilioupoli.gr/index.php/svak/) that links the slides has a copyright line and names no licence. Neither do the slides. Only the width classes are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
