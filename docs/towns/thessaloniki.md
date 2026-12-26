# Thessaloniki

`python scripts/build_thessaloniki.py <cache_dir> data` makes one record per street stretch, 11,499 in all (441 km), for the whole Municipality of Thessaloniki. It needs `pip install mapbox-vector-tile`. **The municipality publishes no widths. These were measured for this map on its topographic base map, which it calls indicative and gives no survey date for.** So they are in columns of their own, `basemap_*`, and not in `survey_*`.

- `basemap_road_width_m`: from kerb to kerb, for 263 km. On a divided road, each carriageway has its own width.
- `basemap_sidewalk_left_m`, `basemap_sidewalk_right_m`: from the kerb to the first wall, fence or building behind it. `basemap_sidewalk_*_to` says which. 334 of 819 km of street sides have one.
- `basemap_*_readings`: how many places, 4 m apart, the width comes from. It is their median, kept only where at least three readings and half of the stretch agree.
- **A building behind an open front yard reads too wide.** Where a wall and a building-only front followed each other on the same side of a street, the building read over 1 m wider in 25% of 498 cases. Such buildings are now left out, and so is any sidewalk over 6 m. A yard with no wall anywhere near cannot be told apart, so some widths may still be too large.
- A blank side is unknown. The base map does not say whether a sidewalk is missing or its kerb was not drawn. Nothing here says "no sidewalk".
- Checks on 2026-12-26: on 12 random stretches the numbers matched the drawing. No published survey was found to compare with. OpenStreetMap gives a road width on 16 of these streets, and 11 are within 1 m of the measured one.
- The page shows the sidewalk and road views only. No ranking, summary or routes, because the widths are not surveyed.

## Terms

Thessaloniki widths: Municipality of Thessaloniki, [indicative topographic base map](https://data.europa.eu/data/datasets/19fc9e2c-7ebd-40a3-8158-f925c5226ffb), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between its lines were measured and joined to OpenStreetMap streets.
