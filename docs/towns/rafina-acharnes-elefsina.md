# Rafina, Acharnes and Elefsina

`python scripts/build_picture_towns.py <cache_dir> data` reads the sidewalk maps in three mobility plans. They are pictures, drawn on top of OpenStreetMap, with one coloured line per side of a street. The script lays each picture on today's OpenStreetMap streets and reads the colour beside them, every 3 m on each side. It keeps a class when at least half of the places show one and 70% of those agree. Everything else is blank.

| | Source | Streets | Sides with a class | Misfit (median) | Right on test maps |
|---|---|---|---|---|---|
| Rafina and Pikermi | [Chapter 8](https://rafina-pikermi.gr/wp-content/uploads/2023/02/%CE%9A%CE%95%CE%A6-8-%CE%95%CE%9D%CE%91%CE%9B%CE%9B%CE%91%CE%9A%CE%A4%CE%99%CE%9A%CE%97-%CE%9C%CE%95%CE%A4%CE%91%CE%9A__%CE%95%CE%9A%CE%942.pdf), September 2021, PDF page 7 | 214.5 km | 79% | 0.5 m | 97% |
| Acharnes, centre | [Deliverable B](https://acharnes.gr/sites/default/files/%CE%A3%CE%92%CE%91%CE%9A%20%CE%A3%CE%A4%CE%91%CE%94%CE%99%CE%9F2.zip), 2022, figure 49, PDF page 120 | 17.7 km | 88% | 0.4 m | 99% |
| Elefsina and Magoula, centres | [Stage 2](https://elefsina.gr/sites/default/files/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%95%CE%BB%CE%B5%CF%85%CF%83%CE%AF%CE%BD%CE%B1%CF%82.pdf), survey of 2022, figures 17 and 18, PDF pages 46 and 47 | 38.3 km | 89% | 0.4 m and 0.2 m | 98% and 97% |

- **Right on test maps**: maps drawn on the same streets with made-up classes, then stored at the same size with the same loss of quality, and read back. They are cleaner than the real pictures, so take the figure as a best case.
- Rafina's plan prints its own shares: 52.92% with no sidewalk, 34.46% under 1.5 m, 7.74% from 1.5 to 2.1 m, 2.81% from 2.1 to 3 m and 1.71% over 3 m. The lengths read here give 65.3%, 26.3%, 4.6%, 2.9% and 0.9%. Taken only among the streets that have a sidewalk, under 1.5 m is 74% in the plan and 76% here.
- The difference in Rafina was checked and does not come from the reading. The picture alone, counting coloured pixels and dividing by the width of the lines, gives about 70% with no sidewalk. Unread sides would raise the share, not lower it: most lie opposite a wide line, which hides the thin grey line for no sidewalk. Counting blocks between junctions instead of metres gives 59 to 61%, which is part of the way. The plan does not say what it counted.
- Acharnes' plan says that about 21% of the sidewalks are wide enough, and Elefsina's says 10%. Here 16.8% and 8.9% of the length read is in the class of 1.5 m or more.
- In Rafina's picture one pixel is 4.4 m and the lines of the two sides run together. Only the outer edge of a side is read, and a missing sidewalk opposite a wide line often stays blank. The plan's class for an unformed sidewalk (0.36%) is left blank too.
- Elefsina's maps are titled "usable width" (ωφέλιμο πλάτος). The plan does not say how obstacles were counted, so it is stored as a sidewalk class and never as clear passage. The island between two carriageways is left out.
- **The maps compared by eye**, 29 December 2026: every published stretch, straightened, was looked at beside its class, and the doubtful ones again pixel by pixel. Taken out, in `UNCLEAR` in `scripts/build_picture_towns.py`: in Rafina 90 sides (2.6 km) of 4,418 stretches, in Acharnes 5 sides (0.2 km) of 433, in Elefsina 6 sides (0.1 km) of 907. Most are short links that cross another street or run beside it and had been given that street's line. No side got another class by hand.
- **Streets with a class on one side only**, 30 December 2026: in Acharnes all 70 and in Elefsina all 174 were laid beside the plan again. One side in Elefsina (34 m), where the line lies in the middle of the street, is blank now.
- A street without any class is listed as unknown when streets that were read lie around it. Farther out, streets are not in the files.

## Promised, not built, in Rafina

`data/promised/rafina.json` has table 3 of [deliverable 2](https://rafina-pikermi.gr/sites/default/files/%CE%A02%20%CE%A3%CE%91%CE%A0%20%CE%A1%CE%91%CE%A6%CE%97%CE%9D%CE%91%CE%A3%20%CE%A0%CE%99%CE%9A%CE%95%CE%A1%CE%9C%CE%99%CE%9F%CE%A5.pdf) of the accessibility plan (January 2023, pages 40 to 45): 19 stretches on 13 streets for new sidewalks with at least 1.5 m of clear passage. It was typed from the table. Page 229 says that the works must be completed within two years of the approval. The list is `site/features/promised.js`, as in [Lamia](lamia.md#promised-not-built).

- One street counts as not built: Fleming Avenue from Dimokratias to Evoikou, about 617 m. On [22 April 2026](https://rafina-pikermi.gr/deltia-typoy/dimotiki-archi-rafinas-pikermioy-gia-tin-anavathmisi-tis-l-flemingk-i-veltiosi-ton-ypodomon-apotelei-eythyni-apenanti-stin-koinonia/) the municipality wrote that the upgrade of the avenue, with «τη δημιουργία πεζοδρομίων», was at its environmental impact study. That [study](https://rafina-pikermi.gr/wp-content/uploads/2026/03/T2_tex_ek_mpe_fleming.pdf) of the Region of Attica covers the avenue from Marathonos to Evoikou. Parts of the stretch do have a sidewalk, so nothing says that there is none.
- Soukatzidi is shown as "a sidewalk built", because the municipality said so on [5 April 2026](https://rafina-pikermi.gr/deltia-typoy/paremvaseis-gia-ti-veltiosi-ton-pezodromion-apo-ton-dimo-rafinas-pikermioy/), without naming the part. The other 11 are "not checked".
- The decision that approved the plan was not found. The municipality announced on [29 March 2023](https://rafina-pikermi.gr/eidika-themata/oloklirothike-me-epitychia-to-schedio-astikis-prosvasimotitas/) that it was complete and «θεσπισμένο», so every text says "if it was approved by then".
- The widths on the map are from September 2021, before the plan, and prove nothing about it.
- `ways` holds the OpenStreetMap ways that are meant. When OpenStreetMap splits one, a test fails and the numbers need another look.

## Obstacles and broken slabs, in the centre of Rafina

`python scripts/read_obstacles.py <cache_dir> data rafina` reads the map of the state of the sidewalks on PDF page 10 of the same chapter. `survey_sidewalk_left_obstacles` and `survey_sidewalk_right_obstacles` are `many` ("many obstacles and broken slabs", 4.4 km of street sides), `some` ("obstacles, slabs in good condition", 9.5 km) or `few` ("few or no obstacles, slabs in very good condition", 11.9 km), on 458 stretches of 88 streets.

- The plan often rates parts of one side of a block differently. A word is kept only where it holds along more than half of the side: three quarters of the places must show a colour, and 70% of those the same one. Taking the usual half would have given 33.7 km instead of 25.8 km, with words that hold on a third of a side.
- One pixel is 1.5 m, against 4.4 m in the map of widths. 37 of 39 blocks fit, 2.4 m off (median).
- **Compared by eye**, 30 December 2026: every stretch was looked at on the picture itself. Three stretches had a side with the colour of the street beside it and were taken out, in `WRONG` in `scripts/read_obstacles.py`.
- Its line for "no sidewalk" agrees with the map of widths: 7.6 km are missing on both, and 0.1 km have a rating here and no sidewalk there. Those stay blank, as do sides whose width is unknown.
- The map of the whole municipality on page 9 is too coarse and disagrees with the widths. The one of Pikermi on page 11 is not used.
- The question for the council and the printed report say on how many kilometres the plan finds them, counted from these columns at each build (`on_the_map()` in `scripts/in_the_way.py`, `mapped()` in `site/report.js`).

## Condition of the sidewalks in Acharnes and Elefsina

`python scripts/read_quality.py <cache_dir> data acharnes elefsina` reads one more map of the same streets: figure 48 of Acharnes (PDF page 119), and figures 19 and 20 of Elefsina and Magoula (PDF pages 47 and 48). `survey_sidewalk_left_quality` and `survey_sidewalk_right_quality` are `both_good` («Καλή» in the legends) or `both_not_good` («Κακή»): the plans rate damaged slabs and obstacles together, and do not say which of them they found. It is on the card of a street, in the letter about it, and as a total in the question for the council and the report of the town (`"state": "quality"`, `on_the_map()` in `scripts/in_the_way.py`): no list or grade reads it. The open dataset has it too.

- Good and not good: 11.4 and 18.5 km of street sides in Acharnes, 25.6 and 34.7 km in Elefsina. The plans say that about 55% and 60% are not in good condition or missing. Their "missing" is not in these lengths, so they can't be compared directly.
- **Compared by eye**, 30 December 2026: every stretch with a word was looked at beside the plan. In Elefsina four sides had the colour of another street and were taken out, in `WRONG` in `scripts/read_quality.py`. In Acharnes none.
- A side whose width is unknown, or that has no sidewalk, has no word.
- "Not good" counts as something in the way of a wheelchair (`worn()` in `site/fit.js`), because obstacles are part of the rating.

## Terms

Rafina widths: Municipality of Rafina-Pikermi, mobility plan, chapter 8, September 2021, by VMC Techniki. The [site's terms](https://rafina-pikermi.gr/oroi-chrisis/) offer its content under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/gr/). Changed here: read from a map and joined to OpenStreetMap streets.

Acharnes widths: Municipality of Acharnes, mobility plan, deliverable B, 2022. Elefsina widths: Municipality of Elefsina, mobility plan, stage 2. Neither the sites nor the plans state reuse terms; only the width classes and the rating of the condition are taken from them. Streets of all three towns: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
