# Rethymno

`python scripts/build_picture_towns.py <cache_dir> data rethymno` reads one map in each of two studies. It lays the picture on today's OpenStreetMap streets and reads the colour along the middle of a street, for roads, every 3 m. A class is kept when at least half of the places show one and 70% of those agree. Everything else is blank.

| | Source | Read | Right on test maps |
|---|---|---|---|
| `survey_sidewalk_*_class_m`, `survey_date` | [Accessibility plan](https://www.rethymno.gr/files/items/1/13495/paradoteo_p1a.pdf), deliverable 1a, map X.25, PDF page 412, recorded on site in November 2023 | 28.9 km of street sides | about 96% |
| `survey_road_class_m`, `survey_road_date` | [Mobility plan](https://www.rethymno.gr/files/items/1/11121/stadio_2.pdf), stage 2, map 11, PDF page 63, November 2021 | 49.6 km | 99% or more |

- **Test maps** are drawn on the same streets with made-up classes, stored with the same loss of quality, and read back. They are cleaner than the real maps, so take the figure as a best case.
- Sidewalk classes: `none`, `1.0-1.65`, `1.65-2.05` and `>2.05`. **The class 1.0-1.65 has 1.50 m inside it**, so the page counts "1.65 m or less, or missing" and says nothing about 1.50 m. The plan covers chosen routes only.
- The two sidewalks of a street are so close on the map that their colours mix. They are read as in [Chaidari](chaidari.md): every possible pair of classes is drawn, and the nearest one kept when it is clearly the best. A street with a different class on each side is harder to read, so more of those are blank, and the shares lean towards streets with the same class on both sides.
- Road classes: `<6.0`, `6.1-9.0`, `9.1-12.0` and `>12.0`. The plan's table gives 31.06%, 47.85%, 10.41% and 10.67% of 69.1 km. The lengths read here give 31.4%, 56.1%, 11.1% and 1.4%. The widest class is mostly the national road, which is not read. The plan leaves out the Old Town.
- **Left out:** the map of sidewalk widths in the [charging plan](https://www.rethymno.gr/files/items/1/11745/3._paradoteo_p.1a.pdf) of 2022 (PDF page 126). It has one line per street and often disagrees with map X.25: most of the streets it shows without a sidewalk have one of at least 1 m there.

## Terms

Widths: Municipality of Rethymno, accessibility plan and mobility plan. Neither the site nor the plans name a licence. Only the width classes are taken from them. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
