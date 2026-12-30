# Florina

`python scripts/build_florina.py <cache_dir> data` reads figure 14 of the municipality's [charging point plan](https://cityoflorina.gr/wp-content/uploads/2021/10/SFIO_FLORINA_PARADOTEO-P1_A-.pdf) (deliverable Π.1.α, PDF page 50, September 2021). **It covers the town centre, about 9 km of streets. The rest of Florina is unknown.**

- `survey_sidewalk_*_class_m`: `none`, `<1.0`, `1.0-1.5`, `1.6-2.0` or `>2.0`. The plan words the second and third as "0.1-1.0" and "1.1-1.5".
- `survey_date` is blank. The plan took the map from an earlier traffic study of Florina and does not say when the streets were surveyed.
- It is the gross width, from the building line to the kerb, not clear passage.
- The map gives no road widths.

## How the picture is read

The picture is 1,501 x 972 pixels, and one pixel is 0.76 m. A street is a white strip with a line on each edge, black or in the colour of its class. Its streets follow OpenStreetMap to within a few metres, and the lines are about 6 m from the middle of the street. So the colour at a fixed distance, which works for [Rafina, Acharnes and Elefsina](rafina-acharnes-elefsina.md), would land on the wrong line here.

- The picture is laid on today's OpenStreetMap streets: 39 of 41 parts of it fit, 5.7 m off in the middle case.
- Each stretch then looks for its own strip, up to 8 m to the left or right, and the colour is read on the two edges of that strip, every 2 m.
- A side is blank when under half of the places show a colour, when under 80% of them agree, when two streets claim the same edge, or when two lines of OpenStreetMap lie in one strip. 16.2 km of street sides have a class and 1.8 km are blank.

## Checks

- On made-up maps with known classes and strips moved up to 6 m sideways, over 95% of the readings were right. The real picture is less clean, so expect more mistakes here.
- **The map compared by eye**, 29 December 2026: all 209 published stretches were looked at beside their class. One side (48 m) had the edge of the street beside it and was taken out, in `MISREAD` in `scripts/build_florina.py`. Looked at again on 30 December 2026: on one stretch of the river road, Ελευθερίας (52 m), the plan draws only the side of the river, and it had been read as the other side. It is turned round, in `MOVED`.
- The plan says in words that Μεγάλου Αλεξάνδρου, Νικολάου Χάσου, 25ης Μαρτίου and Στεφάνου Δραγούμη are mostly over 1.5 m wide, and most other streets of the centre are not. The reading says the same.
- The plan prints no lengths or shares for the classes, so there is no figure of its own to compare with.

## Obstacles

`python scripts/read_obstacles.py <cache_dir> data florina` reads figure 17 of the same plan, PDF page 52: how many obstacles stand on each 100 m of sidewalk. `survey_sidewalk_left_obstacles` and `survey_sidewalk_right_obstacles` are `0` (5.6 km of street sides), `up_to_4` (6.2 km) or `over_7` (1.7 km), on 184 stretches of 42 streets.

- The legend also has "up to 2", drawn on two streets at the northern edge that are not read, and "up to 6", drawn on none.
- As in figure 14, the yellow of the lines is stronger than the yellow of the legend. The order of the colours leaves no doubt.
- 32 of 33 parts of the picture fit, 4.2 m off in the middle case. Each stretch looks for its own strip, as for the widths.
- **Compared by eye**, 30 December 2026: all 184 stretches were looked at on the picture itself. The stretch of Ελευθερίας named above had its mark on the wrong side here too, and is turned round with it.
- The plan says in words that Καπετάν Βαγγέλη and Βασιλέως Γεωργίου have many obstacles, and that shop goods take up part of the sidewalk on Μεγάλου Αλεξάνδρου, Νικολάου Χάσου, Σαρανταπόρου and 25ης Μαρτίου. The first two are read as over 7 per 100 m.
- It names the kinds (signs, lights, poles, café tables, illegally parked cars and motorbikes) but not which stands where, nor the day of the count.
- A side whose width is unknown or that has no sidewalk stays blank.
<<<<<<< HEAD
- A sidewalk with `up_to_4` or `over_7` is no longer called wide enough for a wheelchair, but unknown. So "How far in 10 minutes?" is no longer offered for a wheelchair here, only for the two wider needs: `tests/test_reach.py` sets the limit.
- The question for the council and the printed report say on how many kilometres the plan finds them, counted from these columns at each build (`on_the_map()` in `scripts/in_the_way.py`, `mapped()` in `site/report.js`).
=======
- A sidewalk with `up_to_4` or `over_7` is something in the way for a wheelchair: `inWay()` in `site/fit.js`.
>>>>>>> origin/master

## Terms

The site and the plan state no reuse terms. Only the widths and the obstacles are used, with credit to the Municipality of Florina and to I. Kougianos and Associates, who made the plan. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
