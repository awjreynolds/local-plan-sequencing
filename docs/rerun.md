# Run the DfT connectivity calculation

Use Python 3.12 or later and run these commands from the repository root. The first run needs network access to the Council, DfT, and ONS.

```sh
git clone https://github.com/awjreynolds/local-plan-sequencing.git
cd local-plan-sequencing
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/fetch_banes_connectivity_inputs.py

mkdir -p work/rerun
export LOCALPLAN_RUC_PATH="$PWD/work/ons-ruc.geojson"
export LOCALPLAN_MATRIX_PATH="$PWD/work/matrix.json"
export LOCALPLAN_TILE_CACHE="$PWD/work/tiles"
export LOCALPLAN_CONNECTIVITY_OUTPUT_DIR="$PWD/work/rerun"
python scripts/extract_connectivity.py

published=outputs/connectivity-rerun-2026-12-10
for file in allocation_connectivity_summary.csv allocation_connectivity_grid_samples.csv allocation_connectivity_grid_samples.geojson; do
  cmp "work/rerun/$file" "$published/$file" || exit 1
done
```

The extractor reports 57 mapped policies and 1,009 square samples. The download script checks the Council map, DfT Matrix, 350 score tiles, and six ONS responses against the source manifest. The ONS check accepts changes in API formatting and unused fields when the output-area IDs, classes and polygons match the [recorded feature hashes](../data/ons-ruc-feature-hashes.json). A failed hash means the publisher returned different inputs. Check the source change before treating a rerun as the 10 December snapshot. The fresh provenance file records this run's timestamps and the ONS input created from the official API responses.

## Rebuild the comparison and statement

After the checks above pass, run the comparison using the matching extraction CSVs in the release directory. The comparison uses the October calculation baseline, the 2025 option grades and chronology, and the recorded Policy 4.10 four-point estimate. The October peer order comes from the connectivity comparator and is included as [a separate 58-row input](../research/connectivity-rerun-2026-12-10/submitted-peer-order.csv).

```sh
python research/connectivity-rerun-2026-12-10/build_comparison.py
git diff --exit-code -- outputs/connectivity-rerun-2026-12-10/site-comparison.csv
python research/connectivity-rerun-2026-12-10/verify_deliverables.py
python research/council-2026-12-15/build_shared_capacity_index.py
git diff --exit-code -- outputs/council-2026-12-15/shared-capacity-site-index.csv
python research/council-2026-12-15/print_statement.py
```

The comparison CSV and JSON are the workbook's calculation inputs. The original workbook builder uses `@oai/artifact-tool`; the released workbook and its verification are available with the Python workflow above. The Policy 4.10 point screen comes from four named reference locations and is separate from the polygon rerun. The archived [point calculation](../outputs/connectivity-rerun-2026-12-10/policy410-point-estimate.csv) records its cells and source URLs. A live repeat of that screen uses `estimate_policy410.py` and also needs Nominatim. The original statement PDF generator uses the released workbook and capacity index. PDF creation dates and IDs can differ between runs.

## Use the code for your council

Create a [council case](agent-runbook.md), then give each allocation a stable `policy` ID and `site` name. Obtain the authority's dated GIS allocation boundaries, such as GeoJSON, KML or KMZ. Convert the checked boundaries to a WGS84 GeoJSON FeatureCollection. Each Polygon or MultiPolygon feature needs `properties.policy` and `properties.site`. Reconcile feature IDs, site names and polygon counts against the published policy schedule. Record the GIS publisher, date, format, conversion and file hash in the case evidence manifest. A PDF map alone is insufficient to establish a calculation boundary. If no verified polygon exists, retain the policy in a separate CSV with `policy,site` columns and report its DfT score as unassessed. Continue its infrastructure review.

Supply the ONS 2011 Rural Urban Classification Output Area polygons covering the sites and neighbouring areas, with `RUCOA11CD` and `oa11cd` properties in WGS84 GeoJSON. Supply the corresponding DfT Matrix JSON. The extractor downloads missing DfT score tiles into the given cache. Run from the repository root:

```sh
python scripts/extract_connectivity.py \
  --sites-geojson cases/westshire/inputs/sites.geojson \
  --site-inventory cases/westshire/inputs/sites.csv \
  --ruc cases/westshire/inputs/ons-ruc.geojson \
  --matrix cases/westshire/inputs/dft-matrix.json \
  --tile-cache work/westshire-tiles \
  --output-dir work/westshire-connectivity \
  --geometry-date 2026-12-10
```

Replace the example paths and date with the actual files and map publication date. The optional inventory keeps unmapped policy IDs visible in provenance. Without it, the run covers mapped polygons only. The B&NES default command above retains its strict published-source and 57-polygon checks; the council input path does not impose B&NES counts or names.

Review the selected squares, ONS joins, coverage gaps, and any band range spanning grades. Keep the score and peer comparison separate from a council's own method and from infrastructure capacity. The B&NES 58-policy workbook, 2025 options grades, and capacity index describe B&NES evidence; another council needs its own comparisons and provider inputs. The [DfT guidance](https://connectivity-tool-lite.dft.gov.uk/help/interpreting-connectivity-scores) says a score is not a final site-suitability judgement.
