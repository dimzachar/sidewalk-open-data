# Larissa

`scripts/build_larissa.py` makes one record per street piece from one layer of the municipality's map server, [«ΟΔΟΙ»](https://gis.larissa-dimos.gr/server/rest/services/poleod/Roads/MapServer/2). The layer covers the whole municipality with 15,825 pieces. The file keeps the 6,843 pieces (347 km) that have widths or lie among streets that do.

The layer has no description and no survey date, so `survey_date` is blank.

| Column | Read as | Check |
|---|---|---|
| `pavement_width` | Road: `survey_road_width_m`, 260 km | Road plus both sidewalks is within 0.5 m of the distance between the legal blocks on 54% of 3,563 pieces, the middle one 0.2 m narrower |
| `sidewalk_width_1`, `sidewalk_width_2` | The two sidewalks, 125 km | The same sum |
| `sidewalk_material_1`, `_2` | 7, «ΔΕΝ ΥΠΑΡΧΕΙ» (does not exist), without a width: no sidewalk | None |

- **Nothing says which sidewalk is left and which is right.** On 201 pieces with clearly different sides, number 1 is the wider side to the left 52% of the time, which is chance. So equal widths (60 km) go to both sides, in `survey_sidewalk_left_*` and `_right_*`. Different ones (65 km) go to `survey_sidewalk_narrower_m` and `survey_sidewalk_wider_m`, which name no side.
- **On about 105 km both sidewalks have a width and the material "does not exist".** It may be the strip left for a sidewalk that was never built, but nothing says so. They are blank.
- Zeros are blank, and so are roads over 25 m and sidewalks of 10 m or more (values such as 150 and 600). They look like metres typed without the decimal point, but are not corrected.
- Where only one sidewalk is known it is blank too, because its side is not stated.
- Not used: `category_width` (width category), filled on 157 of the 15,825 pieces, and `road_width`, which nothing explains. The legal blocks (`poleod/topo/MapServer/9`) could give planned widths later.
- **Some of these widths may be the plan.** The layer's own list of width categories (`category_width`, «ΚΑΤΗΓΟΡΙΑ ΠΛΑΤΟΥΣ») is made of standard cross-sections. It has 10 m as 1.75, 6.5 and 1.75 m, and 8 m as 1.5, 5 and 1.5 m. On 205 pieces (12 km) the road and both sidewalks are exactly one of its sections. The layer does not say whether the list is for planned or for built streets. A street can be built just as planned, so they are kept, and the page and the open dataset say it.
- Streets marked as not opened are left out.
- `road_class` translates the layer's own street categories.

## Terms

Larissa widths, street lines and names: Municipality of Larissa. The site's [terms of use](https://www.larissa.gov.gr/en/terms-of-use/) say "Unless otherwise specified, the Website is intended solely for personal and non-commercial use", and ask for the municipality's written consent before its content is copied, changed or published. The project's owner decided on 2026-12-26 to publish these rows with credit. They stay out of the common tables of the open dataset and have a folder of their own in the download.
