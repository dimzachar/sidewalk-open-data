# Streets rebuilt after their widths were recorded

The widths on the map are from the day of a survey or a plan. Where a street's sidewalks were rebuilt later, they may be wrong today. `data/rebuilt/<town>.json` holds the streets where a dated source says that the works are finished.

```json
{"works": [{"street": "Αντωνίου", "from": "Μιχαήλ Κακαρά", "to": "Μητροπόλεως", "part": false, "done": "2024-04", "url": "https://…", "source": {"en": "…", "el": "…"}, "ids": ["chk-32131158-0"]}]}
```

- `done` is the month of the source that says so, or the month it names. The works ended by then, perhaps earlier.
- `part` is `true` where the source names the street and not the part. All its stretches then carry the note, because nobody can say which widths still hold.
- `named`, only where the notice that says "finished" does not name the street or its ends: the earlier page of the municipality that does. The card links to both.
- `source` is how the card names the source. A news report is called one.
- `done` must be after the recording: the day of the survey, or that of publication where the survey has no date. Larissa and Thessaloniki have no date, so nothing can be said there.
- A tender, a contract, "in progress" and "will be ready by" are not enough.
- The question for the municipal council names the newest of them (`works_done()` in `scripts/build_question.py`). It says that works on sidewalks of the street were finished, and not how much was built.
- **No width is ever changed here.** New widths, such as those in the drawings of the works, are a new source and need a yes first.

## What each place does with them

One rule: **what is said of one street** takes its sidewalks for unknown or says when they were rebuilt, and **a share of a whole town or neighbourhood** still counts the recorded widths and says so beside it. Without them the share of a town could rise because it rebuilt streets: Chalkida's 80% would become 83%.

- The card shows the recorded widths with the note. The map's colours, the downloads and `/data/v1/` keep them too, the downloads and the dataset with `rebuilt_by`.
- Left out: "Fix first", every list of problems, `/worst`, the narrowest streets, `/stops`, `/schools`, `/health`, all letters, "Wide sidewalk on both sides", "A wider sidewalk close by", "See it with proper sidewalks".
- Ramps and crossings recorded at such a street, also at the corner of another one, are from before too (`before_works()`): the map shows them, and no letter, list or route counts them.
- Unknown: "Wheelchair, pram", "How far in 10 minutes?", the walking routes and "Guide me while I walk" (which name the works in a line of their own, apart from "unknown", and make no detour around the street; where `part` is `true` and no sidewalk was recorded the stretch is plainly unknown, so that no detour leads there either), the way to a school on `/homes`, a street on `/duel`, "The whole street", the picture and the poster of the street, and the map of the printed report.
- Say so beside the figure (`Fit.since()` and `town_files.counted()`): the summary of the town, its report (under "How to read this", because the first page is full) and its question for the council, its grade and its place on `/compare`, the share around a neighbourhood. `/homes`, `/duel`, `/space` and `/athens-districts` say it in their notes, `/streets` in the row.
- The MCP server gives `rebuilt_by` with each stretch, and calls its sidewalks "rebuilt since the recording", never missing or narrow.
- The pictures of towns, neighbourhoods and grades give the recorded share with its date, and do not name the works.

## How some were read

