# Ask for streets by a plain web address

For apps and sites that want a few streets and not a whole file. Free, read-only, without a key, and open to scripts on other sites. The answers are JSON, from the same published files as the [open dataset](../README.md#one-open-dataset) and the [MCP server](mcp.md).

## Streets near a point

```
https://sidewalk-map.q2wz0v.workers.dev/api/v1/near?lat=37.9868&lon=23.7343&narrower_than_m=1.5
```

| Parameter | Meaning |
|---|---|
| `lat`, `lon` | The point, WGS 84. Required |
| `radius_m` | 10 to 225, and 150 when left out. For a larger area use the files |
| `narrower_than_m` | Only stretches with a sidewalk that is certainly narrower, or absent. Sidewalks of today only, never planned ones |
| `sidewalk` | `missing`: only stretches where a source recorded that a side has no sidewalk |
| `language` | `en` or `el`, for the words in `where` on a street without a name |
| `limit`, `offset` | At most 100 stretches in an answer, 30 when left out. To read on, pass `next_offset` as `offset` |

`stretches` come nearest first, each with its `line` as `[lon, lat]` points, `distance_m`, `widths` and `sidewalks`, a word for both sides together. `metres_of_street_in_the_area` counts the whole area, not only what is listed. Where there is no street, `nearest_mapped_street` says how far the next one is.

## The narrowest streets of a town

```
https://sidewalk-map.q2wz0v.workers.dev/api/v1/narrowest?town=chania
```

| Parameter | Meaning |
|---|---|
| `town` | Its key in [`/data/v1/index.json`](https://sidewalk-map.q2wz0v.workers.dev/data/v1/index.json), or its whole name in Greek or English. Required |
| `part` | `sidewalk` (when left out), `road`, or `street` for the whole width between the building lines |
| `kind` | `surveyed`, `study`, `outline`, `city_plan` or `proposal`. The last two are planned widths and only come when asked for |
| `limit`, `offset` | At most 50 streets in an answer, 15 when left out |

`list` says which kind of width the answer is of, and `other_lists` what else there is. Many towns have classes only, so many streets share a `place`. An empty `streets` with a `note` means that the town has no such widths. It says nothing about its streets.

## An example

```js
const url = new URL("https://sidewalk-map.q2wz0v.workers.dev/api/v1/near");
url.search = new URLSearchParams({ lat: 37.9868, lon: 23.7343, narrower_than_m: 1.5 });
const { stretches, conditions } = await (await fetch(url)).json();
for (const { street_name, where, distance_m } of stretches) console.log(street_name ?? where, distance_m);
for (const { credit, terms } of conditions) console.log(credit.en, terms); // show these to your readers
```

## Before you show an answer

- `conditions` has the credit and terms of each town in the answer. Show them. `commercial_use` `no` means non-commercial use only. `covers` says which streets the widths are of, so a share is never of the whole town.
- `none` means that a source recorded that there is no sidewalk. `unknown` means that no source says.
- A width is often a range: `min_m` and `max_m`, and `null` is an open end.
- `state` `planned` is a plan, and `kind` `estimated` is an estimate. Neither is the street today.
- No source measures the clear passage, so nothing here says that a street is accessible.
- The other fields are explained in [Reading an answer](mcp.md#reading-an-answer).

## Errors and limits

Every error is JSON with `error` in words.

| Status | Why |
|---|---|
| 400 | A parameter is missing, misspelt or out of range (`problems`), or the name fits several towns (`towns`) |
| 404 | No such address, or no data for that town: `not_on_the_map` says why, `did_you_mean` has the nearest names, which are guesses |
| 429 | More than 120 questions in a minute from one connection, counted together with those to the MCP server. Wait for `Retry-After` |

All visitors share the 100,000 requests a day of a free Cloudflare account. When they are used up, these addresses answer with an error until midnight UTC, while the [files under `/data/v1/`](https://sidewalk-map.q2wz0v.workers.dev/data) keep working. So keep an answer for a while (an hour is allowed by its headers), and for a server, a whole town or many users, use the files.

Addresses under `/api/v1/` keep their parameters, their fields and the meaning of each word. New fields can appear. Any other change gets a new address. There is no promise that it is always online.
