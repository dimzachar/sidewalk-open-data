# Kalamaria and Stavroupoli (Pavlos Melas)

`python scripts/build_drawn_towns.py <town> <cache_dir> data` measures widths on the lines of a town's own map server, for `kalamaria` and `stavroupoli`. **Neither municipality publishes widths. These were measured for this map on their drawings of kerbs, walls and buildings**, so they are in the `basemap_*` columns, as for [Thessaloniki](thessaloniki.md), and not in `survey_*`.

| | Kalamaria | Stavroupoli |
|---|---|---|
| Source | [Τοπογραφικό Υπόβαθρο](https://services8.arcgis.com/5IrPMaiHYysccvch/arcgis/rest/services/%CE%A4%CE%BF%CF%80%CE%BF%CE%B3%CF%81%CE%B1%CF%86%CE%B9%CE%BA%CF%8C_%CE%A5%CF%80%CF%8C%CE%B2%CE%B1%CE%B8%CF%81%CE%BF/FeatureServer), version of 2 June 2020 | [Σταυρούπολη Γενικά](https://services3.arcgis.com/sMRN1skMfkslexa0/arcgis/rest/services/stayrgen/FeatureServer), online since August 2016 |
| Streets | 3,771 stretches, 152.5 km | 2,749 stretches, 98.8 km |
| Road from kerb to kerb | 92.3 km | 45.2 km |
| Sidewalk, of twice as many km of street sides | 81.5 km | 9.3 km |

- The road and each sidewalk are read every 4 m. The width is the median, kept only where at least three readings and half of the stretch agree.
- **A building ends a sidewalk only where it stands within 0.6 m of the line of its city block.** In Stavroupoli few fences are drawn, and in a sample of 212 places the building behind the kerb was typically 3 m behind that line. Without this rule those open yards would read as sidewalk. The block lines come from the municipality's own layers. No width is measured to them.
- Kalamaria draws its yard walls, so most of its sidewalks end at a wall.
- A blank side is unknown. Nothing here says "no sidewalk". Streets for people on foot are not measured.
- Kalamaria marks 11 lines as not for publication. They are not used.
- Check on 2026-12-26: on 6 random stretches of each town the numbers matched the drawing. No published survey was found to compare with.
- Check on 2026-12-29: all 232 sidewalks of Stavroupoli were looked at on the drawing, and about 500 of the 1,903 of Kalamaria: the widest, the narrowest, those from three readings, those with a flower bed or another street behind, the streets that put a school on the list, and others at random. No mistake was found. A second look read 215 more of Kalamaria, all those that could hide a front yard: every side with a wall inside the strip, and every one from 1.5 m up that ends at a building. None does, because a building counts only on the line of its block.
- Check on 2026-12-30: where only one kerb is drawn and the street line lies on it, that kerb may belong to the sidewalk across the street, and the roadway was then read as a sidewalk. So it was on two sides in Stavroupoli and one in Kalamaria, 4.3 to 5.6 m wide. They are blank now (`NOT_WALKS` in the script).
- Polichni and Efkarpia, the other parts of Pavlos Melas, are not covered.

## Terms

Kalamaria's map service says that its use is free. It names no licence, and says that its maps are not for official use. Stavroupoli's states no terms. The widths are published with credit to each municipality. Street lines and names: OpenStreetMap contributors, ODbL.
