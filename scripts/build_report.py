# /// script
# requires-python = ">=3.12"
# ///
"""Report source-bound current published allocation connectivity observations."""
from __future__ import annotations
import csv
import json
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / 'outputs/allocation_connectivity_summary.csv'
REPORT = ROOT / 'outputs/BaNES_DfT_connectivity_reassessment.md'
SOURCE_CONTEXT = ROOT / 'data/consultation-2026-09-18/connectivity-source-context.json'
ONS_GEOMETRY_VERIFICATION = 'research/launch-2026-09-18/connectivity-ons-geometry-verification.json'
ONS_GEOMETRY_PARENT_REVIEW = 'research/launch-2026-09-18/connectivity-ons-geometry-parent-review.json'
ONS_GEOMETRY_STATUS = 'PASS_CURRENT_OFFICIAL_GEOMETRY_MATCH_AFTER_EXPLICIT_EPSG4326_NORMALIZATION; HISTORICAL_LOCAL_CAPTURE_ORIGIN_UNRESOLVED'


def esc(value: object) -> str:
    return str(value).replace('|', '\\|').replace('\n', ' ')


def peer_available(row):
    return str(row['peer_comparison_available']).lower() == 'true'


def peer_order(row):
    # Private ordering keys only: no exact percentile exists within either tail.
    label = row['peer_percentile_display']
    value = 100.0 if label == '>=90' else 0.0 if label == '<10' else float(row['peer_percentile'])
    return (-value, -float(row['score_mean']), row['policy'])


def _source_context(source_context=None):
    if source_context is not None:
        return source_context
    if SOURCE_CONTEXT.exists():
        return json.loads(SOURCE_CONTEXT.read_text())
    return {}


