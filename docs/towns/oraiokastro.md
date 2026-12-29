# Oraiokastro

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says. The data covers the settlements of the Municipality of Oraiokastro, north of Thessaloniki, that have blocks with a named plan: Oraiokastro and Galini, Mesaio, Monolofos, Petroto, Nea Filadelfeia, the plan of 1992 at Melissochori and part of the industrial area of Sindos.

- City blocks: [`oraiokastro_vec:v_tsp_pol_ot`](https://data.europa.eu/data/datasets/gis-oraiokastro-wms-oraiokastro_vec-v_tsp_pol_ot), 1,448 in all. The server was down on 26 and 27 December 2026 and answered on the 29th.
- A planned width was clear for 68 of 129 km.
- **663 blocks name no plan and are not used** (`NUMBER` in the script). Of these, 659 come from drawings of the general plans of Ionia and Kallithea, not from the register of plans. The 418 of Ionia lie outside the municipality. The 241 of Kallithea include Neochorouda and Pentalofos. Streets beside them are blank.
- **Not every other block comes from a town plan decree.** For 250 blocks the layer names a land distribution (ΔΙΑΝΟΜΗ) as the source.
- The layer draws strips of green as blocks. Some lie in a street, so beside a strip under 8 m wide it is not clear what the whole street is, and the street is blank (`STRIPS` in the script). This took out 3.8 km.
- Only streets inside the municipality are kept, by its boundary in `oraiokastro_vec:adm_pol_oria_dimou_kai_omoroi_dimoi_kallikratis`.
- The server has 210 layers. None holds the width of a road or a sidewalk, a kerb, a ramp or an obstacle. Its road layers name only the class of a road.

## Terms

Oraiokastro planned widths: the municipality's city blocks, linked above, which the national catalogue lists under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The terms of use of the municipality's website, [oraiokastro.gr](https://oraiokastro.gr/oroi-chrisis/), do not allow changing or selling that site's content. They name only www.oraiokastro.gr, and nothing here is taken from it. Changed here: distances between the blocks were measured and joined to OpenStreetMap streets.
