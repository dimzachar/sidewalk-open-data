# Lamia

`scripts/build_lamia.py` makes one record per street stretch, 400 in all (18.5 km), from the municipality's [accessibility plan](https://www.lamia.gr/sites/default/files/field/file/article/2023-11/%CE%A0%CE%91%CE%A1%CE%91%CE%94%CE%9F%CE%A4%CE%95%CE%9F%201_%CE%A3%CE%91%CE%A0%20%CE%94%CE%97%CE%9C%CE%9F%CE%A5%20%CE%9B%CE%91%CE%9C%CE%99%CE%95%CE%A9%CE%9D.pdf) (deliverable 1, June 2023, map 10 on PDF page 152). It covers the centre and the main axes leading to it, not the whole town.

- `survey_sidewalk_*_class_m`: `none`, `<1.5`, `1.5-2.1`, `2.1-3.0` or `>3.0`, from an on-site survey. `survey_date` is the date of the plan, which does not say when the survey was made.
- The plan has no road widths, so Lamia has only the sidewalk view.
- The map draws one line per side of a block. Two sides that face each other at most 36 m apart become one stretch, drawn halfway between them. A side with nothing facing it is a stretch whose other side is blank. Ends that reach into a junction are left out, about 5% of the length.
- The drawing is placed by the Greek Grid printed on its frame. The result was compared with OpenStreetMap afterwards: half of it lies within 1.4 m of a street line there, and 93% within 5 m.
- The plan's chart 15 counts block sides: 3% without a sidewalk, 32% under 1.5 m, 25% from 1.5 to 2.1 m, 18% from 2.1 to 3 m, 10% of 3 m or more, and 12% pedestrian streets. The 606 lines read from the map give 3.3, 31.8, 24.8, 18.6, 10.1 and 11.4%.
- Street names are not in the dataset. They are OpenStreetMap's, in `data/lamia-names.json`, and the page puts them beside the widths.

## Terms

Lamia widths and street lines (`data/lamia.csv`, `data/lamia.geojson`): Municipality of Lamia, accessibility plan, deliverable 1, June 2023, by Com&Com. They are not under the Open Database License. The [municipality's terms](https://www.lamia.gr/basiki-selida/oroi-hrisis-prostasia-prosopikon-dedomenon) allow non-commercial use and reproduction when the result is freely available online and names the source; any other use needs its written permission. Nothing in these two files comes from OpenStreetMap. The names in `data/lamia-names.json`, and the footpaths and streets for the walking routes in `data/footpaths/lamia.geojson` and `data/links/lamia.geojson`, do, and are under the ODbL.
