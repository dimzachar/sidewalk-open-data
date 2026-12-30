# Agrinio

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says. The data covers Agrinio, with the villages next to it.

- City blocks: [`agriniovec:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-agrinio-wms-agriniovec-tsp_pol_ot).
- A planned width was clear for 204 of 304 km.
- Left out: 47 blocks marked as repealed.
- What else exists for this town, and why it is not used, is in `data/inventory/central-west.json`.

## Street names

367 stretches (15.1 km) without a name in OpenStreetMap have the one of the municipality's [layer of streets](https://data.europa.eu/data/datasets/gis-agrinio-wms-agriniovec-roa_lin_odiko_diktyo_agrinio): `street_name_source` is `municipality` there. `python scripts/add_town_names.py agrinio <cache_dir> data`, run after the script that builds the town, adds them and says when a name counts.

## Terms

Agrinio planned widths: the municipality's city blocks, linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets. Some street names: the municipality's layer of streets, linked above, under the same licence.
