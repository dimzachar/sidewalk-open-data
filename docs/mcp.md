# Ask the street and sidewalk widths from Claude, or from your own program

The map's data can be read through the [Model Context Protocol](https://modelcontextprotocol.io) (MCP), at

```
https://sidewalk-map.q2wz0v.workers.dev/mcp
```

It is free, read-only and needs no account. It answers from the same published files as the [open dataset](../README.md), and it cannot reach the messages that visitors of the map send.

## In Claude

**Claude on the web, desktop or phone.** On the [connectors page](https://claude.ai/customize/connectors), choose *Add*, then *Add custom connector*, paste the address above and choose *No sign-in* if you are asked. In a Team or Enterprise organisation an owner adds it first, under *Organization settings > Connectors*. In a chat, switch it on under *+ > Connectors*. Then ask, for example:

> Which streets within 200 m of the school at 37.9868, 23.7343 in Athens have no sidewalk, or one under a metre?

Or, about streets that need work:

> Ποιοι είναι οι χειρότεροι δρόμοι για περπάτημα στα Χανιά;

> Which streets around the 66ο Γυμνάσιο in Athens have no good sidewalk, and how do I write to the municipality?

**Claude Code.**

```
claude mcp add --transport http sidewalks https://sidewalk-map.q2wz0v.workers.dev/mcp
```

## The tools

| Tool | What it answers |
|---|---|
| `list_towns` | Which towns there are, and which parts of the street each has widths of, today or planned. With `town`, the lengths, kinds of width, area, credit and terms of that one. With `details` `true`, those of all towns, which was the only answer until 28 December 2026 |
| `streets_in_area` | Stretches within 225 m of a point, nearest first, and the street length by kind of sidewalk. Can list only those without a sidewalk, with one narrower than you say, or with something in the way, a guide path or a sidewalk in poor condition |
| `ramps_and_crossings` | Places to cross, ramps, steps, kerbs and guide paths within 225 m of a point, nearest first, with totals. With `lacking`, only crossings without a ramp at one end or both and ramps that the source calls poor or not adequate. Only Athens, Chania, Corinth, Agios Nikolaos and Elounda have any |
| `find_street` | One street by its name in Greek or in Latin letters: Ερμού, Ermou, Ελ. Βενιζέλου or Venizelou. When several fit it lists them, and for a name with a slip it offers the nearest ones |
| `narrowest_streets` | The narrowest streets of one town, by sidewalk, road or whole street, in the town's own width classes |
| `worst_streets` | The ten worst streets of one town to walk, as on `/worst/<town>`, with links to the map and to a ready letter |
| `bad_streets_near_place` | The streets within 150 m of one school, health service or bus stop without a good side, as on its own page, with the link to the ready letter |
| `find_places` | Museums, stations, harbours, town halls, sights, squares, neighbourhoods, schools, health services and more by name, in every town, with their coordinates for `streets_in_area` and the distance to the nearest mapped street. With `town` or `kind` and no name, a list. Bus stops only of Agios Nikolaos and Elounda |
| `street_model` | Street lines in metres with road, left and right sidewalk widths, for games and 3D models. At most 450 by 450 m at a time |

A town can be given by its key or by its whole name in English or Greek: `chania`, Chania, Hania, Χανιά or Δήμος Χανίων.

A town or island that has no data here, such as Aegina, is answered with `on_the_map` `false`, the reason (`why`) and the page that explains it. When another town of the same municipality has data, `town_of_the_same_municipality_with_data` names it. That there is no data is not a finding about the streets.

## A street by name

`find_street` follows the rules of the site's search box. Accents, "street" and "avenue" do not matter, a first name can be cut short or left out, and a house number is left out (`left_out`).

- When several streets fit and none has just that name, the answer is a list (`names`, and `names_in_latin_letters` in the same order). Ask again with one of them.
- When one street has just that name and others fit too, the answer is about that one, and `other_streets_that_fit` names the others.
- When no street fits, `did_you_mean` has the nearest names. They are guesses: ask before you take one for the answer.
- `also_called` is a second name of the street, when that is the one that was asked for.

## Around a place

> How are the sidewalks around the Acropolis Museum?

`find_places` finds what the search box of the site finds, in Greek, in Latin letters or in English, also by what a place is: Μουσείο Ακρόπολης, metro Keramikos, λιμάνι Ραφήνας. The names come from OpenStreetMap, and the list may lack some.

For a name with a slip, such as Acropolis Musuem, `places` is empty and `did_you_mean` has the nearest places and towns (`places_as_near` says how many places are as near). They are guesses: ask before you take one for the answer. A town with a slip in its name gets the same from every tool. Of two towns that sound the same, as Πύλη and Πυλί on Kos, the one that is spelt as it was typed comes first.

- `nearest_mapped_street_m` is how far the nearest mapped street is from the point given for the place, in a straight line. From 50 m on, say it with the answer. For a neighbourhood the point is where its name stands on the map.
- Where that is more than 225 m, as at the Karaiskakis stadium, `streets_in_area` finds nothing around the place, and `nearest_mapped_street_at` is the point to ask around.
- `streets_in_area` around a point without streets says how far the nearest one is (`nearest_mapped_street`), up to 3 km. Beyond that it names the nearest town with data and about how many kilometres away its area begins.

## Reading an answer

- `none` means that a source recorded that there is no sidewalk. `unknown` means that no source says. They are not the same.
- Many widths are ranges. In Athens a sidewalk is under 1 m, 1 to 2 m, or over 2 m. A blank end (`null`) is open.
- `state` `planned` is a plan, and `kind` `estimated` is an estimate. Neither is the street today.
- `only_on_the_map`, in the `conditions` of a town, names what the map shows and this server and the dataset leave out, because it was cleared for the map only. The condition of the sidewalks in Dafni-Ymittos is one. An answer without it does not mean that nobody recorded it.
- `where` stands on a stretch without a name, in the words of the map: "Unnamed street between A and B", "off A" or "near A". Several stretches of one such street have the same words. One stretch in six has no name on the map. A street that it only meets is not its name. `language` `el` gives the words in Greek. A ramp or crossing beside such a street has them too. In Lamia, where the terms keep the names apart from the widths, `street_name` is joined in the answer.
- `lies_in` on a stretch names the municipality that it really lies in. It stands only where that is the one next door to the town in whose file it is: 722 stretches in 19 towns. Speak of that municipality for such a street. `list_towns` with a town and `narrowest_streets` leave these stretches out, as the site does, and `in_the_next_municipality` says how many there are and where. `streets_in_area` counts them, because its totals are of the area.
- No source measures the clear passage. Nothing here says that a street is accessible.
- `marks` is what a source recorded on a sidewalk beside its width, for each side. In Athens (2022): what is in the way, the guide path for blind people and the condition. In Chania (2019): what is in the way, and the vehicles parked illegally on the sidewalk. In Irakleio, Attica (December 2019): the condition. In Orestiada (survey for a plan of 2023, day not stated): the condition of the paving, the ramps, the guide path and whether street furniture gets in the way. In Corinth (2024): the guide path, where the drawing has one.
  - `in_the_way` in Athens means at one point or more of that side of the block. Nobody recorded where. `none` means that every kind was looked for and none was marked.
  - In Chania `places` gives each one as `[kind, metre]` or `[kind, from, to]`, in metres from the first point of the line (`line_starts`).
  - In Irakleio `condition` is the plan's own rating: `good`, `worn` or `good_with_obstacles`. It does not say how it was judged. The plan does not settle which sidewalk is on which side, so where the two differ in width the sides are called `narrower` and `wider`. The filter `marked` `poor condition` finds what is rated `poor` in Athens and Orestiada, and `worn` in Irakleio.
  - In Orestiada `ramps` is one word for a whole sidewalk between two cross streets: `none`, `not_to_standard`, `present` (the survey does not say whether they are to standard) or `to_standard`. Every stretch along that sidewalk repeats it, as `condition` and `guide_path` there: the survey has 160 sidewalks, so do not count stretches as sidewalks. `in_the_way` has only `street_furniture`, where the survey says that it gets in the way, not what it is: a side without it was not found free. It does not say where the ramps are, so `ramps_and_crossings` has none for the town. `guide_path` `present` means that the tiles are there, not along how much.
  - `parked_on_sidewalk` in Chania is a count of the whole side of a block, between summer and autumn 2019, without a day or hour. Every stretch along that side repeats it with the same `count_id`, so add up each once. `counted_here` in `about_marks` has the sum for the stretches of the answer. The filter `marked` `vehicles on the sidewalk` finds them.
  - Plans of mobility and accessibility rate the sidewalks each in its own way, so never add towns up. Words that end in `_by_damage_and_obstacles` rate damaged slabs and obstacles together, `paving_` the paving alone, and `_quality` (Chaidari, Pyli) is a rating that the plan does not explain. In Rafina `in_the_way` is a step for obstacles and slabs together. `few_or_no_obstacles` does not mean that the way is clear.
  - No source says what width is left. A side without marks is unknown, not free. `about_marks` says this with every answer that has marks: pass it on.
- `own_finding`, in `list_towns` with a town and in `worst_streets`, is what the municipality's own plan says about its sidewalks: `statement`, the `plan`, its `page` and date (`published`, and `published_from` says whether the plan prints it or only its file has it), the address, and `counts`, which sidewalks the figure is of. Cite the municipality for it, not this server. It can differ from the widths here, because it counts something else, and it does not compare towns. 14 towns have one. Lamia's plan has one too and is left out, because its terms allow non-commercial use only.
- `accessibility_plan`, in `list_towns`, is how far the municipality's accessibility plan (Σ.Α.Π.) is: `approved`, `drafted`, `consultation`, `preparation`, `funding`, `unconfirmed` or `nothing_found`. With `town` it has the sentence, the address, whether that is the municipality's own page or a news report (`source_kind`), whether the page itself could be read (`source_read`) and the day (`seen`). `nothing_found` is about the search: it never means that there is no plan, and a source without an approval does not mean that there was none.
- `sidewalks` of a stretch and the totals `metres_of_street_in_the_area` and `metres_in_this_part` name `steps` and `pedestrian street` apart, as `on_foot` does. A wheelchair or a pram cannot use steps. Neither kind counts as a street without a sidewalk.
- `ramps_and_crossings` has what a source drew, and no source drew them all. What is not there is unknown. A crossing with `setting` `level_or_pedestrian_street` needs no ramp by the survey of Athens. Athens is of 2022, the ramps and crossings of Chania are of 2019 (whether a crossing there has ramps is worked out from the ramps drawn within 6 m of its ends), the ramps and guide paths of Corinth are of May 2024 and say nothing of their condition, and for OpenStreetMap the date is the last edit.
- `conditions` gives the credit and terms of every town in the answer. **You have to pass them on**, and they differ. Chalandri, Dafni-Ymittos, Eleousa, Lamia, Larissa and Serres are for non-commercial use only (`commercial_use` `no`).
- `covers`, in `conditions` too, says which streets the widths of the town are of. A total or a share worked out from an answer is of those streets, not of the town. In Chalandri a street of the plan's map could be read only where both sides have the same class, so the streets with a wide and a narrow side are missing. In Orestiada and Serres a plan chose the streets, and the others are probably narrower.
- A stretch without `street_name` has no name in the data. In `bad_streets_near_place` such a street is `without a name`, and `where` says where it is, as on the map: between two streets, off one, near one or at a point.

## The narrowest streets

Ask, for example:

> Which streets of Lamia have the narrowest sidewalks?

- A list comes from one kind of source: a survey, a study, an outline from a map, or a plan. They are never mixed. Plans come only when `kind` asks for them (`city_plan` or `proposal`), and the answer says that they are not the streets of today. Estimates and OpenStreetMap are not ranked.
- `typical` is the width that places the street: half of the metres read are as narrow or narrower. For a sidewalk, both sides count. `narrowest` is the smallest figure anywhere on the street, so it can be a single short piece.
- Many streets have the same `place`, because many towns publish classes only. In Athens more than 1,500 streets are typically in the class under 1 m, and nothing says which of them is the narrowest. The one with more metres in that class comes first.
- A missing sidewalk has no width, so it is not ranked. `missing_m` counts its metres, and `unread_m` those about which the source says nothing.
- Places of different towns cannot be compared, because their classes and methods differ.
- Left out: pedestrian streets and steps, streets without a name and those with under 100 m read. Streets of the same name in one town count as one. A list has 200 streets at most.

## The worst streets, and those around a school

`worst_streets` and `bad_streets_near_place` say what the pages [`/worst/<town>`](https://sidewalk-map.q2wz0v.workers.dev/worst/athens), `/school`, `/hospital` and `/stop` say. They read the figures of those pages and count nothing again.

- Both count metres of street where **neither side** has a wide enough sidewalk: 1.5 m, or 1 m where the town's own classes have no limit at 1.5 m, as in Athens. A width is that of the whole sidewalk, not of the clear passage. `limits` says this with every answer: pass it on.
- Only recorded widths of today count. Planned and estimated widths never do. For a town that has only planned widths, or only road widths as Lemnos, both tools say that nothing records its sidewalks.
- What they do not have is not known to be good. `not_known_well_enough` counts the metres nearby that no source tells enough about.
- `of_them_without_any_sidewalk` is left out where the source does not say where a sidewalk is missing.
- `worst_streets` has the towns whose sidewalks were surveyed and that have ten such streets of 100 m. For any other town it names those that have a list.
- `for_the_council`, in `worst_streets` for every town and in `list_towns` with a town, links to the town's report. There are a question that a councillor can hand in to the municipal council and a letter with which a resident proposes it, both in Greek and ready to copy. In Athens each district has a proposal for its own council. Nothing is sent, and a council does not have to discuss a resident's proposal.
- `bad_streets_near_place` finds a place by its name in Greek or in Latin letters, or by a part of it: 66ο Γυμνάσιο, 66 Γυμνάσιο and Gymnasio 66 are the same. If several fit, it lists them, each with an `id` to ask again with. Without a name it lists the places of the town. Of bus stops it has only those where both sides at the stop itself are narrow or missing.
- `language` `el` gives the texts and links in Greek.
- The server only reads. It does not press "I can't pass here" and sends no letter. `ready_letter` and `page_with_the_ready_letter` open a letter that the person changes and sends.

## Building streets: one block in Athens

This asks for the streets beside Exarcheia square, such as Στουρνάρη, Σολωμού and Ανδρέα Μεταξά:

```js
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client"; // npm install @modelcontextprotocol/client

const client = new Client({ name: "my-game", version: "1.0.0" });
await client.connect(new StreamableHTTPClientTransport(new URL("https://sidewalk-map.q2wz0v.workers.dev/mcp")));
const result = await client.callTool({
	name: "street_model",
	arguments: { south: 37.9855, west: 23.7325, north: 37.988, east: 23.736, origin_lat: 37.9755, origin_lon: 23.7348 },
});
const block = JSON.parse(result.content[0].text);
```

One of its stretches, shortened:

```json
{
	"id": "ath-1316", "town": "athens", "street_name": "Ανδρέα Μεταξά", "road_class": "one_lane", "line": [[-28.47, -1188.43], [12.83, -1124.5]],
	"recorded": {
		"road": "known", "sidewalk_left": "known", "sidewalk_right": "known", "planned": "unknown",
		"widths": [
			{"part": "road", "state": "existing", "kind": "surveyed", "figure": "single", "min_m": 7, "max_m": 7, "date": "2022", "source": "athens-survey"},
			{"part": "sidewalk", "side": "left", "state": "existing", "kind": "surveyed", "figure": "class", "min_m": 1, "max_m": 2, "date": "2022", "source": "athens-survey"},
			{"part": "sidewalk", "side": "right", "state": "existing", "kind": "surveyed", "figure": "class", "min_m": null, "max_m": 1, "date": "2022", "source": "athens-survey"}
		],
		"marks": {"left": {"in_the_way": ["broken_paving", "level_differences", "private_objects"], "guide_path": "none", "condition": "poor"}, "right": {"in_the_way": ["poles", "broken_paving", "private_objects"], "guide_path": "none", "condition": "poor"}}
	},
	"suggested": {"road_m": 7, "sidewalk_left_m": 1.5, "sidewalk_right_m": 0.5, "because": {"road": "one figure", "sidewalk_left": "middle of range", "sidewalk_right": "open range"}}
}
```

- `line` is the middle of the street in metres from your origin: x runs east, z runs south, y is up, as in three.js. For a program in which z runs north, change its sign. Here the origin is Syntagma square. Give the same origin with every box, and the pieces fit together.
- For a step (dx, dz) along the line, left is towards (dz, -dx). So the left kerb is `road_m / 2` that way, and the houses begin `sidewalk_left_m` further.
- `recorded` is the data. `suggested` is one width to draw, and `because` says where it comes from: `one figure`, `figure inside range`, `middle of range`, `open range` (half a metre beyond the known limit), `copied from other side`, `none recorded`, `on foot` or `no data`. **A suggestion is a choice made by this server, not a measurement.** Do not publish it as the width of a real street.
- Where nothing is known the suggestion is `null`. Decide yourself, for example from the space between the houses in your own map.
- Lines are never cut at the edge of a box, so boxes beside each other repeat some stretches. Keep each `id` once. If there is a `next_offset`, ask again with it as `offset`.
- The street lines come from the survey, not from OpenStreetMap. To put the widths on streets that you already have, match them by place and direction. Side matters: if your line runs the other way, swap left and right.

For a whole town, download the files of the dataset instead. They have the same stretches, in longitude and latitude, and no limit.

## Limits

- 120 requests a minute from one address, with one question in each. After that the answer is status 429 with `Retry-After: 60`.
- All visitors together share the 100,000 requests a day of a free Cloudflare account. When they are used up, the server answers with an error until midnight UTC. The map and the dataset files are served separately and keep working.
- There is no promise that it is always online. A game should build from a copy of the data, not ask while people play.

It follows the MCP specification of 2026-07-28 over Streamable HTTP, and still serves clients of the versions before it. Each answer is JSON in one text block. Found a wrong width? Report it on [the map](https://sidewalk-map.q2wz0v.workers.dev).
