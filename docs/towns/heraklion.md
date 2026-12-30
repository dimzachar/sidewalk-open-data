# Heraklion

**No official width of a road or a sidewalk as it is today was found for Heraklion.** Its records say `best_evidence` `unknown`, and `survey_*` and `clear_passage_m` are blank.

What they do have is `city_plan_street_width_m`: the distance between the legal city blocks on each side, which is the whole street as planned, sidewalks included. It may not be built that way.

- Source: layer `tsp_pol_ot` (legal city blocks) of the municipality's map server. `python scripts/build_city_plan.py heraklion <cache_dir> data` downloads it with the OpenStreetMap street lines and writes both files.
- A width is kept only where the blocks run along the street on both sides, no other street line lies between them, and at least three readings and half of the stretch agree. That gives 287 of 421 km. Divided avenues, squares and streets with a block on one side only stay blank.
- The page shows Heraklion in the "plan" view only, coloured by planned width instead of by the difference from today. It has no summary, routes or ranking, because those need a survey.
- Looked for on 2026-12-26 without result: the municipality's map server has no sidewalk layer and no width in its road layers. The mobility plan's files are no longer on its website. The accessibility plan approved in 2025 is described there, but its maps are not published. The Municipality of Heraklion holds both plans.

## Street names

123 stretches (4.5 km) without a name in OpenStreetMap have the one of the municipality's [layer of streets](https://data.europa.eu/data/datasets/gis-heraklion-wms-herakliovect-map_lin_odiko): `street_name_source` is `municipality` there. `python scripts/add_town_names.py heraklion <cache_dir> data`, run after the script that builds the town, adds them and says when a name counts.

## Terms

Heraklion planned widths: Municipality of Heraklion, layer [`herakliovect:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-heraklion-wms-herakliovect-tsp_pol_ot), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets. Some street names: the municipality's layer of streets, linked above, under the same licence.
