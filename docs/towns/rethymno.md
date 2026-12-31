# Rethymno

`python scripts/build_picture_towns.py <cache_dir> data rethymno` reads the maps of two studies. For the town, it lays the picture on today's OpenStreetMap streets and reads the colour along the middle of a street, for roads, every 3 m. A class is kept when at least half of the places show one and 70% of those agree. Everything else is blank.

| | Source | Read | Right on test maps |
|---|---|---|---|
| `survey_sidewalk_*_class_m`, `survey_date` | [Accessibility plan](https://www.rethymno.gr/files/items/1/13495/paradoteo_p1a.pdf), deliverable 1a, maps X.25 to X.41, PDF pages 412 to 428, drawn in November 2023 from visits in September and October 2023 (PDF page 225) | 55.8 km of street sides, half of them outside the town | about 95% |
| `survey_road_class_m`, `survey_road_date` | [Mobility plan](https://www.rethymno.gr/files/items/1/11121/stadio_2.pdf), stage 2, map 11, PDF page 63, November 2021 | 49.0 km | 99% or more |

- **Test maps** are drawn on the same streets with made-up classes, stored with the same loss of quality, and read back. They are cleaner than the real maps, so take the figure as a best case.
- Sidewalk classes: `none`, `1.0-1.65`, `1.65-2.05` and `>2.05`. **The class 1.0-1.65 has 1.50 m inside it**, so the page counts "1.65 m or less, or missing" and says nothing about 1.50 m. The plan covers chosen routes only.
- The two sidewalks of a street are so close on the map that their colours mix. They are read as in [Chaidari](chaidari.md): every possible pair of classes is drawn, and the nearest one kept when it is clearly the best. A street with a different class on each side is harder to read, so more of those are blank, and the shares lean towards streets with the same class on both sides.
- Road classes: `<6.0`, `6.1-9.0`, `9.1-12.0` and `>12.0`. The plan's table gives 31.06%, 47.85%, 10.41% and 10.67% of 69.1 km. The lengths read here give 31.2%, 56.4%, 11.2% and 1.3%. The widest class is mostly the national road, which is not read. The plan leaves out the Old Town.
- **The road map compared by eye**, 29 December 2026: all 1,143 published stretches were looked at beside their class, and the doubtful ones again pixel by pixel. 21 of them (0.6 km), short links and ends, had the class of a street that crosses them and were taken out. They are in `UNCLEAR_ROADS` in `scripts/build_picture_towns.py`. No stretch got another class.
- **The map of the town compared by eye**, 29 December 2026: all 404 published stretches of PDF page 412, straightened, were looked at beside their class, and the 109 doubtful ones again pixel by pixel. 35 sides (1.3 km) were taken out: at junctions the red of one street had been read as the class 1.0-1.65 of the dark one that meets it. That class went from 3.2 to 2.4 km. No side got another class. They are in `MISREAD` in `scripts/build_picture_towns.py`.
- **Streets with a class on one side only**, 30 December 2026: all 174 laid beside the plan again. Four sides (0.2 km) had the class of another street and are blank now.
- **The smaller settlements** (PDF pages 413 to 428, 28.4 km of street sides). Nearly all their streets are drawn without a sidewalk. Page 413 (Misiria, Perivolia, Adelianos Kampos) is as coarse as the map of the town and read in the same way. The others are large enough for the two lines of a street to stand apart, so `pair()` in `scripts/read_sides.py` looks for both.
  - They lie on aerial photos with few streets, so each was placed by its drawn lines and looked at by eye. OpenStreetMap's streets then run between the two lines.
  - The map of the town and those of Perivolia and Gallos share 60 street sides. All 60 have the same class on both.
  - On test maps, 1,108 of 1,112 sides that have a line on both sides of the street came out right. A street with a line on one side only stays blank, because the side is not sure. On the two coarsest maps (Atsipopoulo and Skaleta) the dots of the walking route can pass for the second line: that happened 54 times on test maps. By eye, no street on the real ones has a single line.
  - Blank: Myriokefala (page 414), where every street has one line, and the monastery of Arkadi (page 423), whose map shows hardly any street.
  - Compared with the plan on 29 December 2026: every published side of pages 413 to 428, straightened along its street, was looked at beside its class and read a second time by separate code. 23 sides (618 m) were taken out, most of them around Misiria on page 413. They had the colour of another street at a junction, or two colours that run together. They are listed in `MISREAD` in `scripts/build_picture_towns.py`. No other side was changed.
  - Some streets that the maps do show are still blank, because their two lines lie too far from OpenStreetMap's street or only one line is drawn: most of Pigi (page 425), the road along the east of Roussospiti (page 421) and the north of Episkopi (page 416).
  - The road widths of the mobility plan stop at the town.
- **Left out:** the map of sidewalk widths in the [charging plan](https://www.rethymno.gr/files/items/1/11745/3._paradoteo_p.1a.pdf) of 2022 (PDF page 126). It has one line per street and often disagrees with map X.25: most of the streets it shows without a sidewalk have one of at least 1 m there.

## Terms

Widths: Municipality of Rethymno, accessibility plan and mobility plan. Neither the site nor the plans name a licence. Only the width classes are taken from them. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
