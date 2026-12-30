# Lamia

`scripts/build_lamia.py` makes one record per street stretch, 400 in all (18.5 km), from the municipality's [accessibility plan](https://www.lamia.gr/sites/default/files/field/file/article/2023-11/%CE%A0%CE%91%CE%A1%CE%91%CE%94%CE%9F%CE%A4%CE%95%CE%9F%201_%CE%A3%CE%91%CE%A0%20%CE%94%CE%97%CE%9C%CE%9F%CE%A5%20%CE%9B%CE%91%CE%9C%CE%99%CE%95%CE%A9%CE%9D.pdf) (deliverable 1, June 2023, map 10 on PDF page 152). It covers the centre and the main axes leading to it, not the whole town.

- `survey_sidewalk_*_class_m`: `none`, `<1.5`, `1.5-2.1`, `2.1-3.0` or `>3.0`, from an on-site survey. `survey_date` is the date of the plan, which does not say when the survey was made.
- The plan has no road widths, so Lamia has only the sidewalk view.
- The map draws one line per side of a block. Two sides that face each other at most 36 m apart become one stretch, drawn halfway between them. A side with nothing facing it is a stretch whose other side is blank. Its street lies on the outside of its block, which the two sides joined at its corners show. (Until 30 December 2026 one of these 46, Anastasiou, was drawn inside its block, with its sidewalk on the wrong side.) Ends that reach into a junction are left out, about 5% of the length.
- The drawing is placed by the Greek Grid printed on its frame. The result was compared with OpenStreetMap afterwards: half of it lies within 1.4 m of a street line there, and 93% within 5 m.
- The plan's chart 15 counts block sides: 3% without a sidewalk, 32% under 1.5 m, 25% from 1.5 to 2.1 m, 18% from 2.1 to 3 m, 10% of 3 m or more, and 12% pedestrian streets. The 606 lines read from the map give 3.3, 31.8, 24.8, 18.6, 10.1 and 11.4%.
- Street names are not in the dataset. They are OpenStreetMap's, in `data/lamia-names.json`, and the page puts them beside the widths.

## Promised, not built

`data/promised/lamia.json` has the 123 stretches, on 35 streets and 2 squares, where [deliverable 2](https://www.lamia.gr/sites/default/files/field/file/article/2023-11/%CE%A0%CE%91%CE%A1%CE%91%CE%94%CE%9F%CE%A4%CE%95%CE%9F%202_%CE%A3%CE%91%CE%A0%20%CE%94%CE%97%CE%9C%CE%9F%CE%A5%20%CE%9B%CE%91%CE%9C%CE%99%CE%95%CE%A9%CE%9D.pdf) of the plan (September 2023, pages 21 to 90) widens a sidewalk or builds one to a stated width. `scripts/read_lamia_plan.py` reads them from the tables. Page 98 gives the works at most two years from the approval of the plan. The page shows them in the list "Promised, not built" (`site/features/promised.js`).

- A street counts as not built only when a dated source from after the two years says so. That is two streets, Karaiskaki and Ypsilantou, from an interview with the deputy mayor for technical works on 15 November 2026, read again on 28 December 2026: "50-60-70" cm, with a study prepared and money being sought. It calls Ypsilantou «Υψηλάντη». The same interview calls the works on Kyprou and Leonidou about 90% done. The other 33 are "not checked".
- The letter to the municipality about these two streets (`site/features/ask-town.js`) and a question for the municipal council in the town's report say the same, with the three sources. `scripts/build_promised.py` writes both. Lamia has no list of worst streets, because its street names must stay apart from its widths, so the question uses only the plan and the interview.
- The deadline always has its condition, "if so", because the year of the approval is known from the article only.
- The widths on the map never prove that nothing was built: they are from June 2023, before the plan.
- The approval in 2023 comes from a local article of 2 November 2026. The decision itself was not found.
- To add what became of another street, put it in `later.streets`. A source with another date than the interview needs a date of its own for each street first.

## Terms

Lamia widths and street lines (`data/lamia.csv`, `data/lamia.geojson`): Municipality of Lamia, accessibility plan, deliverable 1, June 2023, by Com&Com. The planned works (`data/promised/lamia.json`): deliverable 2 of the same plan, September 2023. They are not under the Open Database License. The [municipality's terms](https://www.lamia.gr/basiki-selida/oroi-hrisis-prostasia-prosopikon-dedomenon) allow non-commercial use and reproduction when the result is freely available online and names the source; any other use needs its written permission. Nothing in these two files comes from OpenStreetMap. The names in `data/lamia-names.json`, and the footpaths and streets for the walking routes in `data/footpaths/lamia.geojson` and `data/links/lamia.geojson`, do, and are under the ODbL.
