# Lemnos (Myrina)

`python scripts/build_picture_towns.py <cache_dir> data lemnos` reads figure 13 of the municipality's [mobility plan](https://limnos.gov.gr/wp-content/uploads/2021/10/%CE%A3BAK2%CE%A0%CE%952-%CE%9B%CE%AE%CE%BC%CE%BD%CE%BF%CF%82.pdf) (deliverable B, October 2021, PDF page 78). It lays the picture on today's OpenStreetMap streets and reads the colour along the middle of each street every 3 m. A class is kept when at least half of the places show one and 70% of those agree. Everything else is blank. **It has road widths of the town of Myrina only.** The plan describes sidewalks in words, without widths.

- `survey_road_class_m`: `<5.5`, `5.5-7.5` or `7.5-11`. 30.8 of 31.6 km have one. The plan found no street over 11 m.
- **The study measured with the tools of Google Maps and checked with Street View** (PDF page 77), not on the street.
- The plan gives 69.29%, 12.53% and 18.18%. The lengths read here give 70.9%, 16.2% and 12.9%.
- The picture is drawn in degrees, so it is pressed together from east to west by about 23%. The script allows for that.
- On test maps with made-up classes, 99% or more of the readings were right. Those maps are cleaner than the real one, so take that as a best case.

## Terms

Widths: Municipality of Lemnos, mobility plan, deliverable B, by Diadikasia Business Consulting. Neither the site nor the plan names a licence. Only the width classes are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