def _valid_sha256(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _validated_ons_geometry(source_context):
    """Return a verified current-geometry block, or None without asserting a match."""
    block = source_context.get('current_geometry_verification')
    if not isinstance(block, dict):
        return None
    exact_values = {
        'verification_record': ONS_GEOMETRY_VERIFICATION,
        'status': ONS_GEOMETRY_STATUS,
        'features_compared': 583,
        'matching_ids': 583,
        'property_mismatches': 0,
        'geometry_mismatches': 0,
        'crs_normalized_to': 'EPSG:4326',
        'historical_local_capture_route': 'UNKNOWN',
    }
    if any(block.get(key) != value for key, value in exact_values.items()):
        return None
    if not _valid_sha256(block.get('verification_record_sha256')):
        return None
    parent = block.get('parent_review')
    if not isinstance(parent, dict):
        return None
    if parent.get('path') != ONS_GEOMETRY_PARENT_REVIEW:
        return None
    if parent.get('status') != 'PASS_CURRENT_OFFICIAL_CONTENT_EQUIVALENCE':
        return None
    if parent.get('reviewed_record_sha256') != block.get('verification_record_sha256'):
        return None
    if not _valid_sha256(parent.get('sha256')):
        return None
    source_hashes = parent.get('source_hashes_verified')
    if not isinstance(source_hashes, list) or len(source_hashes) != 7:
        return None
    if any(not isinstance(item, dict) or not item.get('path') or not _valid_sha256(item.get('sha256')) for item in source_hashes):
        return None
    if parent.get('model_inputs_changed') is not False:
        return None
    return block


def build_report(rows, provenance, source_context=None):
    if len(rows) != 57 or len({r['policy'] for r in rows}) != 57:
        raise ValueError('Expected 57 distinct current mapped policies')
    source_context = _source_context(source_context)
    retained = {item['path']: item for item in source_context.get('retained_inputs', [])}
    tile_context = source_context.get('verified_tile_captures', {})
    retrieval = source_context.get('current_payload_retrieval', {})
    dft_matrix = retrieval.get('dft_matrix', {})
    ons_ruc = retrieval.get('ons_ruc', {})
    ons_geometry = _validated_ons_geometry(source_context)
    ons = retained.get('sources/ons_ruc2011_banes_oa.geojson', {})
    matrix = retained.get('sources/dft/connectivity-matrix.json', {})
    complete = sorted((r for r in rows if peer_available(r)), key=peer_order)
    unknown = sorted((r for r in rows if not peer_available(r)), key=lambda r: tuple(map(int,r['policy'].split('.'))))
    grades = Counter(r['independent_grade'] for r in complete)
    if ons_geometry is None:
        geometry_intro = ('The retained ONS RUC2011 geometry and DfT threshold matrix are hash-bound local inputs. A fresh response from the current official DfT Matrix endpoint is now verified byte-for-byte against the retained 35-entry matrix. The current official ONS RUC CSV matches the classification attributes of all 583 retained B&NES Output Areas. Current ONS polygon-geometry equivalence is **unverified in this report context** because the required hash-bound verification record and independent parent-review binding are absent or invalid. These checks do not establish the historical origin, route or date of the retained matrix or local GeoJSON file.')
        geometry_locator = (f"- [ONS RUC2011 methodology and small-area download landing page]({next((x['url'] for x in source_context.get('official_sources', []) if x.get('id') == 'ons-ruc2011-methodology'), 'https://www.ons.gov.uk/methodology/geography/geographicalproducts/ruralurbanclassifications/2011ruralurbanclassification')}): the current official [RUC download](https://www.arcgis.com/sharing/rest/content/items/53360acabd1e4567bc4b8d35081b36ff/data?f=json) matches all {ons_ruc.get('local_features_checked', 583)} retained OA classification records with {ons_ruc.get('classification_mismatches', 0)} mismatches. The current ONS polygon-geometry match is **unverified in this report context**; the retained local file's historical capture route/date remains **unknown**.")
    else:
        geometry_intro = ('The retained ONS RUC2011 geometry and DfT threshold matrix are hash-bound local inputs. A fresh response from the current official DfT Matrix endpoint is now verified byte-for-byte against the retained 35-entry matrix. The current official ONS RUC CSV matches the classification attributes of all 583 retained B&NES Output Areas, and the current official ONS OA11 BGC/RUC Feature Service matches all 583 retained identifiers, classifications and polygon coordinates after explicit EPSG:4326 normalization. These checks establish current source/content equivalence; they do not establish the historical origin, route or date of the retained matrix or local GeoJSON file.')
        geometry_locator = (f"- [ONS RUC2011 methodology and small-area download landing page]({next((x['url'] for x in source_context.get('official_sources', []) if x.get('id') == 'ons-ruc2011-methodology'), 'https://www.ons.gov.uk/methodology/geography/geographicalproducts/ruralurbanclassifications/2011ruralurbanclassification')}): the current official [RUC download](https://www.arcgis.com/sharing/rest/content/items/53360acabd1e4567bc4b8d35081b36ff/data?f=json) matches all {ons_ruc.get('local_features_checked', 583)} retained OA classification records with {ons_ruc.get('classification_mismatches', 0)} mismatches. The [current ONS OA11 BGC/RUC Feature Service](https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/OA_EW_BGC_with_RUCOA11/FeatureServer) also matches all {ons_geometry.get('matching_ids')} retained identifiers and polygon coordinates after explicit normalization to {ons_geometry.get('crs_normalized_to')}, with {ons_geometry.get('geometry_mismatches')} geometry mismatches. The retained local file's historical capture route/date remains **unknown** (SHA-256 `{ons.get('sha256', 'not recorded')}`); see the [geometry verification record](../research/launch-2026-09-18/connectivity-ons-geometry-verification.json).")
    lines = [
        '# B&NES published allocations — DfT connectivity observations', '',
        '**Scope: 57 published mapped policies; Policy 4.10 is explicitly unmapped. Connectivity does not establish infrastructure capacity, developable area or deliverability.**', '',
        'The current allocation baseline is the Council’s published 18 September 2026 KMZ and source-bound policy inventory. It includes employment and school sites as well as residential and mixed uses. The separate dwelling-demand model has 51 policy records; membership in this connectivity assessment does not imply housing demand.', '',
        'DfT Overall S46 values are decoded from retained 100 m vector tiles. Previously retained tile bytes are reused; missing tiles were fetched during migration. This combines a current published allocation boundary with the retained DfT data, not a claim that every score was measured or refreshed on the publication date.', '',
        '## Source locators and provenance', '',
        geometry_intro, '',
        geometry_locator,
        f"- [DfT data guidance]({next((x['url'] for x in source_context.get('official_sources', []) if x.get('id') == 'dft-data-guidance'), 'https://connectivity-tool-lite.dft.gov.uk/help/understand-the-data')}) and [Connectivity Matrix interpretation guidance]({next((x['url'] for x in source_context.get('official_sources', []) if x.get('id') == 'dft-matrix-guidance'), 'https://connectivity-tool-lite.dft.gov.uk/help/interpreting-connectivity-scores')}): the current official [Matrix payload]({dft_matrix.get('url', 'https://connectivity-tool-lite.dft.gov.uk/maptiles/connectivity-matrix.json')}) is {dft_matrix.get('response_bytes', 46447):,} bytes and byte-identical to the retained matrix, with {dft_matrix.get('top_level_entries', 35)} top-level entries; the retained file's historical origin remains **unknown** (SHA-256 `{matrix.get('sha256', 'not recorded')}`).",
        f"- The verified score-tile route is `{tile_context.get('url_template', provenance.get('tile_url_template', 'not recorded'))}` at zoom {tile_context.get('zoom', provenance.get('tile_zoom', 'not recorded'))}; {tile_context.get('required_tile_count', provenance.get('reused_tile_count', 'the required number of'))} required tile URLs and hashes are recorded in [provenance](provenance.json). This tile capture evidence is separate from the unknown matrix and GeoJSON download origins.",
        '- The three core official guidance pages are retained with response headers, capture timestamps, URLs, byte counts and SHA-256 values in the [guidance capture manifest](../references/consultation-2026-09-18/connectivity-source-context/manifest.json).',
        '- [Source-context record](../data/consultation-2026-09-18/connectivity-source-context.json), [current-payload retrieval record](../research/launch-2026-09-18/connectivity-current-payload-retrieval.json), [ONS geometry verification](../research/launch-2026-09-18/connectivity-ons-geometry-verification.json) and [locator review](../research/launch-2026-09-18/connectivity-source-locator-review.json) preserve the exact qualifications and input hashes.', '',
        '## Method and limits', '',
        '- [Published allocation KMZ](https://haveyoursay.bathnes.gov.uk/localplan/files/sitesv100.kmz), member `doc.kml`: complete Policy identities are used, with multipart polygons and holes retained. The district outline is excluded. No HELAA, adopted-policy or representative-point substitute is used.',
        '- Every exact S46 cell whose centre is covered by a published polygon is included once. If no cell centre is covered, the cell with greatest polygon overlap is used and flagged. This reproducible sampling rule is not a verified Council allocation-score method; a whole allocation polygon is not its developable envelope or access point.',
        '- All sampled cells are joined to the retained official ONS OA2011 RUC geometry. A single observed peer class uses interpolation of the site mean against that class; mixed classes use the mean of per-cell interpolated peer percentiles. No frozen policy-level class is imposed.',
        '- An uncovered or ambiguous OA cell makes the complete-site peer result unknown. Mixed peer classes with any censored cell tail also have no aggregate percentile or grade. Its raw score and national comparison remain valid observations. No incomplete classified subset is presented as a whole-site grade.',
        '- DfT publishes decile thresholds. Tails are displayed as <10 or >=90. For mixed peer classes, any censored cell tail makes the aggregate peer percentile and grade unavailable; 5/95 computational placeholders are never averaged as measured percentiles.',
        '- Equal mean weighting of grid cells is not population, dwelling or development-area weighting. Cells can legitimately occur in more than one intersecting allocation; do not sum allocation samples as district development demand.',
        '- Retained and newly retrieved tiles can have different capture times; the underlying endpoint score reference date is not established by capture time. Source and tile hashes, counts, selection rules and coverage limits are recorded in [provenance](provenance.json).', '',
        '## Available peer comparisons', '',
        f'{len(complete)} mapped policies have an available complete-site peer comparison; {len(unknown)} have an unavailable complete-site peer result. Rank orders bounded peer bands and uncensored analytical peer statistics, then mean S46 within a band or tie. Tail entries have no numeric exported percentile; their relative mean-score ordering does not imply precise tail percentiles. It is not a site suitability or capacity ranking. No historical option-stage Council grade is used as a current comparator.', '',
        '| Rank | Policy | Site | Mean / median S46 | Range (cells) | National pct. | Peer pct. | Analytical grade | Observed peer cells | Selection |',
        '|---:|---|---|---:|---|---|---|:---:|---|---|',
    ]
    for rank,r in enumerate(complete,1):
        vals=[rank,r['policy'],r['site'],f"{r['score_mean']} / {r['score_median']}",f"{r['score_min']}–{r['score_max']} ({r['sample_cells']})",r['national_percentile_display'],r['peer_percentile_display'],r['independent_grade'],r['observed_peer_groups'],r['selection_method']]
        lines.append('| '+' | '.join(map(esc,vals))+' |')
    lines += ['', '## Unavailable complete-site peer comparisons', '', '| Policy | Site | Mean S46 | National pct. | Known / unknown cells | Reason |', '|---|---|---:|---|---|---|']
    for r in unknown:
        lines.append('| '+' | '.join(map(esc,[r['policy'],r['site'],r['score_mean'],r['national_percentile_display'],f"{r['peer_known_cells']} / {r['peer_unknown_cells']}",r['peer_method']]))+' |')
    if not unknown:
        lines += ['No mapped policy has an unknown sampled-cell peer classification.']
    lines += ['', '## Explicitly unmapped policy', '', '**4.10 — Midsomer Norton Town Centre Masterplan:** no numbered allocation polygon is present in the retained published KMZ. No point, proxy geometry, zero score or ranked result is inferred. This policy remains in the current 58-policy inventory.', '', '## Current policy sources and quantity qualifications', '', 'Quantities below reproduce current published component wording, not net additional supply, current remaining capacity or inputs to the connectivity calculation. Housing, student accommodation, employment floorspace and school places are not interchangeable. Conditional and committed components are not automatically additive.', '', '| Policy | Site | Published quantities / components | Current policy physical PDF pages |', '|---|---|---|---|']
    for r in sorted(rows,key=lambda r:tuple(map(int,r['policy'].split('.')))):
        source=f"[Current chapter]({r['policy_source_url']}), physical pp {r['policy_physical_pages'].replace(';', ', ')}"
        lines.append('| '+' | '.join(map(esc,[r['policy'],r['site'],r['published_quantity_summary'] or 'No quantified component in this reviewed inventory',source]))+' |')
    lines += ['', '## Interpretation and checks', '',
              'These observations describe accessibility under the retained DfT metric. They can inform comparison and targeted transport evidence review alongside current policy safeguards, actual access arrangements, transport modelling and delivery evidence. A low grade alone does not prove inadequate network capacity, an unmitigable effect or an unsound allocation. A high grade does not demonstrate school, health, utility or transport headroom.', '',
              f"- Exactly {len(rows)} mapped policies processed; Policy 4.10 separately accounted for, giving all 58 current policy identities.",
              '- Complete-peer analytical grade counts: '+', '.join(f'{k}={v}' for k,v in sorted(grades.items()))+'.',
              f"- Unavailable complete-site peer results: {len(unknown)}. Their national observations remain visible.",
              '- Reproduction: `data/allocations.csv`, the typed published inventory, `scripts/extract_connectivity.py`, [sample CSV](allocation_connectivity_grid_samples.csv), [sample GeoJSON](allocation_connectivity_grid_samples.geojson) and [provenance](provenance.json).', '']
    return '\n'.join(lines)


def main():
    rows=list(csv.DictReader(SUMMARY.open()))
    provenance=json.loads((ROOT/'outputs/provenance.json').read_text())
    source_context = _source_context()
    if provenance['summary_csv_sha256'] != hashlib.sha256(SUMMARY.read_bytes()).hexdigest():
        raise ValueError('Connectivity summary differs from extraction provenance')
    REPORT.write_text(build_report(rows,provenance,source_context))
    print(f'Wrote {REPORT}')


if __name__=='__main__':
    main()
