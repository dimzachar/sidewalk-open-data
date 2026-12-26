# Orestiada

`python scripts/build_orestiada.py <cache_dir> data` reads [the map of the site survey](https://www.google.com/maps/d/viewer?mid=16Zj2Gfn9KU84yRUWigO7kAsCkukde7I) for the municipality's accessibility plan of 2023. The [presentation of the plan](https://old.orestiada.gr/wp-content/uploads/2023/08/ParousiasiDiktyouProsvasimotitas.pdf) links to it on PDF page 24. **It covers the walking routes that the plan proposes, about 11 km of sidewalks. The rest of the town is unknown.**

- The map has 289 lines, one per surveyed sidewalk between two cross streets. 168 have a width. The other 121 are left out.
- `survey_sidewalk_*_class_m`: `none` (the map says 0), `<1.0`, `1.0-1.65`, `1.65-2.05` or `>2.05`. The class `1.0-1.65` has 1.50 m inside it.
- It is the gross width ("μικτό πλάτος", PDF page 23), not clear passage. The map says that street furniture gets in the way on 46 of the lines.
- One line of 131 m on Komninon says only "<1.65", which spans two classes. It is blank.
- `survey_date` is blank. The plan does not state the days of the survey.
- The routes were chosen for walking, so the shares here do not describe the town.

## How a line finds its street

The lines run beside today's OpenStreetMap streets, 5 m from the middle in the middle case. So the side of the street is the side the line lies on. Every 2 m along a street the script looks 1.5 to 13 m to each side for a line that runs the same way. A line closer to another street that runs beside it, or beyond another street, does not count. A side gets a class when at least half of the places meet a line and 80% of those agree.

151 of the 167 lines find their street. The other 16 (0.8 km) lie on squares and paths that are not among the streets used here, or too close to the middle of a street to tell the side. Nearly every street has one side only, because the survey followed one sidewalk.

## Not used

- The map also has the state of the paving, ramps and guide paths for blind people.
- The [quantities of a sidewalk project of 2018](https://old.orestiada.gr/wp-content/uploads/2019/08/08PrometriseisPezodromia2018_signed.pdf) give length and width of about 60 short stretches to be repaved or built.

## Terms

The map, the plan and the municipality's site state no reuse terms. Only the width classes are used, with credit to the Municipality of Orestiada and to Lever Development Consultants, who made the plan. Streets: © OpenStreetMap contributors, ODbL.
