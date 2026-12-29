# Mykonos

`python scripts/build_picture_towns.py <cache_dir> data mykonos` reads figure 7 of the municipality's [accessibility plan](https://mykonos.gr/wp-content/uploads/2024/06/%CE%A01-%CE%A3%CE%91%CE%A0-%CE%94%CE%AE%CE%BC%CE%BF%CF%82-%CE%9C%CF%85%CE%BA%CF%8C%CE%BD%CE%BF%CF%85_compressed-1.pdf) (deliverable 1, December 2023, PDF page 78). The figure shows data of the mobility plan of 2020, which is not online. **It has road widths of the main roads only.** The lanes of the old town are not on it, and no source was found for sidewalks as a map.

- `survey_road_class_m`: `<5.5`, `5.5-7.5`, `7.5-11` or `>11`. 29.5 of 30.5 km have one. `survey_road_date` is the year of the mobility plan.
- **The picture is very coarse:** 795 x 557 pixels for the whole island, and one pixel is 22 m. So only OpenStreetMap's primary, secondary and tertiary roads are read, and each stretch together with the 60 m of its street before and after it. The place where a class changes can be about 100 m off.
- The plan gives 28.91%, 23.42%, 31.13% and 16.54%. The lengths read here give 29.0%, 22.6%, 36.1% and 12.3%.
- **The road map compared by eye**, 29 December 2026: all 595 published stretches were looked at beside their class, and the doubtful ones again pixel by pixel. One (46 m) had the colour of another street and was taken out. It is in `UNCLEAR_ROADS` in `scripts/build_picture_towns.py`. No stretch got another class.
- On test maps with made-up classes, about 95% of the readings were right. The mistakes are where a class changes.
- `survey_sidewalk_left_class_m` and `survey_sidewalk_right_class_m`: `none` on 2.4 km, from the plan's descriptions of eleven walking routes (PDF pages 108 to 116). `survey_date` is that of the plan. Only the two routes that it says have no sidewalk anywhere are used: MYK-01 through Ano Mera (page 108, map on page 82) and MYK-05 around the town (page 111, map on page 86). `NO_SIDEWALK` in `scripts/build_picture_towns.py` holds their lines, taken from those maps. A stretch counts when 90% of it lies within 12 m of one.
- Not used, because the plan does not say where: "under 1 m" outside some houses (MYK-02 and 03) and along most of MYK-07, "over 1.5 m" outside houses in Ornos (MYK-04) and at a car park (MYK-06). MYK-08 to 11 are paved lanes and pedestrian streets without sidewalks, and the map has no streets there.
- A share of the sidewalks would mislead, since only missing ones are known. So Mykonos has no sidewalk view and is not in the ranking. The card of a street shows them.

## Terms

Widths: Municipality of Mykonos, mobility plan of 2020, as shown in its accessibility plan. Neither the site nor the plan names a licence. Only the width classes are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
