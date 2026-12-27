# The parade

A first version to try out. It is not part of the site, and the build does not publish it.

You lead a line of people through real streets of Athens for two minutes. On a sidewalk over 2 m or a pedestrian street many people join. On one under 1 m they are squeezed off, and any other line that passes picks them up. Walking into somebody's line takes a few people out of it. The longest line at the end wins, and the game draws a picture of your longest line with the street that squeezed off the most.

Arrow keys, W A S D or a swipe point where to go: back turns round, across the street changes sidewalk, and the next corner follows. The white arrows show the way that comes next.

To run it: `python -m http.server` in this folder, then open the address it prints. Two tabs of one browser that choose the same neighbourhood play together.

## What is real

`bake_maps.py` cuts three neighbourhoods out of `data/athens.geojson`: where the streets run, their names, the surveyed road widths, the pedestrian streets and the class of the sidewalk on each side. Dead ends and steps are left out.

The survey gives classes, not figures: none, under 1 m, 1 to 2 m, over 2 m. The game shows the class and nothing finer. To draw one it uses the figures in `DRAWN`, which are for the picture only. A side that was not read is grey and does nothing. How many people join or drop off is a rule of the game, not a measurement. The people, the houses, the trees and the cars are invented.

## Playing with others

Each page moves its own line and answers for the people squeezed out of it. The page with the first id also moves the computer's lines, which fill a round up to six, and another page takes over when it leaves. `js/net.js` is the only file that knows how messages travel: the live room of a claude.ai page, or two tabs of one browser. A server would need one more function there. Everything another page sends is checked before use and shown as text only.

## Files

- `js/world.js`: the network of sidewalks, corners, and who waits where
- `js/line.js`: a line, steering, squeezing, and how the computer chooses
- `js/round.js`: one round with everybody in it
- `js/scene.js`, `js/people.js`: the 3D picture
- `js/card.js`: the picture to share
- `js/sound.js`: the band, made in code. `js/text.js`: Greek and English. `js/main.js`: screens and controls
- `vendor/`: three.js 0.180.0, MIT
