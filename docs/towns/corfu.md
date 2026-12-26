# Corfu town

`scripts/build_corfu.py` measures `property_line_street_width_m`, the distance between the blocks on the two sides of a street, on OpenStreetMap streets. It uses the rules of [towns with planned widths only](../planned-widths.md), but these widths are **not planned ones**.

- Blocks: 906 outlines, layer [«Περιγράμματα ΟΤ»](https://services.opendatacorfu.gr/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=corfu:BLOCKS_CORFU&outputFormat=application/json&count=1) of the municipality's open data server. The server does not say what they are or how old.
- **They were read as land registry blocks.** Their only field with a meaning, `ENOT_CODE`, is the first nine digits of the land registry number of the properties inside: true for 1,892 of the 1,897 properties compared in the middle of town. `python scripts/build_corfu.py check <cache_dir>` repeats the comparison.
- So a width is the space between registered properties: the road, its sidewalks and any other public strip. It is not a measured road or sidewalk, and it feeds no ranking.
- A width was clear for 67 of 180 km, half of it 7.2 m or less. Many blocks of the suburbs are large and have no straight line facing the street.
- Covered: Corfu town and the suburbs next to it, not the villages.
- The mobility plan has sidewalk widths at about 45 places. The terms of its site do not allow changes to its content, so they are not used.

## Terms

Corfu widths: block outlines of the Municipality of Central Corfu and Diapontia Islands. The server lists no fees and no access limits, and names no licence. Only distances between the blocks are used, with credit, joined to OpenStreetMap streets.
