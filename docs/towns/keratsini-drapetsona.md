# Keratsini-Drapetsona

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says. The data covers Keratsini-Drapetsona.

- City blocks: [`vec:ydom_pol_ot`](https://data.europa.eu/data/datasets/gis-keratsini-drapetsona-wms-vec-ydom_pol_ot).
- A planned width was clear for 128 of 185 km.
- What else exists for this town, and why it is not used, is in `data/inventory/attica.json`.

## Street names

24 stretches (0.9 km) without a name in OpenStreetMap have the one of the municipality's [layer of streets](https://data.europa.eu/data/datasets/gis-keratsini-drapetsona-wms-vec-ty_lin_roads_gis2009): `street_name_source` is `municipality` there. `python scripts/add_town_names.py keratsini-drapetsona <cache_dir> data`, run after the script that builds the town, adds them and says when a name counts.

## Terms

Keratsini-Drapetsona planned widths: the municipality's city blocks, linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets. Some street names: the municipality's layer of streets, linked above, under the same licence.
