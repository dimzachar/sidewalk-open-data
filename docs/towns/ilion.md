# Ilion

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says. The data covers Ilion.

- City blocks: [`ilionvec:tsp_pol_oikodomika_tetragona`](https://data.europa.eu/data/datasets/gis-ilion-wms-ilionvec-tsp_pol_oikodomika_tetragona).
- A planned width was clear for 100 of 228 km.
- **Annulled plans are left out.** Ilion's layer marks 682 of its 1,670 blocks as annulled, mostly «Άκυρο ΣτΕ» (annulled by the Council of State), or as outside the plan. The measured distance beside them, about 78 km in all, is not published. `NO_PLAN` in the script holds the words it looks for; a block that was approved again counts.
- What else exists for this town, and why it is not used, is in `data/inventory/attica.json`.

## Terms

Ilion planned widths: the municipality's city blocks, linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets.
