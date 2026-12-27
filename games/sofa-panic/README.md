# Sofa Panic

A first version to try out. It is not part of the site, and the build does not publish it.

Two friends carry a sofa, with grandpa on it, through real streets of Athens. One player with a computer partner, or two on one keyboard.

| | Player 1 | Player 2 |
| --- | --- | --- |
| Walk | W A S D | arrow keys |
| Lift your end (hold) | Space | Enter |

R frees a stuck sofa, Esc pauses, M turns the sound off. A player who is alone can use either set of keys.

To run it: `python -m http.server` in this folder, then open the address it prints. Opening `index.html` as a file does not work, because browsers do not load modules from files.

## What is real

`bake_levels.py` cuts the three levels in `routes.json` out of `data/athens.geojson`: where the streets run, their names, the surveyed road widths and which streets are pedestrian. The game shows the surveyed figures of the stretch under the sofa and links to it on the map.

The survey gives sidewalks only as classes. To draw one, the game uses 0.7 m for "under 1 m", 1.4 m for "1 to 2 m" and 2.2 m for "over 2 m", and draws none where the survey has no reading. Those figures are for the picture only and are never shown as data. The houses, the shops and everything on the street are invented.

## Files

- `js/main.js`: the loop, the carriers, Makis (the computer partner), the camera, the screens
- `js/sofa.js`: the sofa, its springs and the parts that fall off
- `js/props.js`: everything that can be hit, and `long`, `needs` and the methods that place each thing
- `js/street.js`: ground, houses and walls from the baked data
- `js/people.js`, `js/build.js`, `js/sound.js`, `js/text.js`: figures, shapes, sound made in code, texts in English and Greek
- `vendor/`: three.js 0.180.0 and cannon-es 0.20.0, both MIT
