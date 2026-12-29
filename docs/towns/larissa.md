# Larissa

`scripts/build_larissa.py` makes one record per street piece from the municipality's map server. The streets and their widths are its layer [«ΟΔΟΙ»](https://gis.larissa-dimos.gr/server/rest/services/poleod/Roads/MapServer/2). The planned widths come from its city plan, see below. The layer of streets covers the whole municipality with 15,825 pieces. The file keeps the 6,843 pieces (347 km) that have widths or lie among streets that do.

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
- Not used: `category_width` (width category), filled on 157 of the 15,825 pieces, and `road_width`, which nothing explains.
- **Some of these widths may be the plan.** The layer's own list of width categories (`category_width`, «ΚΑΤΗΓΟΡΙΑ ΠΛΑΤΟΥΣ») is made of standard cross-sections. It has 10 m as 1.75, 6.5 and 1.75 m, and 8 m as 1.5, 5 and 1.5 m. On 205 pieces (12 km) the road and both sidewalks are exactly one of its sections. The layer does not say whether the list is for planned or for built streets. A street can be built just as planned, so they are kept, and the page and the open dataset say it.
- Streets marked as not opened are left out.
- `road_class` translates the layer's own street categories.

## Planned widths

`city_plan_street_width_m` (294 km) is the distance between the facing blocks of the city plan ([«Ο.Τ. - ΑΡΙΘΜΟΣ»](https://gis.larissa-dimos.gr/server/rest/services/poleod/topo/MapServer/7), 4,566 blocks, read on 28 December 2026): the whole street, sidewalks included, as planned. It is read along the municipality's own street lines, by the rules of [the other towns with planned widths](../planned-widths.md).

- Layer 7 has whole blocks. Layer 9, `Ο.Τ. - ΧΡΗΣΗ`, has the same blocks cut by land use.
- The plan's pedestrian streets lie between the blocks, so they have a planned width too. That is why some are only 2 to 4 m.
- Blank, beside squares and wide junctions: 120 pieces beside a block without a number, or with a change that the Council of State annulled or that was rejected (layer 10, `ΤΡΟΠΟΠΟΙΗΣΕΙΣ`), because nothing says which version is drawn; 71 pieces whose road alone is wider than the planned street; and 2 pieces with two planned widths: Rodopoulou (17 m, then 7 m) and Prodromou (7 m, then 5.3 m).
- All of them lie in an area for which the server names an approved plan (layer 18). The blocks of the villages Koilada, Dasochori, Koulouri, Mandra, Koutsochero and Eleftheres do not, so a street there gets none.
- **Not compared with today's widths** (`plan_alone`), because the layer of streets has no date and part of it may be the plan itself. `plan_state` is `unknown`, or `pedestrian`.

Checked against the texts of the plan's changes in layer 10, which name the width of a few streets: Farsalon 22 m, Theofrastou 15 m and then 22 m, Volou 24 m and then 30 m. Those widths came out on each of the three. On the 140 pieces with a width category (`category_width`) in the layer of streets, 92% agree with its total within 0.5 m.

## Terms

Larissa widths, planned widths, street lines and names: Municipality of Larissa. The site's [terms of use](https://www.larissa.gov.gr/en/terms-of-use/) say "Unless otherwise specified, the Website is intended solely for personal and non-commercial use", and ask for the municipality's written consent before its content is copied, changed or published. The project's owner decided on 2026-12-26 to publish these rows with credit, and on 2026-12-29 the planned widths too. They stay out of the common tables of the open dataset and have a folder of their own in the download.
