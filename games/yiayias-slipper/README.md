# Yiayia's Slipper

A 3D browser game to try out. It is not part of the map site: the build does not read this folder, so nothing here goes online.

One giant yiayia with a slipper chases everybody who is sneaking home at 5 am. Play as a runner or as Yiayia, against the computer. The town is made up and changes every night.

To play from a copy of the repository, open `index.html` in a browser. No build and no server are needed.

| | Runner | Yiayia |
|---|---|---|
| Move | WASD or arrows, mouse to look | A / D around the town |
| Act | Space dives, F shouts "I'm not hungry!" | Click throws the slipper, right click or Space the bucket |

P pauses, M turns the sound off. On a phone there are buttons on the screen.

- `game.js`: the rules, the camera, and the computer's side for both roles
- `city.js`: the town, ways through it, and where a slipper fits
- `people.js`: Yiayia, the runners, the slipper
- `sound.js`: all sounds and the tune, made in the browser
- `words.js`: every text, in Greek and English
- `vendor/`: three.js 0.160.1 (MIT) and the Commissioner font (OFL)
