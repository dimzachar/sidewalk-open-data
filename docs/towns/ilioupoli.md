# Ilioupoli

`python scripts/build_picture_towns.py <cache_dir> data ilioupoli` reads the map on page 5 of the municipality's [mobility plan slides](https://drive.google.com/file/d/1M_UhUtjZE5sR7kVBJxscswXCisY0GRPs/view) (analysis of the existing situation, file of May 2020). It lays the picture on today's OpenStreetMap streets and reads the colour on each side of a street every 3 m. A class is kept when at least half of the places show one and 70% of those agree. Everything else is blank.

- `survey_sidewalk_*_class_m`: `≤0.6`, `0.65-1.5`, `1.55-2.0`, `2.05-3.7` or `≥3.7`. 236.9 of 369.5 km of street sides have one.
- The map is 516 pixels wide, and one pixel is 5.4 m. On test maps with made-up classes, about 99% of the readings were right. Those maps are cleaner than the real one, so take that as a best case.
- **It is the full width.** The slide says that signs, lamps, planters, benches and trees usually block people walking there. The plan has no class for a missing sidewalk.
- The slide says that most sidewalks are 2.05 m wide or more. Here 69.7% of the length read is.
- Page 4 has a map of road widths, with other classes for the main and the local streets. It is not read yet.

## Terms

Widths: Municipality of Ilioupoli, mobility plan. The [municipality's page](https://ilioupoli.gr/index.php/svak/) that links the slides has a copyright line and names no licence. Neither do the slides. Only the width classes are taken from the plan. Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
