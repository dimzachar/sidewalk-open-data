# Agioi Anargyroi-Kamatero

`python scripts/build_picture_towns.py <cache_dir> data agioi-anargyroi-kamatero` reads two maps in the municipality's [mobility plan](https://agan.gov.gr/assets/images/pages/page_10110/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%91%CE%91%CE%9A.pdf) (stage 2, file of November 2022). It lays the picture on today's OpenStreetMap streets and reads the colour on each side of a street, or along its middle for roads, every 3 m. A class is kept when at least half of the places show one and 70% of those agree. Everything else is blank.

| | Map | Read | Right on test maps |
|---|---|---|---|
| `survey_road_class_m` | Map 6, PDF page 29 | 32.1 of 39.5 km | 97.5% |
| `survey_sidewalk_*_class_m` | Map 7, PDF page 31 | 10.3 km of street sides | 99.9% |

- **Test maps** are drawn on the same streets with made-up classes, stored with the same loss of quality, and read back. They are cleaner than the real maps, so take the figure as a best case.
- Sidewalks were measured only on chosen streets. The other streets on the road map have no sidewalk class.
- **The sidewalk map compared by eye**, 29 December 2026: all 173 published stretches were looked at beside their class. 2 sides (38 m) had the colour of another street and were taken out, in `UNCLEAR` in `scripts/build_picture_towns.py`.
- **The road map compared by eye**, 29 December 2026: all 883 published stretches were looked at beside their class, and the doubtful ones again pixel by pixel. 73 of them (2.5 km) were taken out: most lie on the municipality's border, whose dashed line had been read as `>11`, and some are short links with the colour of the street they join. With them the shares were 13.1%, 50.8%, 25.0% and 11.1%, further from the plan's own. They are in `UNCLEAR_ROADS` in `scripts/build_picture_towns.py`. No stretch got another class.
- The road classes are `<5.5`, `5.5-7.5`, `7.5-11` and `>11`. The plan's table 9 gives 12.24%, 51.51%, 30.99% and 5.25% of 42.1 km. The lengths read here give 13.8%, 54.5%, 26.8% and 4.9%. The plan does not say how it counted avenues with a line for each direction, and 16% of the test maps could not be read, so the shares need not agree better than that.
- Where an island divides the road, the plan measured each direction by itself.
- The sidewalk classes are those of the legend: `none`, `<1.0` (printed "0.1-1.0"), `1.0-1.5`, `1.6-2.0` and `>2.0`. The text of the plan speaks of a class of 1.5 to 2.1 m instead.
- Only streets inside the municipality's boundary are read, because the ground of the map has the same colours outside it.

## Quality of the sidewalks

`python scripts/read_quality.py <cache_dir> data agioi-anargyroi-kamatero` reads map 8 (PDF page 33). `survey_sidewalk_left_quality` and `survey_sidewalk_right_quality` have the five steps of the plan, which rates obstacles and serious damage to the slabs together: `both_very_low` (1.1 km of street sides), `both_low` (3.2 km), `both_medium` (1.5 km), `both_high` (1.4 km, "good" in the plan) and `both_excellent` (0.1 km). It is on the card of a street, in the letter about it, and as a total in the question for the council and the report of the town (`"state": "quality"`, `on_the_map()` in `scripts/in_the_way.py`): no list or grade reads it. The open dataset has it too.

- The plan's own lengths are 3.96, 4.75, 3.19, 3.14 and 0.62 km. Here a side has a word only where its width is known, on less than half of that length.
- **Compared by eye**, 30 December 2026: every stretch with a word was looked at beside the plan. Seven of 126 stretches had a side that shows two colours or that of another street, and those sides were taken out, in `WRONG` in `scripts/read_quality.py`.
- The two lowest steps count as something in the way of a wheelchair (`worn()` in `site/fit.js`), because obstacles are part of the rating.

## Terms

Widths: Municipality of Agioi Anargyroi-Kamatero, mobility plan, stage 2. The site says "all rights reserved" and names no licence. Only the width classes and the rating of the quality are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
