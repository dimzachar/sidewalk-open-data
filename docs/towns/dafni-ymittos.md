# Dafni-Ymittos

`scripts/build_dafni_ymittos.py` makes one record per street section, 881 in all, 56 km, from [stage A of the municipality's mobility plan](https://www.dafni-ymittos.gov.gr/wp-content/uploads/ddy-old/2021/09/SBAK_DafnisYmittou_Stadio-A.pdf) (February 2021). Appendix II, PDF pages 169 to 212, has two rows for each section, one for each side: street, from, to, length, road width, sidewalk width, condition. The figures are metres.

The table has no coordinates. A section is placed where OpenStreetMap has the same street between the same two cross streets, and the length differs by at most 10 m or 25%.

| What happened to the 1,187 sections | |
|---|---|
| On the map | 881 |
| The two streets do not meet on OpenStreetMap, or have another name there | 134 |
| Another length | 77 |
| Lies over another section | 42 |
| No figure, only a word such as «ήπιας» (traffic calmed) | 45 |
| Street not found | 8 |

- `survey_road_width_m` is the road from kerb to kerb, as the plan's map draws it. It is blank where the table has two figures, such as 7/7.
- `survey_sidewalk_*_min_m` and `_max_m` hold the same figure: the table has one for each side. 0 means that there is no sidewalk.
- Right and left are those of a person walking from the first cross street to the second. The table does not say so. The check below shows it.
- `survey_sidewalk_*_condition` is the plan's own rating of each sidewalk: good, fair or poor (section 3.8.2: its width, what stands on it, damage). Blank where there is no sidewalk.
- `survey_trees_*` and `survey_illegal_parking_*` are the trees and the illegally parked vehicles counted on that side, once. The table gives no day, and does not say whether the vehicles stood on the sidewalk. Its list of what was recorded has "cars on the sidewalk", but the table has no such column. So the letter does not ask to clear them from the sidewalk.
- `survey_beside_*` says that the table ticks bins or a kiosk on that side, and `survey_sidewalk_*_guide_path` is `present` where it ticks a guide path for blind people. A tick says neither how many nor where on the sidewalk. A blank says nothing, because the plan does not say that it means none.
- All of these are blank on a side whose width the plan's map contradicts, because the two sides may be swapped.
- `survey_page` is the PDF page of the row.

## Check

The plan's [own map](https://www.dafni-ymittos.gov.gr/wp-content/uploads/ddy-old/2021/09/Xartes_Stadio-A.pdf) (pages 14 to 16) prints the widths on the drawing. It was fitted to the streets by the names on it: the typical name lands about 1 m from its street. Where a figure could be read beside a placed section, it is the same on the same side for 1,811 of 1,902 sidewalks, and for 929 of 939 roads. The 101 others are left blank (`CONTRADICTED` in the script). The mean sidewalk is 1.73 m here, and 1.70 m in Ymittos and 1.66 m in Dafni in the plan's text. Of the 2,172 rows with a width and a rating, 50.0% are good, 47.3% fair and 2.7% poor, the same as in the plan's text. The table ticks a guide path on 151 sides, exactly as many as the text, bins on 644 (639 in the text) and kiosks on 16 (17 kiosks in the text). On the map are 125, 485 and 13. All 116 rows of pages 180 and 190 were compared with the printed table, and every tick agrees.

## Missing

Clear passage, the city plan, crossings, ramps and routes. The plan's table also has legally parked vehicles, goods, hydrants, ramps, and poles or bollards, which are not used here. Goods have 2 ticks and hydrants 8. The ticks for ramps and for poles or bollards are not complete: the plan's own photo of a ramp (PDF page 139, Κερασούντος and Φιλαδελφείας) shows both, and the table has neither at that corner. It ticks ramps on 118 sides, while the text counts 320 ramps.

## Terms

The municipality's [terms of use](https://www.dafni-ymittos.gov.gr/oroi-chrisis/) allow personal use, and do not allow the content of its website to be changed, sold or exploited. The widths, the condition, the counts and the ticks are published here with credit to the municipality, and stay out of the common tables of the open dataset. Street lines and names: OpenStreetMap contributors, ODbL.
