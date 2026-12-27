# Road or sidewalk

`scripts/build_space.py` writes [`/space`](https://sidewalk-map.q2wz0v.workers.dev/space) with every build: how much of the street's width is sidewalk and how much is road. The rules are at the start of the script.

- A street counts only where the road and both sidewalks have exact widths from the same kind of source. A town whose sidewalks are given in ranges has no figure, because there only "no sidewalk" is exact, and the share would always be 0%.
- It is not a ranking. A survey, main streets only and distances on a drawing are not alike, so towns are listed by name under the way they were measured.
- A new town is on the page by itself, with a figure from 10 km. `"space": {"note": ...}` in `data/towns/<town>.json` holds what a reader must know about its figure, as in Larissa.

## Room for proper sidewalks

The first part of the page says on how much of the measured streets sidewalks of 2.05 m would fit on both sides in today's width. `scripts/room.py` counts it, with the rules of the picture "See it with proper sidewalks", and [`/space#room`](https://sidewalk-map.q2wz0v.workers.dev/space#room) is the link to quote.

- Here ranges count too, at their worst for the road, so Athens is in it.
- It is about total width only. The page says what it leaves out: parking, traffic, trees and the streets that nobody measured. Never quote it without the share of streets that it covers.
