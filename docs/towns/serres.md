# Serres

`scripts/build_serres.py` makes one record per street section, 34 in all, 10 km, from [part 2 of the municipality's accessibility plan](https://serres.gr/wp-content/uploads/2024/11/%CE%A02_%CE%A3%CE%91%CE%A0-%CE%94.-%CE%A3%CE%95%CE%A1%CE%A1%CE%A9%CE%9D_v5.pdf) (2023). Chapter 3, PDF pages 14 to 72, describes the streets of six routes in words: from, to, side, and a class of sidewalk width. `SECTIONS` in the script is that text, read by hand, with the page of each row.

The plan has no coordinates. A section is placed where OpenStreetMap has the street between the two cross streets. A cross street may end up to 50 m away, because junctions and double carriageways leave gaps. The result has the same shape as the route maps of the plan (PDF pages 16, 39, 46, 60 and 65).

- `survey_sidewalk_*_class_m` is `none`, `<1.5`, `1.5-2.05` or `>2.05`, for the whole sidewalk. "Over 2.2 m" is in `>2.05`. The plan says for many of these streets that obstacles leave less than 1.5 m to walk.
- Left and right come from the side that the text names: north, south, east or west.
- The plan mostly picked sidewalks over 1.5 m, so the shares here do not describe the city.

## Left out

| Street | What the text says |
|---|---|
| Exochon | "over 1.5 m", with no upper end |
| Maroulis, Exochon to Polemi; N. Foka, Aristotelous to Akropoleos; Olympiou, Kissavou to Trikoupi | "adequate" or "large" |
| E. Andronikou | 1.4 to 2.5 m |
| Pargas, south side | 1.5 m or less |
| M. Alexandrou | mostly no sidewalk, elsewhere 1.5 m at most |
| Agias Sofias | about 1.5 m |
| Strymonos, Makedonomachon to Galdemi, west side | none, except in the southern part |
| A. Gkeniou | the width given is that of the passage |
| Venizelou, stadium to Polytechneiou; Kerasountos, west side and Dorylaiou to Papandreou; Dytikis Thrakis | ends not clear enough to place |

## Missing

Road width, clear passage, the city plan, crossings, ramps and routes. The plan also describes crossings, ramps, surfaces and other settlements, which are not used here.

## Terms

The municipality's [terms of use](https://www.serres.gr/oroi-chrisis/) allow personal use. Copying, changing and derived works need its written consent. The widths are published here with credit to the municipality, and stay out of the common tables of the open dataset. Street lines and names: OpenStreetMap contributors, ODbL.
