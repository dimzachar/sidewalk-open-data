# Thessaloniki

`python scripts/build_thessaloniki.py <cache_dir> data` makes one record per street stretch, 11,499 in all (441 km), for the whole Municipality of Thessaloniki. It needs `pip install mapbox-vector-tile`. **The municipality publishes no widths. These were measured for this map on its topographic base map, which it calls indicative and gives no survey date for.** So they are in columns of their own, `basemap_*`, and not in `survey_*`.

- `basemap_road_width_m`: from kerb to kerb, for 263 km. On a divided road, each carriageway has its own width.
- `basemap_sidewalk_left_m`, `basemap_sidewalk_right_m`: from the kerb to the first wall, fence or building behind it. `basemap_sidewalk_*_to` says which. 318 of 819 km of street sides have one.
- `basemap_*_readings`: how many places, 4 m apart, the width comes from. It is their median, kept only where at least three readings and half of the stretch agree.
- **A building behind an open front yard reads too wide.** Where a wall and a building-only front followed each other on the same side of a street, the building read over 1 m wider in 25% of 498 cases. Such buildings are left out, and so is any sidewalk over 6 m.
- **Where no wall is drawn, the block line of the city plan decides** (layer `OT_all_thess` of the same base map; that it is the plan's line is read from its name and from the drawn walls, which follow it). A building that stands 1.5 m or more behind that line has an open strip of its own plot in front, a yard or an arcade. The map does not show where the sidewalk ends there, so the side stays blank: 364 sides. No width is measured to the block line. Where the line lies on the kerb or over the road it says nothing about the sidewalk, and the reading is kept.
- A blank side is unknown. The base map does not say whether a sidewalk is missing or its kerb was not drawn. Nothing here says "no sidewalk".
- Checks on 2026-12-26: on 12 random stretches the numbers matched the drawing. No published survey was found to compare with. OpenStreetMap gives a road width on 16 of these streets, and 11 are within 1 m of the measured one.
- **Checked by eye on 2026-12-29.** 53 sides were read off something that is no sidewalk, and are blank now (`NOT_WALKS` in the script): the wall of the planted strip between the carriageways of a divided road (29, on Agiou Dimitriou, Plateia Ippodromiou and Mikras Asias), the strip beside the barrier of the ring road (21) and flower beds at the kerb of Themistokli Sofouli (3).
- Looked at one by one in that check: every width from 5 m up, every one under 0.7 m, every one from only three readings, every place where another street lies behind the sidewalk, the streets that put a school on the list of `/schools`, the sides now left out for a yard, and 240 of the others at random. The rest, more than 6,000 sides, were checked only by these rules.
- The widths are not surveyed, and the summary to quote says so beside each figure. There are no walking routes.

## Terms

Thessaloniki widths: Municipality of Thessaloniki, [indicative topographic base map](https://data.europa.eu/data/datasets/19fc9e2c-7ebd-40a3-8158-f925c5226ffb), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between its lines were measured and joined to OpenStreetMap streets.
