# The national planning map

The Technical Chamber of Greece draws the city plans of the whole country from the Government Gazette. Its public map is at <https://sdigmap.tee.gov.gr/sdmquery/public/>. The [map service](https://sdigmap.tee.gov.gr/mapping/rest/services/UDM/UDM_SERVICE_POLEODOMIKI_PLIROFORIA/MapServer) answers without a login.

- **Layer 6, «Οικοδομικά Τετράγωνα», has the city blocks**: 339,416 in 296 municipalities on 2026-12-27. Layer 19 is something else, zones with building conditions. An earlier search counted that one and found too little.
- Each block names the decree it comes from (`FEK`), its number (`OT_NUM`) and its municipality (`KALL_DHM_NAME`). Blocks hardly ever overlap, so each place shows one plan.
- No reuse terms are stated, neither on the map nor in the service.

`scripts/build_city_plan.py` measures the planned width of whole streets between these blocks, for the towns in its `NATIONAL`. It asks for all blocks in the town's area, because a street on the boundary lies between two municipalities, and keeps the streets beside the town's own. Strips without a number that are narrower than 8 m are traffic islands, so they are left out.

## How exact it is

The same streets were measured from this map and from the layer that the municipality itself publishes, in three towns:

| Town | Streets with both | Middle difference | Within 1 m |
|---|---|---|---|
| Kalamata | 144 km | 0.0 m | 99% |
| Ilion | 97 km | 0.3 m | 90% |
| Maroussi | 132 km | 1.0 m | 52% |

So a width can be off by about a metre, and more in places. In Maroussi it is not known which of the two layers is right.

## Annulled plans are not marked

In Ilion the plan of ΦΕΚ 216/Δ/1968 was annulled by the Council of State, as the municipality's layer says. Its 467 blocks are in the national map like any other. In Kalamata the same holds for Paralia Vergas. Nothing in the national map tells such blocks apart, so before adding a town, search for annulled plans, and prefer the municipality's own layer where there is one.
