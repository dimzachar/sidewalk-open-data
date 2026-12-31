# Pyli

`python scripts/build_pyli.py <cache_dir> data` reads [map Χ.6](https://dimospylis.gr/wp-content/uploads/2025/11/A0_X6-%CE%A0%CE%BB%CE%AC%CF%84%CE%BF%CF%82-%CF%80%CE%B5%CE%B6%CE%BF%CE%B4%CF%81%CE%BF%CE%BC%CE%AF%CE%BF%CF%85-1.pdf), "sidewalk width", of the municipality's traffic study, drawn at 1:2,000 in October 2025. It is one of the drawings under the [invitation to the public consultation](https://dimospylis.gr/prosklisi-se-anoichti-diavoulefsi-par/). The [first technical report](https://dimospylis.gr/wp-content/uploads/2025/11/1%CE%B7-%CE%A4%CE%B5%CF%87%CE%BD%CE%B9%CE%BA%CE%AE-%CE%88%CE%BA%CE%B8%CE%B5%CF%83%CE%B7.pdf) (August 2025) has the same map as a small picture and explains it on page 38. **It covers the town of Pyli, about 17 km of streets. The other villages of the municipality are not in it.**

- `survey_sidewalk_*_class_m`: `none`, `<1.0`, `1.0-1.5`, `1.6-2.0` or `>2.0`. The study words the second and third as "0.1-1.0" and "1.1-1.5".
- `none` is the study's 0. Table 3.5 of the report explains it as "none, or not paved", so a strip of earth is in it too.
- It is the gross width, from the kerb to the building line, not clear passage.
- `survey_date` is 2025: the study was given out on 3 April 2025, and its report speaks of visits in April and May.
- The report puts the width of the road in three classes, but prints only their shares, not a map.

## How it is read

The PDF holds lines, not a picture: the outline of every city block, and on it one line per sidewalk in the exact colour of its class. So no colour is guessed.

- The sheet carries no coordinates, only its scale and north. The middle between two sidewalks that face each other is laid on the middle of today's OpenStreetMap streets. Only one place fits. The scale comes out within 0.2% of 1:2,000, and the middle case is 1.0 m off, 9 of 10 within 2.8 m.
- From each street, every 3 m, the first line on each side is taken, up to 22 m away. A black outline says nothing. A side is blank when under half of the places show a class, or when under 70% of them agree, for example where the width changes halfway.
- In a few places two sidewalks are drawn on top of each other. The one drawn last is the one to be seen, and counts.
- The sides where a cycle path was being built have triangles instead of a colour. The study left them out, and so they are blank here.

## Checks

- **Compared by eye**, 31 December 2026: all stretches were looked at beside the drawing.
- **The study's own shares** (page 38): 27% none, 14% over 2.0 m, and "about 20%" for each of the three classes between. The lines of the drawing have 27, 14, 20, 20 and 19% by length, and what was read here has the same within 2 points.

## The condition of the sidewalks

`python scripts/read_quality.py <cache_dir> data pyli` reads figure 3.18 of the report (PDF page 42), "sidewalk quality". `survey_sidewalk_left_quality` and `survey_sidewalk_right_quality` are `poor_quality` (6.4 km of street sides, «Κακή» in the legend), `medium` (12.3 km, «Μέτρια») or `high` (0.9 km, «Καλή»).

- **What it rates**: page 39 of the report calls 52% poor, 44% medium and 4% good. It counts places without a sidewalk as poor, and says that irregular stone was laid in much of the part rated medium. It explains no step and does not say whether obstacles count.
- A side without a sidewalk, or with an unknown width, has no word here, so the shares above are not the study's.
- **How it is read**: the picture has 663 by 469 pixels, 2.46 m each. The study's drawing of the widths shows the same sidewalks as lines, so the picture is laid on that drawing, and the colour is read every 2.4 m along its lines (`quality()` in `scripts/build_pyli.py`).
- **Checked on a map with known answers**: the report has the map of widths as a picture of the same size too (figure 3.17). Read in the same way, 517 of the 520 sides that got a class have the one of the drawing. In figure 3.18, all 165 sides without a sidewalk that could be read are poor, as the report says, and the readings together, with those sides, have the study's shares within 2 points.
- **Compared by eye**, 31 December 2026: every stretch beside the picture. One side with two colours mixed was taken out (`WRONG`).

The report's other maps (road surface, slope, parking rules, parking places) say nothing of the sidewalks. The two reports record ramps and obstacles for no street, and crossings only as 12 places.

## Terms

The site and the study state no reuse terms. Only the width classes, the rating of the condition and one sentence of the study are used, with credit to the Municipality of Pyli and to Nikolaos Koutroumpis, who made the study. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
