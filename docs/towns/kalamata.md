# Kalamata

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says. The data covers Kalamata, with Paralia Vergas and Thouria.

- City blocks: [`klmtvec:tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-kalamata-wms-klmtvec-tsp_pol_ot).
- A planned width was clear for 145 of 241 km.
- **Annulled plans are left out.** Only a second layer, [`klmtvec:tsp_pol_ot_rymotomika_oria_final`](https://data.europa.eu/data/datasets/gis-kalamata-wms-klmtvec-tsp_pol_ot_rymotomika_oria_final), says so: the plan of Paralia Vergas (264 blocks) was struck down at the Council of State, and 7 km there are left out.
- What else exists for this town, and why it is not used, is in `data/inventory/south-islands.json`.

## Street names

307 stretches (12.3 km) without a name in OpenStreetMap have the one of the municipality's [layer of streets](https://data.europa.eu/data/datasets/gis-kalamata-wms-klmtvec-roa_lin_roads_messinia): `street_name_source` is `municipality` there. `python scripts/add_town_names.py kalamata <cache_dir> data`, run after the script that builds the town, adds them and says when a name counts.

## Terms

Kalamata planned widths: the municipality's city blocks, linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets. Some street names: the municipality's layer of streets, linked above, under the same licence.
