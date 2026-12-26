# Working on this repository

Read `README.md` first: it explains the data, the sources and how changes go online.

## Data rules, enforced by `tests/test_data.py`

- Every width has a source that a reader can follow.
- Unknown stays blank. Never fill a gap with an assumption, a default or a zero.
- Surveyed, study, planned, outline, OpenStreetMap and estimated widths stay in separate columns. Planned and estimated widths never feed the "fix first" ranking.
- Nothing says a street meets the 1.50 m clear passage rule, because no source measures clear passage.

A new width column needs its own source test. Do not loosen a test to make a change pass.

## Changes

- Work on a branch and open a pull request. Merging to `master` puts the change online.
- Run the build and the tests from `README.md` before pushing. In a cloud session with a browser already installed, set `CHROMIUM_PATH=/opt/pw-browsers/chromium` instead of running `playwright install`.
- Do not edit `_site/`. Change `site/`, `data/` or `scripts/`.
- `data/segments.csv` and `data/segments.geojson` hold the same data. Let the scripts write both.
