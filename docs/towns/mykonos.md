# Mykonos

`python scripts/build_picture_towns.py <cache_dir> data mykonos` reads figure 7 of the municipality's [accessibility plan](https://mykonos.gr/wp-content/uploads/2024/06/%CE%A01-%CE%A3%CE%91%CE%A0-%CE%94%CE%AE%CE%BC%CE%BF%CF%82-%CE%9C%CF%85%CE%BA%CF%8C%CE%BD%CE%BF%CF%85_compressed-1.pdf) (deliverable 1, December 2023, PDF page 78). The figure shows data of the mobility plan of 2020, which is not online. **It has road widths of the main roads only.** The lanes of the old town are not on it, and no source was found for sidewalks as a map.

- `survey_road_class_m`: `<5.5`, `5.5-7.5`, `7.5-11` or `>11`. 29.5 of 29.9 km have one. `survey_date` is the year of the mobility plan.
- **The picture is very coarse:** 795 x 557 pixels for the whole island, and one pixel is 22 m. So only OpenStreetMap's primary, secondary and tertiary roads are read, and each stretch together with the 60 m of its street before and after it. The place where a class changes can be about 100 m off.
- The plan gives 28.91%, 23.42%, 31.13% and 16.54%. The lengths read here give 29.0%, 22.8%, 36.0% and 12.2%.
- On test maps with made-up classes, about 95% of the readings were right. The mistakes are where a class changes.
- A few sidewalk widths are in the plan's descriptions of routes, about pages 108 to 116. They are not used yet.

## Terms

Widths: Municipality of Mykonos, mobility plan of 2020, as shown in its accessibility plan. Neither the site nor the plan names a licence. Only the width classes are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
