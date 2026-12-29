# Argos

`python scripts/build_picture_towns.py <cache_dir> data argos` reads figure 40 of the [mobility plan](https://www.sustainable-city.gr/uploads/6/5/4/7/65470187/p1.2_energeies_anaptiksis_sump_argos.pdf) (deliverable 1.2, December 2021, PDF page 90). It lays the picture on today's OpenStreetMap streets and reads the colour along the middle of each street every 3 m. A class is kept when at least half of the places show one and 70% of those agree. Everything else is blank. **It has road widths only. No source was found for sidewalks.**

- `survey_road_class_m`: `<5.5`, `5.5-7.5` or `7.5-11`. 58.8 of 66.7 km have one. The plan found no street over 11 m.
- The plan gives 94.6%, 5.3% and 0.1%. The lengths read here give 95.2%, 4.0% and 0.8%.
- **The map compared by eye**, 29 December 2026: all 1,507 published stretches were looked at beside their class. No mistake was found.
- On test maps with made-up classes, 99% or more of the readings were right. Those maps are cleaner than the real one, so take that as a best case.

## Terms

Widths: Municipality of Argos-Mykines, mobility plan, deliverable 1.2, published by the Sustainable City network. Its site says "all rights reserved" and names no licence. Only the width classes are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
