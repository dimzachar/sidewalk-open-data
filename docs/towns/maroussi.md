# Maroussi

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says. The data covers Maroussi.

- City blocks: [`maroussi:mar_ot_pl_geom_new_kxkf_v2`](https://data.europa.eu/data/datasets/gis-maroussi-wms-maroussi-mar_ot_pl_geom_new_kxkf_v2).
- A planned width was clear for 143 of 231 km.
- What else exists for this town, and why it is not used, is in `data/inventory/attica.json`.

## Street names

58 stretches (2.4 km) without a name in OpenStreetMap have the one of the municipality's [layer of streets](https://data.europa.eu/data/datasets/gis-maroussi-wms-maroussi-inf_roads): `street_name_source` is `municipality` there. `python scripts/add_town_names.py maroussi <cache_dir> data`, run after the script that builds the town, adds them and says when a name counts.

## Terms

Maroussi planned widths: the municipality's city blocks, linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets. Some street names: the municipality's layer of streets, linked above, under the same licence.
