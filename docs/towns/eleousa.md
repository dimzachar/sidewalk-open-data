# Eleousa (Municipality of Zitsa)

`python scripts/build_eleousa.py <cache_dir> data` makes one record per street stretch, 782 in all (34.1 km), from [phase C of the municipality's traffic study of Eleousa](https://www.zitsa.gov.gr/files/kikloforiaki_meleti/C_FASI_KIKLOFORIAKI_MELETI.pdf) (July 2021). Sheet Γ-02, page 2 of the PDF, is a vector drawing at 1:2000 with named layers and a grid in EPSG:2100.

| | |
|---|---|
| Planned width of the whole street | 28.6 km |
| Usual width of both sidewalks | 2.7 km |
| Usual width of one sidewalk | 3.2 km |

- `city_plan_street_width_m`: the distance between the facing street lines (ρυμοτομικές γραμμές, layers `ΠΕ-ΡΓ` and `ΠΕ-ΟΡΓ`), read by the same rules as in the other towns with planned widths. The building lines (`ΠΕ-ΟΓ`) are not used. It is a plan, and never feeds the "fix first" list.
- `outline_sidewalk_*_width_m`: the median of readings every 2 m across the outline of a sidewalk (layer `ΥΚ-ΠΕΖΟΔΡΟΜΙΑ`), kept only where they cover half of the stretch.
- `outline_sidewalk_*_widest_m`: the widest circle that fits in the outline beside the stretch.
- A blank side is unknown. The drawing does not say that a sidewalk is missing.
- 28 of the 96 outlines lie away from every city block. Most are traffic islands. They are not read.
- An outline that the street's own line runs over is not read from that street, because the line is then off its middle.
- The page shows the planned widths by themselves (`plan_alone` in `data/towns/eleousa.json`): the width of the whole street today is not known, so nothing is compared.

## What is inferred

The drawing's legend does not explain the layer of the sidewalks. That they are the ones that existed in 2021 is read from the name of the layer, whose prefix stands apart from that of the proposals (`ΠΚΟ`), and from what it draws. The study's technical report says that the base map was made from aerial photographs, not measured on the street. That is why these widths are in the `outline_*` columns and not in `survey_*`.

## Check

- Sheet Γ-03 draws the two central avenues again at 1:500. Each of its 25 sidewalk outlines is on this sheet too, with the same area within 1% and the same widest point within 2 cm, so the scale is right.
- The street lines of OpenStreetMap run between the street lines of the drawing, without a shift.
- 25 stretches picked at random were looked at on the drawing. Two showed a street line on top of a sidewalk, which led to the rule above. The others matched.
- On 2026-12-29 all 211 sidewalk widths were looked at on the drawing. No mistake was found.
- Planned widths fall on round figures, as a plan's do: most read 8 m, and then 12, 14, 18 and 20 m.

## Missing

Road widths, crossings and ramps, and the other villages of the municipality. The study's proposed pedestrian streets are not used.

## Street names

529 stretches (24.0 km) without a name in OpenStreetMap have the one written on sheet Γ-02 of the same drawing: `street_name_source` is `municipality` there. `python scripts/add_town_names.py eleousa <cache_dir> data`, run after the script that builds the town, adds them and says when a name counts.

## Terms

The municipality's [terms of use](https://www.zitsa.gov.gr/terms) do not allow its content to be changed, copied, displayed in public or used commercially. The widths are published here with credit to the municipality, on the decision of the owner of this map, and stay out of the common tables of the open dataset. Street lines and names: OpenStreetMap contributors, ODbL. Some street names: the same drawing.
