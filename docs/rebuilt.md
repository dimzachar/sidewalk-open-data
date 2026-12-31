# Streets rebuilt after their widths were recorded

The widths on the map are from the day of a survey or a plan. Where a street's sidewalks were rebuilt later, they may be wrong today. `data/rebuilt/<town>.json` holds the streets where a dated source says that the works are finished.

```json
{"works": [{"street": "Αντωνίου", "from": "Μιχαήλ Κακαρά", "to": "Μητροπόλεως", "part": false, "done": "2024-04", "url": "https://…", "source": {"en": "…", "el": "…"}, "ids": ["chk-32131158-0"]}]}
```

- `done` is the month of the source that says so, or the month it names. The works ended by then, perhaps earlier.
- `part` is `true` where the source names the street and not the part. All its stretches then carry the note, because nobody can say which widths still hold.
- `source` is how the card names the source. A news report is called one.
- `done` must be after the recording: the day of the survey, or that of publication where the survey has no date. Larissa and Thessaloniki have no date, so nothing can be said there.
- A tender, a contract, "in progress" and "will be ready by" are not enough.
- **No width is ever changed here.** New widths, such as those in the drawings of the works, are a new source and need a yes first.

## Looked at on 2026-12-31 and left out

No dated source says that these are finished, or the place is not on the map:

- Athens: Sofokleous, Dikaiarchou, Kalvou, Degleri, Panga and Agias Eirinis were in progress in March 2024.
- Chalandri: Agiou Georgiou starts soon (16 December 2026). Eptanisou was handed over in December 2025, but the notice speaks of a new path and square and not of the street's sidewalks.
- Chania: Deligiannaki was called restored in September 2023 and "being finished" in February 2024. Kydonias is in works.
- Elefsina, the streets of the centre: in progress in September 2024.
- Florina, the road along the river: finished, but its stretches could not be told apart on the map.
- Lamia, Leonidou: in works in December 2026.
- Piraeus, Tsamadou from Ethnikis Antistaseos to Dimitriou Gounari: finished by September 2026, but the map has only the part beyond Iroon Polytechneiou.
- Larissa, Georgiadou: finished in July 2026, but the town's widths have no date.
- Pavlos Melas and Kalamaria: their sites do not let programs read them.
