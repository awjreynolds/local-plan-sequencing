# Rerun the B&NES connectivity analysis

Use Python 3.12 or later and run these commands from the repository root. The first run needs network access to the Council, DfT, and ONS.

```sh
git clone https://github.com/awjreynolds/banes-local-plan.git
cd banes-local-plan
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

1. Fork the repository and collect your council’s dated draft allocation polygons and policy schedule. Give each site a stable policy ID and retain any policies without mapped polygons in the inventory. Record the source URL, date and hash.
2. Use `data/allocations.csv` and `data/consultation-2026-09-18/published-allocation-inventory.json` as examples of the matching mapped and full inventories. Update the paths and B&NES coverage checks in `scripts/extract_connectivity.py`. If your map uses different feature fields or format, adapt `parse_kml` in `scripts/build_published_geography.py` or supply geometries keyed by the same policy IDs.
3. Supply the ONS 2011 Rural Urban Classification Output Area polygons covering your sites and adjoining areas, with `RUCOA11CD` and `oa11cd` properties in WGS84 GeoJSON. Use the corresponding DfT scores and Matrix. The extractor downloads missing score tiles. Keep a source manifest for your run.
4. Check the selected squares, coverage gaps and any bands spanning two grades before publishing. Replace the 2025 options comparisons and any point estimates with evidence from your council. Keep transport connectivity and shared infrastructure capacity separate.

The B&NES 58-policy workbook, Council grades and capacity index describe this council’s evidence.