- Chalandri, Evripidou, Kallisperi and Filippou Litsa: the notice of December 2026 says that 11,000 m² of the green route between six schools are finished and names no street. The notice of the start (November 2025) says that the works are on parts of these three and of Roumpesi, which has no widths here.
- Chalandri, Andrea Papandreou: the ends are those of the notice of February 2024.
- Chalandri, Iroon Polytechneiou: the works began on 25 October 2021 and were finished by October 2024. The widths of this part are of 2018, so they are from before. The part west of Ioannou Apostolopoulou was visited in 2023 and was not in the works.
- Lykovrysi, Agias Varvaras: the notice of December 2025 names only the central square, and that of November 2025 the street, without its ends. From Grigoriou Lampraki to Nikolaou Plastira is our reading: the part along the square.
- Chania, Chatzimichali Giannari, Skalidi, Peiraios and Monis Gonias: the agendas of the municipal committee of 8 December and 29 September 2025 have the approval of the protocol by which the municipality takes over the finished works. Such a protocol is drawn up after the works have ended, so it counts as "finished". An agenda that only sets up the committee for it, or extends a deadline, does not.
- Chania, the ends on these streets: the technical report of the tender (2021) says that the sidewalks are rebuilt on all of Giannari and Skalidi, on the 155 m of Peiraios that had no new ones yet, and at the junction of the Municipal Market. Its drawing A3 (https://www.chania.gr/files/55/44778/a3_shedio_prosbasimotitas_skalidi_25-2-2021_signed-1.pdf) shows the limits. The road was paved in two parts, in May 2023 and in March 2024, so the notice of March 2024 names only the second.
- Chania, Plateia Agoras: from Plastira to Giannari both sidewalks are in the drawing. East of Plastira only the first metres are, so those stretches (`cha-58`, `cha-59`) and Tzanakaki keep their widths.
- Chania, Peiraios: the rest of it, from Meletiou Piga to the sea, keeps its widths. Monis Gonias was rebuilt from Selinou to Kissamou, about 384 m in the technical report, and the widths cover the same 397 m. Skalidi has two names in the data.
- Chania, Plateia 1866: the municipality wrote on 28 July 2025 that the works on the square and around it had ended, and took them over in April 2026. The notice of December 2022 says that the streets around the square become level with it.
- Athens, Faidrou: the notice says 249 m² and not where.

## Looked at and left out

Searched on 2026-12-31 unless another day is given. No dated source says that these are finished, or the place is not on the map:

- Athens: Sofokleous, Dikaiarchou, Kalvou, Degleri, Panga and Agias Eirinis were in progress in March 2024.
- Chalandri: Agiou Georgiou starts soon (16 December 2026). Eptanisou was handed over in December 2025, but the notice speaks of a new path and square and not of the street's sidewalks.
- Chania, looked at again on 2027-01-01 in the full texts of 2,368 notices of the municipality:
  - Zymvrakakidon, Margouniou, Partheniou Kelaidi and Peridou, in the project of 30 city blocks: some of its streets are finished (Karaiskaki, Mylonogianni, Ypsilanton, Grigoriou E, none with widths here). No notice says so of these four, and on 28 December 2026 the committee had a last extension of the deadline on its agenda. The Sfakianaki of that project is Konstantinou, and ours is Ioannou.
  - Emmanouil Mountaki, from Tsontou Varda to Sotiriou Krokida: "being completed" in August 2024, and the crossings were still being built in April 2025.
  - Apokoronou, by the school of Koumpes: the works around the school were finished in summer 2024, in streets without widths here. Those on Apokoronou itself are called recent, without the part.
  - Deligiannaki: called restored in September 2023 and "being finished" in February 2024.
  - Kydonias, from Kissamou to Zymvrakakidon: the sidewalks were begun in November 2025 and the road was paved in June 2026, but nothing says that the sidewalks are finished.
- Elefsina, the streets of the centre: in progress in September 2024.
- Florina, the road along the river: finished, but its stretches could not be told apart on the map.
- Lamia, Leonidou: in works in December 2026.
- Piraeus, Tsamadou from Ethnikis Antistaseos to Dimitriou Gounari: finished by September 2026, but the map has only the part beyond Iroon Polytechneiou.
- Rafina, Napoleontos Soukatzidi: a notice of April 2026 names one new sidewalk "on Neapoleos and Soukatzidi". Where on its 706 m is unknown, and the known gaps of the street would leave the lists.
- Larissa, Georgiadou: finished in July 2026, but the town's widths have no date.
- Pavlos Melas and Kalamaria: their sites do not let programs read them.
