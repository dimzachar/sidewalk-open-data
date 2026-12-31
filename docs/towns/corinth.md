# Corinth

Two sources: today's widths of the main streets from the municipality's traffic study, and planned widths from the national planning map.

## Today's widths

Drawing Α-2, "geometric characteristics of the main road network", phase A (existing state), May 2024, made by DENCO for the Municipality of Corinth. It is in the municipality's [Google Drive folder](https://drive.google.com/drive/folders/1yZNTG6PVDkjZGDSY0EEQGDcIE2TRktw_), which no program can open. So its cross-sections are kept in `data/corinth_sections.csv`:

- `python scripts/build_corinth.py read <drawing.pdf> data` writes that file from the drawing.
- `python scripts/build_corinth.py <cache_dir> data` joins it to the streets and writes the dataset.

**The main streets only**: the road for 22 km, and at least one sidewalk for 15 km.

- `survey_road_width_m`, `survey_sidewalk_*_min_m`, `survey_sidewalk_*_max_m`: metres as written on the drawing. There is one figure for a sidewalk, so both of its columns hold the same.
- `survey_section`: the number of the cross-section in `data/corinth_sections.csv`.
- `survey_date` is 2024, from the date on the drawing. The day of the measurement and the way of measuring are not stated.
- It is the width of the sidewalk, not clear passage.

### How it is read

- The PDF holds lines and no text. Each figure is an outline of digits, always the same ones, and a leader joins it to the dimension that it belongs to. Where a leader is missing or drawn to the wrong dimension, the section was read by eye (`BY_EYE`): five of them. Two roads and one junction were left out for that reason.
- The title says 1:3,000, but the sheet is drawn at 1:2,500 in the Greek grid. It is laid on today's OpenStreetMap streets by a shift alone, and the middle of half of the sections is then within 1.5 m of its street.
- A section goes to the street between the junctions around it, up to 100 m away. The width in between can differ. A stretch that ends farther away keeps no width, unless the section stands on it. A bend of 60° or more ends it too, also where no third street meets: such a corner leads into another street, as from Patron into Notara.
- Where only the road has a figure, the sidewalks are unknown: the drawing does not say whether there are any.
- Beside an island only the outer sidewalk of each road is known. A strip of 1.6 to 1.8 m beside a sidewalk is left out: the legend names cycle paths.
- 248 of the 251 sections are used. One lies on a highway and is not clear. One has no street of OpenStreetMap that it crosses, and one lies nearer to no stretch than its neighbours do.

### Walking routes

Every street of the town is on the map, so the measured ones join: 92% of the length is in one group. Of 224 routes between measured streets, 4% are mostly unknown, and on average 19% of a route is.

### Checks

- **Length against figure**: the dimensions are drawn to scale, so a figure can be checked against its line. 485 of 641 agree within 0.3 m. Most of the others are roads whose line runs from block to block.
- **By eye**, 31 December 2026: 12 sections chosen at random, with different sidewalks on the two sides, were compared with the drawing. All figures and sides were right. The same day 64 more were looked at, among them the 32 whose dimensions differ most from their figures: all right again.

Not used yet: the ramps and the guide paths for blind people, which the drawing marks too.

## Planned widths

City blocks: layer 6 of the [national planning map](../national-planning-map.md) of the Technical Chamber of Greece, the blocks under «ΚΟΡΙΝΘΙΩΝ», read as in [towns with planned widths only](../planned-widths.md). The settings are in `SURVEYED` of `scripts/build_city_plan.py`. A planned width was clear for 68 of 104 km. It is never compared with today's widths.

## Terms

The page of terms on the municipality's site is empty, and the study states none. The national planning map states none either. Only the widths are used, with credit to the Municipality of Corinth, DENCO and the Technical Chamber. Streets: © OpenStreetMap contributors, ODbL.
