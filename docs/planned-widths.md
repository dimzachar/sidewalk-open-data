# Towns with planned widths only

For these towns no width of a road or a sidewalk as it is today is used. They have the width of the whole street in the city plan, made and shown the same way as [Heraklion](towns/heraklion.md)'s. `python scripts/build_city_plan.py <town> <cache_dir> data` writes both files of a town. What is special about a town is on its own page in [`towns/`](towns).

A new town of this kind needs a line in `TOWNS` in that script and [its own files](../README.md#adding-a-town), with `"about": "planned"` under `map` and a text `note.<town>`. Run `python scripts/fetch_town_places.py <town>` too, so that the search finds its schools and health services.

A town whose municipality publishes no city blocks can use those of the [national planning map](national-planning-map.md): add it to `NATIONAL` too.

A block whose plan was annulled does not count: `NO_PLAN` in the script holds the words it looks for. A block that was approved again counts.

Where OpenStreetMap has no name for a street and the municipality's own map has one, `python scripts/add_town_names.py <town> <cache_dir> data` fills it in. Run it again each time the town is built. The start of that script says which towns it knows and when a name counts.
