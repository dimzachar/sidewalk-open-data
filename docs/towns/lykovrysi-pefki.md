# Lykovrysi-Pefki

`python scripts/build_lykovrysi_pefki.py <cache_dir> data` reads drawing Χ.4 of the municipality's [mobility plan](https://likovrisipefki.gr/polites/sxediou-viosimis-astikis-kinitikotitas-svak.html), "geometric characteristics of the streets", dated November 2022: [sheet 1](https://likovrisipefki.gr/images/sbak/A%20PHASE/CH4.%20GEOMETRIKA%20CHARAKTERISTIKA%20ODON_1.pdf) and [sheet 2](https://likovrisipefki.gr/images/sbak/A%20PHASE/CH4.%20GEOMETRIKA%20CHARAKTERISTIKA%20ODON_2.pdf), by A. & I. Presvelos & Co. and IRIS. They are CAD drawings, so the figures and letters are read as text, not from a picture.

The plan draws one cross-section per block: a line across the street with the width of the road in metres, and a letter for the sidewalk on each side.

| Column | In the drawing |
|---|---|
| `survey_road_width_m` | The figure on the middle of the cross-section, "road width", 3.0 to 14.0 m |
| `survey_sidewalk_*_class_m` | Ringed Α: `none`. Α: `<0.8` (the legend says 0 to 0.80 m). Β: `0.8-1.5`. Γ: `>1.5` |
| `survey_pedestrian_street` | OpenStreetMap has a pedestrian street where the drawing is hatched as an existing one |

- **A cross-section is one place, not the narrowest one.** It is given to the whole block it stands on, between two junctions, up to 100 m away. Where a block has several, each stretch takes the nearest. The plan does not say how the widths were measured.
- **Coverage:** 81.1 km of streets, with a road width on 69.8 km and a class on 82% of the street sides. A street without a cross-section is listed as unknown when streets with one lie around it.
- **Placing.** The sheets have a scale and a north, but no coordinates. 217 cross-sections are on both sheets, which joins them. Every position on the OpenStreetMap streets was tried: 63% of the cross-sections fall on a street at the best one and 26% at the next best. The drawing is then up to 10 m off in places, so each part is shifted by what the cross-sections around it say. After that they lie 1.0 m (median) from the middle of a street.
- **Check.** The street names printed on the sheets were not used for placing. Of 541 labels beside a named street, 504 have the name that OpenStreetMap gives it. Many of the others are streets that OpenStreetMap lacks or names differently, such as Δημοκρατίας, its Λυκοβρύσεως.
- **The drawing compared by eye**, 29 December 2026: every published side was laid on the two sheets beside its letter. On 10 stretches the nearest cross-section stood round a bend, on another street, and on one the letters can't be told apart. What came from there is left blank, 0.5 km of streets, in `MISREAD` in `scripts/build_lykovrysi_pefki.py`.
- **Left out:** 54 of the 958 cross-sections, which have no street of the map within 6 m that they cross squarely. Many are in the Solar Village, whose lanes OpenStreetMap does not hold as streets. Also the widths of pedestrian streets and of the islands, the parking lanes and the slopes.
- A side is blank where the drawing has no letter for it, such as the side of an island.

## Terms

Widths: Municipality of Lykovrysi-Pefki, mobility plan, phase A, drawing Χ.4, November 2022. Neither the site nor the drawings state reuse terms; only the widths are taken from them. Streets: © OpenStreetMap contributors, ODbL, straight from OpenStreetMap.
