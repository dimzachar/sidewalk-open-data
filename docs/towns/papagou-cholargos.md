# Papagou-Cholargos

Planned street widths only, made and shown as [towns with planned widths only](../planned-widths.md) says.

- City blocks: [`papxol_vec:v_sx_ot_revision_fek_active`](https://data.europa.eu/data/datasets/gis-papagou-cholargou-wms-papxol_vec-v_sx_ot_revision_fek_active), 829 in all. The server timed out from 26 to 30 December 2026 and answered on the 31st.
- A planned width was clear for 69 of 105 km.
- **172 blocks that left the plan with ΦΕΚ 321/Δ/1979 are not used.** The municipality keeps them in a layer of their own, `v_sx_ot_revision_fek_katapesei`.
- **83 of the 829 left the plan with the same decree and are in it again**, says the field `katapesei` ("Εντός Σχεδίου - Είχαν καταπέσει…"). They are used. Their field `titlos` lists every decree that ever touched them, also that annulled one, so `KINDS` in the script leaves the titles out when it looks for plans that were annulled.
- 15 blocks are only proposed ("Πρόταση" in `type_ot`) and 4 more are not established ("μη θεσμοθετημένη"). Streets beside them are blank. 35 traffic islands are left out: a street goes on past an island.
- The layer draws strips of green as blocks, most of them in Papagou between a street and the buildings. Beside a strip under 8 m wide it is not clear what the whole street is, so the street is blank (`STRIPS` in the script). This took out 9.8 km.
- Mesogeion Avenue and the other edges of the municipality are blank, because the blocks on their far side belong to other municipalities.
- The server has 146 layers. None is named as the width of a road or a sidewalk. Two hold the proposals of the accessibility plan: the one by street is under [Proposed works](#proposed-works).

## Proposed works

"Street works that the town's plan proposes", under "More" (`site/features/street-works.js`), draws the layer [`papxol_vec:sap_desirelines`](https://data.europa.eu/data/datasets/gis-papagou-cholargou-wms-papxol_vec-sap_desirelines) ("ΣΑΠ - Προτεινόμενες Γραμμικές Παρεμβάσεις"), saved on 31 December 2026: 38 parts of streets, 17.9 km. `scripts/read_papagou_works.py` reads it into `data/works/papagou-cholargos.json`.

- They are proposals. No source found says what was carried out, so nothing here says "built" or "not built". The layer has no date for the works: its fields `type` and `year` are not explained, and are left out.
- The lines lie where the layer has them, one for a street and not for each side. The street under each was found by place, and every one agrees with the name that the layer gives.
- A line with several works has one colour, the first of: wider sidewalk, renewed sidewalk, obstacles or trees out of the way, pedestrian street, only ramps or a guide path. Its row names all of them.
- The plan's works at 39 schools, squares and public buildings (`sap_desirepoints`) are not shown.
- They are in no letter, council question or file of the open dataset.

## Terms

Papagou-Cholargos planned widths: the municipality's city blocks, linked above, which the national catalogue lists under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: distances between the blocks were measured and joined to OpenStreetMap streets.

Proposed works: Municipality of Papagou-Cholargos, accessibility plan, the layer linked above, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed here: the descriptions are shortened and translated.
