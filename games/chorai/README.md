# Χωράει; (Does it fit?)

A knockout game about real sidewalks, to try out. It is not part of the site, and nothing else in the repository uses it.

A street is named, and something hangs from a crane: a fridge, a taxi, a wheelchair. Does it fit on the sidewalk? You run to YES or NO before the time is up, and the floor opens under everybody who is wrong. The last one standing wins. Who has fallen comes back as a pigeon. After each answer the street opens on the sidewalk map, where the button to write to the municipality is.

## Try it

```sh
python3 -m http.server -d games/chorai/public 8000      # then open http://localhost:8000
```

Arrows or WASD to run, space to push. On a phone, drag to run. It is played against computer players.

## The answers

`python3 games/chorai/bake_streets.py` makes `public/streets.json` from the data of this repository: streets with at least 200 m of sidewalk read in a survey or a map outline of today. Planned, estimated and OpenStreetMap widths are left out, and so are the towns whose terms keep them out of the common download.

- A street is asked about only when 75% of the metres read give the same answer, and never when a width is within 5 cm of what is needed.
- A width given as a class, such as "1 to 2 m", is shown as that class. The part between its ends is striped on the stage.
- The game never says that a street has a free passage. It asks about the width of the whole sidewalk, and says so under "About the data".

## The things that have to fit

| Thing | Width | Where the figure comes from |
|---|---|---|
| One person | 0.70 m | UK Inclusive Mobility, 2.2, as in "See it to scale" on the site |
| Wheelchair | 0.90 m | UN, Accessibility for the Disabled, 3.6 |
| Wheelchair and somebody beside it | 1.50 m | National Disability Authority, Ireland, booklet 1 |
| Taxi | 1.80 m | An average new car, Transport & Environment |
| Fridge, bathtub, single bed, double bed, ping-pong table, piano, lying basketball player, loaded donkey | 0.60, 0.70, 0.90, 1.60, 1.53, 1.50, 2.10, 1.20 m | Chosen for the game as usual sizes. The size is always shown with the question |

## The files

`engine.js` holds the rules of a room and knows no screen and no network, so the same file could run on a server for games with friends. `questions.js` picks the questions, `stage.js` is the stage, `items.js` the things, `people.js` the players, `main.js` the screen and the controls, `text.js` every text in Greek and English. three.js 0.180.0 is in `vendor/` with its licence. The font comes from Google Fonts; before the game goes on the site it has to be a file of its own.
