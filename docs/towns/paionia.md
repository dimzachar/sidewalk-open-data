# Paionia

`python scripts/build_paionia.py <cache_dir> data` reads maps Π.1.4.Α, Β and Γ, "sidewalk widths", of the [accessibility plan](https://paionia.gov.gr/%CE%AD%CF%81%CE%B3%CE%B1/2023-03-18_sap) of the Municipality of Paionia, part 1, February 2023. They are pictures of 4960 x 3507 pixels in [one archive](https://paionia.gov.gr/wp-content/uploads/2025/01/xartes_p1.zip), one each for Polykastro, Axioupoli and Goumenissa. The three are one town on this site, `paionia`, and the search finds it by each of their names.

- `survey_sidewalk_*_class_m`: `none`, `<1.5`, `1.5-2.1`, `2.1-3.0` or `>3.0`, as in the legend.
- It is the gross width, which the [report](https://paionia.gov.gr/wp-content/uploads/2025/01/tefxos_p1.pdf) calls "μικτό πλάτος", not clear passage. It was measured on site.
- Only the streets that the plan examined have a class: 6 km of streets in the three towns.
- `survey_date` is `2023-02`, the date on the maps. The day of the visits is not stated.

## How it is read

- Each map has north up and a scale bar, 591 pixels for 500 m. It is laid on today's OpenStreetMap streets by the white streets of its ground. Only one place fits, and the blocks of the picture then lie within about 1 m (median).
- Each side of a street has a line on the edge of its block. Every 3 m along the street, its colour is read up to 16 m from the middle. A side is blank when under half of the places show a class, or under 70% of them agree.
- "No sidewalk" is a row of grey dots. The blocks have grey outlines too, but these are thinner than the dots, which is how the two are told apart.
- `RATED` lists the streets that the maps rate. Without it, a lane close to a main street would get the line of that street.
- Blank by hand: the arms of the roundabout of Polykastro, and the lane beside the square of Axioupoli.

## Checks

- **By eye**, 31 December 2026: all stretches were looked at on top of the maps.
- **Made-up maps**: random classes were drawn on the same streets in the same way. All 531 sides that were read had the right class, and 55 stayed blank.
- **The report's text** (pages 70 to 82) gives average widths for some streets. They agree with the maps for Megalou Alexandrou (3.85 m), Kyprou (0.60 to 0.80 m) and Stadiou (2.90 m) in Polykastro. For 1ou Lochou Tavoulari in Goumenissa the text speaks of a sidewalk on one part and one side only, and the map draws more. The site follows the map.

## Looked at and left out

- **Maps Π.1.2, "assessment of the accessibility infrastructure"**, colour each side as "no accessibility infrastructure" or "infrastructure that needs improvement (partly accessible)". The second colour cannot be passed on: it covers Kyprou in Polykastro and Thessalonikis in Axioupoli, where the report itself finds no ramps and no guide path (pages 71, 80 and 81).
- **Maps Π.1.1 and Π.1.3** show the class of each road and the routes to places of refuge.
- **The text of pages 70 to 82** calls some streets "medium to poor", names obstacles and says where ramps are missing, mostly for a whole street and without saying on which side or from where to where.

## Built since the plan

"Construction of sidewalks at the entrances of Polykastro and Axioupoli" (study 28/2022): the municipal committee approved the handover on 10 November 2026 (decision 394/2026, item 13 of its [decisions of that day](https://paionia.gov.gr/news/proskliseis-apofaseis/pa_de/%ce%b1%cf%80%ce%bf%cf%86%ce%ac%cf%83%ce%b5%ce%b9%cf%82-%ce%b4%ce%b7%ce%bc%ce%bf%cf%84%ce%b9%ce%ba%ce%ae%cf%82-%ce%b5%cf%80%ce%b9%cf%84%cf%81%ce%bf%cf%80%ce%ae%cf%82-10-%ce%bd%ce%bf%ce%b5%ce%bc-2026)) and amended it on 16 December (444/2026). The summaries name no street. The [tender of November 2022](https://www.eidisis.gr/aytodioikisi/dimopratisi-ergoy-kataskeyi-pezodromion-stis-eisodoys-ton-oikismon-polykastroy-aksioypolis.html) does: Ethnikis Amynis up to Megalou Alexandrou, the southern entrance up to the junction of Megalou Alexandrou and Gogousi and the northern one up to the camp in Polykastro; Thessalonikis from Olympiados to the junction for Gorgopi and the road to Skra in Axioupoli. Only Ethnikis Amynis and Megalou Alexandrou are on this map. What was built in the end, and how wide, is not published, so no width was changed. `since.paionia` in `data/towns/paionia.json` says so in the letters, and the introduction, the report and the council question say it too. Venizelou, the street to the Health Centre, is not named in the tender.

Not on this map: study 1/2026 for Paionias (450 m, rebuilt) and Alexandrou Panagouli (180 m, new) in Axioupoli.

## Terms

The site and the plan state no reuse terms, and the link "Terms of use" leads nowhere. Only the width classes and one sentence of the plan are used, with credit to the Municipality of Paionia and to Eleni Andreou, who made the plan. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.

OpenStreetMap writes two streets of Axioupoli in Latin letters, "Olimpiadas" and "Ritsou". The map has them in Greek, `NAMES` in the script: Ολυμπιάδος, as the municipality's tender of 2022 writes it, and Ρίτσου, which is only the same letters in Greek.
