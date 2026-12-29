# Kos

`python scripts/build_picture_towns.py <cache_dir> data kos` reads figure 29, "total width of sidewalks", of the [mobility plan, stage 2](https://kos.gov.gr/wp-content/uploads/2021/03/%CE%A3%CF%84%CE%B1%CC%81%CE%B4%CE%B9%CE%BF-2.pdf), PDF page 32. It is a picture on top of OpenStreetMap, with one line per side of a street: 1.5 m and more, or under 1.5 m. How a picture is placed and read is explained for [Rafina, Acharnes and Elefsina](rafina-acharnes-elefsina.md).

- 4.5 km of streets in the area the plan surveyed, around the harbour. 89% of the street sides have a class: 87.7% of 1.5 m and more, 12.3% under.
- The picture lies 0.3 m (median) off today's streets, with 31 of 45 blocks fitting. The street map in it is dimmed, so `light` is lower than for the other towns. The page holds two maps of the same size, and `only` picks the second.
- On a map drawn on the same streets with made-up classes, stored at the same size with loss of quality, every reading was right. That map is cleaner than the real one, so it is a best case.
- **The map compared by eye**, 29 December 2026: all 107 published stretches were looked at beside their class. No mistake was found.
- It is the total width. The plan says (PDF page 31) that obstacles leave less than 1.5 m on some shopping streets, so nothing here is stored as clear passage.
- The map has no class for a missing sidewalk. A side without a colour is blank.
- `survey_date` is blank. The plan gives no day for the sidewalks; its traffic counts are from 14 to 16 February 2022 (PDF pages 13 and 19).
- The address needs the accent of "Στάδιο" as a separate character (`%CE%B1%CC%81`). With the usual spelling the site answers 404.

## Terms

Municipality of Kos, mobility plan, stage 2. The plan states no reuse terms; the foot of the municipality's site says "© 2022. All Rights Reserved". Only the width classes are taken, with credit. Streets: © OpenStreetMap contributors, ODbL.
