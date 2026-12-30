# Chaidari

`python scripts/build_picture_towns.py <cache_dir> data chaidari` reads figure 11 of the municipality's [mobility plan](https://www.haidari.gr/wp-content/uploads/2023/04/%CE%A02-%CE%A3%CE%92%CE%91%CE%9A-%CE%94%CE%AE%CE%BC%CE%BF%CF%85-%CE%A7%CE%B1%CF%8A%CE%B4%CE%B1%CF%81%CE%AF%CE%BF%CF%85.pdf) (stage 2, PDF page 21, file of January 2023). **It covers about 20 streets, in the centre and around schools. The rest of Chaidari is unknown.**

- `survey_sidewalk_*_class_m`: `none`, `<1.0`, `1.0-1.5`, `1.6-2.0` or `>2.0`. The plan words the second as "0.1-1". `survey_date` is the month of the file, because the plan does not say when the streets were surveyed.
- `survey_pedestrian_street`: the plan's class for a pedestrian street. It has no sidewalk class.
- The plan prints no lengths or shares for these classes, so there is nothing of its own to check the reading against.

## How the picture is read

The picture is 605 x 428 pixels, and one pixel is 5 m. A street has two lines, one for each side, so thin that their colours mix. The colour beside the street, which works for [Rafina, Acharnes and Elefsina](rafina-acharnes-elefsina.md), is not enough here.

- The picture is laid on today's OpenStreetMap streets (0.5 m off in the middle case).
- Every possible pair of classes is drawn on every street with coloured lines, at the size and with the JPEG settings of the picture, and moved up to 4 m sideways. The pair nearest to the picture is kept.
- A side has a class only when everything else there, no line included, fits clearly worse. So a single line between the two sides counts for neither, because it would fit either of them. 10.7 km of street sides have one, and 0.85 km of street is pedestrian. The rest is blank.
- **The map compared by eye**, 29 December 2026: all 209 published stretches were looked at beside their class. Where the pixels do not show clearly which line lies on which side, or the colour belongs to another street, the side was taken out: 53 sides (1.9 km), in `UNCLEAR` in `scripts/build_picture_towns.py`. No side got another class by hand.
- **Streets with a class on one side only**, 30 December 2026: laid beside the plan again. 32 sides (1.4 km) came from a single line whose side can't be told, and are blank now.
- **On test maps with known classes, moved sideways at random, about 97% of the readings were right.** The mistakes are mostly between neighbouring classes. The real picture is less clean than the test maps, so expect more of them here.

## Terms

Chaidari widths: Municipality of Chaidari, mobility plan, stage 2, by LEVER Development Consultants. The [site's terms](https://www.haidari.gr/politiki-aporitou/) offer its content under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/gr/). Changed here: read from a map and joined to OpenStreetMap streets. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
