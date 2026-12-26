# Road or sidewalk

`scripts/build_space.py` writes [`/space`](https://sidewalk-map.q2wz0v.workers.dev/space) with every build: how much of the street's width is sidewalk and how much is road. The rules are at the start of the script.

- A street counts only where the road and both sidewalks have exact widths from the same kind of source. A town whose sidewalks are given in ranges has no figure, because there only "no sidewalk" is exact, and the share would always be 0%.
- It is not a ranking. A survey, main streets only and distances on a drawing are not alike, so towns are listed by name under the way they were measured.
- A new town is on the page by itself, with a figure from 10 km. `"space": {"note": ...}` in `data/towns/<town>.json` holds what a reader must know about its figure, as in Larissa.

