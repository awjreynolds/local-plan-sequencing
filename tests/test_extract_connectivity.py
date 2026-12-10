from __future__ import annotations
import csv
import io
import importlib.util
import json
import hashlib
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import extract_connectivity as MODULE
from build_report import build_report
from build_published_allocation_inventory import independent_review_binding
from shapely.geometry import box, Polygon, MultiPolygon, mapping
from shapely.ops import transform
from shapely.strtree import STRtree


class ExtractionTests(unittest.TestCase):
    def test_council_site_inventory_retains_unmapped_and_rejects_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            sites = folder / 'sites.geojson'
            inventory = folder / 'inventory.csv'
            polygon = mapping(box(-2.4, 51.3, -2.39, 51.31))
            sites.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
                {'type': 'Feature', 'properties': {'policy': 'S1', 'site': 'Mill'}, 'geometry': polygon}
            ]}))
            inventory.write_text('policy,site\nS1,Mill\nS2,Unmapped\n')
            rows, geometries, unmapped = MODULE.load_council_sites(sites, inventory)
            self.assertEqual([row['policy'] for row in rows], ['S1'])
            self.assertEqual(set(geometries), {'S1'})
            self.assertEqual(unmapped[0]['policy'], 'S2')
            inventory.write_text('policy,site\n S1 , Mill \n S2 , Unmapped \n')
            rows, _, unmapped = MODULE.load_council_sites(sites, inventory)
            self.assertEqual(rows[0]['policy'], 'S1')
            self.assertEqual(rows[0]['site'], 'Mill')
            self.assertEqual(unmapped[0]['policy'], 'S2')
            self.assertEqual(unmapped[0]['site'], 'Unmapped')
            inventory.write_text('policy,site\nS1,Other name\n')
            with self.assertRaisesRegex(ValueError, 'site names differ'):
                MODULE.load_council_sites(sites, inventory)
            for bad in (None, '', 123):
                sites.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
                    {'type': 'Feature', 'properties': {'policy': bad, 'site': 'Mill'}, 'geometry': polygon}
                ]}))
                with self.assertRaisesRegex(ValueError, 'non-empty policy and site'):
                    MODULE.load_council_sites(sites)
                sites.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
                    {'type': 'Feature', 'properties': {'policy': 'S1', 'site': bad}, 'geometry': polygon}
                ]}))
                with self.assertRaisesRegex(ValueError, 'non-empty policy and site'):
                    MODULE.load_council_sites(sites)
            sites.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
                {'type': 'Feature', 'properties': {'policy': 'S1', 'site': 'Mill'}, 'geometry': polygon},
                {'type': 'Feature', 'properties': {'policy': 'S1', 'site': 'Mill'}, 'geometry': polygon},
            ]}))
            with self.assertRaisesRegex(ValueError, 'unique'):
                MODULE.load_council_sites(sites)

    def test_council_path_runs_without_banes_inventory_or_network(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            sites, inventory, matrix, ruc = [folder / name for name in ('sites.geojson', 'inventory.csv', 'matrix.json', 'ruc.geojson')]
            cell = MODULE.GridCell('375000_165000', 375000, 165000, 50.0, 1, 1)
            polygon = transform(MODULE.TO_WGS.transform, box(374950, 164950, 375050, 165050))
            sites.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
                {'type': 'Feature', 'properties': {'policy': 'S1', 'site': 'Mill'}, 'geometry': mapping(polygon)}
            ]}))
            inventory.write_text('policy,site\n S1 , Mill \n S2 , Unmapped \n')
            thresholds = {'P10': 10, 'P20': 20, 'P90': 90}
            matrix.write_text(json.dumps({'S46': {'national': thresholds, 'ruralUrban': {'ruralVillage': thresholds}}}))
            ruc.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
                {'type': 'Feature', 'properties': {'RUCOA11CD': 'E1', 'oa11cd': 'OA1'},
                 'geometry': mapping(box(-2.5, 51.2, -2.2, 51.5))}
            ]}))
            output = folder / 'output'
            with patch.object(MODULE, 'tiles_for_geometry', return_value=[(1, 1)]), \
                 patch.object(MODULE, 'fetch_tile', return_value=(b'tile', hashlib.sha256(b'tile').hexdigest())), \
                 patch.object(MODULE, 'decode_cells', return_value=[cell]):
                MODULE.main(['--sites-geojson', str(sites), '--site-inventory', str(inventory),
                             '--matrix', str(matrix), '--ruc', str(ruc), '--output-dir', str(output),
                             '--tile-cache', str(folder / 'tiles'), '--geometry-date', '2026-12-01'])
            with (output / 'allocation_connectivity_summary.csv').open(newline='') as handle:
                summary = list(csv.DictReader(handle))
            self.assertEqual([(row['policy'], row['sample_cells']) for row in summary], [('S1', '1')])
            self.assertEqual(summary[0]['selection_method'], 'cell centre covered by input polygon')
            provenance = json.loads((output / 'provenance.json').read_text())
            self.assertEqual(provenance['mapped_policies'], 1)
            self.assertEqual(provenance['unmapped_policies'][0]['policy'], 'S2')
            self.assertEqual(provenance['geometry_evidence_date'], '2026-12-01')
            self.assertNotIn('published_kmz_path', provenance)

    def test_independent_inventory_review_binds_exact_records_only(self):
        records=[{'policy':'test', 'value':'café'}]
        digest=hashlib.sha256(json.dumps(records,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'review.json'
            self.assertEqual(independent_review_binding(records,path),{})
            path.write_text(json.dumps({'verdict':'PASS_BOUNDED','records_sha256':digest}))
            binding=independent_review_binding(records,path)
            self.assertEqual(binding['independent_review']['records_sha256'],digest)
            self.assertEqual(binding['independent_review']['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(independent_review_binding([{'policy':'changed'}],path),{})
            path.write_text(json.dumps({'verdict':'REVISE','records_sha256':digest}))
            self.assertEqual(independent_review_binding(records,path),{})

    def test_inventory_matches_current_57_mapped_policies(self):
        rows=list(csv.DictReader(io.StringIO((ROOT/'data/allocations.csv').read_text())))
        typed=json.loads((ROOT/'data/consultation-2026-09-18/published-allocation-inventory.json').read_text())['records']
        self.assertEqual(len(rows),57)
        ids={r['policy'] for r in rows}
        self.assertEqual({r['policy'] for r in typed}-ids,{'4.10'})
        self.assertTrue({'2.7','2.14','3.11','3.12','4.2','4.7','5.2','5.15'} <= ids)
        self.assertEqual({r['geometry_source'] for r in rows},{'published_kmz'})
        self.assertTrue(all(r['policy_physical_pages'] and r['policy_source_url'] for r in rows))
        self.assertNotIn('working_ruc',rows[0])

    def test_published_geometry_when_original_available(self):
        rows=list(csv.DictReader(io.StringIO((ROOT/'data/allocations.csv').read_text())))
        if not (ROOT/rows[0]['geometry_path']).is_file():
            self.skipTest('B&NES KMZ is fetched separately from the published repository')
        ids={r['policy'] for r in rows}
        geoms=MODULE.published_geometries(rows)
        self.assertEqual(set(geoms),ids)
        self.assertTrue(all(g.is_valid and not g.is_empty for g in geoms.values()))
        self.assertTrue({'3.10','3.14','5.10','5.15'} <= set(geoms))
        broken=[dict(r) for r in rows]
        for r in broken:r['geometry_sha256']='0'*64
        with self.assertRaises(ValueError):MODULE.published_geometries(broken)

    def test_decimal_interpolation(self):
        value,display=MODULE.percentile(41.7,{'P20':39.8,'P30':43.2,'P10':35.1,'P40':46.0})
        self.assertAlmostEqual(25.588,value,places=3)
        self.assertEqual(display,'25.6')
        self.assertEqual(MODULE.grade(value),'H')

    def test_percentile_tails_are_bounded_labels(self):
        thresholds={'P10':10.,'P20':20.,'P90':90.}
        self.assertEqual((5.,'<10'),MODULE.percentile(9.,thresholds))
        self.assertEqual((95.,'>=90'),MODULE.percentile(90.,thresholds))

    def test_homogeneous_and_national_tail_exports_are_null(self):
        for prefix in ('peer','national'):
            for value,label in ((5.,'<10'),(95.,'>=90')):
                exported=MODULE.percentile_fields(prefix,value)
                self.assertIsNone(exported[prefix+'_percentile'])
                self.assertEqual(exported[prefix+'_percentile_display'],label)
            self.assertEqual(MODULE.percentile_fields(prefix,45.5)[prefix+'_percentile'],45.5)
        self.assertEqual(MODULE.grade(5.),'J')
        self.assertEqual(MODULE.grade(95.),'A')

    def test_bath_tile_coordinate(self):
        self.assertEqual((16169,10914),MODULE.lonlat_to_tile(-2.36,51.38))

    def test_selection_holes_multipart_and_conflicting_tile_cell(self):
        cells=[MODULE.GridCell(f'{e}_165000',e,165000,50.,1,1) for e in (375000,375100,375400)]
        poly=Polygon([(374950,164950),(375150,164950),(375150,165050),(374950,165050)], holes=[[(375075,164975),(375125,164975),(375125,165025),(375075,165025)]])
        geo=transform(MODULE.TO_WGS.transform,MultiPolygon([poly,box(375350,164950,375450,165050)]))
        selected,method=MODULE.select_cells(geo,cells,False)
        self.assertEqual({c.easting for c in selected},{375000,375400})
        self.assertIn('published',method)
        small=transform(MODULE.TO_WGS.transform,box(375010,165010,375020,165020))
        selected,method=MODULE.select_cells(small,cells,False)
        self.assertEqual(selected[0].easting,375000)
        self.assertIn('maximum-overlap',method)
        with self.assertRaises(ValueError):MODULE.select_cells(geo,cells+[MODULE.GridCell(cells[0].square_id,375000,165000,51.,2,2)],False)
        with self.assertRaises(RuntimeError):MODULE.select_cells(geo,[],False)

    def test_ruc_actual_cell_join_unknown_and_ambiguity(self):
        c=MODULE.GridCell('375000_165000',375000,165000,50.,1,1)
        x,y=MODULE.TO_WGS.transform(c.easting,c.northing)
        geoms=[box(x-.001,y-.001,x+.001,y+.001)]
        features=[{'properties':{'RUCOA11CD':'E1','oa11cd':'OA1'}}]
        self.assertEqual(MODULE.classify_ruc(c,features,geoms,STRtree(geoms)),('E1','ONS OA RUC2011 spatial join','OA1'))
        far=MODULE.GridCell('0_0',0,0,50.,1,1)
        self.assertEqual(MODULE.classify_ruc(far,features,geoms,STRtree(geoms))[0],'')
        geoms.append(geoms[0]);features.append({'properties':{'RUCOA11CD':'C1','oa11cd':'OA2'}})
        self.assertEqual(MODULE.classify_ruc(c,features,geoms,STRtree(geoms))[0],'')

    def test_unknown_peer_does_not_silently_average_known_subset(self):
        samples=[{'ruc2011':'E1','overall_score':50.,'peer_percentile':30.},{'ruc2011':'','overall_score':60.,'peer_percentile':None}]
        self.assertEqual(MODULE.peer_result(samples,{}),(None,'UNKNOWN_PEER_COVERAGE'))
        samples[1].update(ruc2011='C1',peer_percentile=50.)
        self.assertEqual(MODULE.peer_result(samples,{})[0],40.)
        samples[1]['peer_percentile']=None
        samples[1]['peer_tail_censored']=True
        self.assertEqual(MODULE.peer_result(samples,{}),(None,'UNAVAILABLE_MIXED_PEER_CENSORED_TAILS'))

    def test_report_preserves_unknown_and_excludes_old_comparator(self):
        inventory=list(csv.DictReader(io.StringIO((ROOT/'data/allocations.csv').read_text())))
        rows=[]
        for i,r in enumerate(inventory):
            rows.append(dict(r,score_mean='50',score_median='50',score_min='50',score_max='50',sample_cells='1',national_percentile_display='50',peer_comparison_available=i!=0,peer_percentile='' if i==0 else '50',peer_percentile_display='UNKNOWN' if i==0 else '50',independent_grade='' if i==0 else 'F',observed_peer_groups='UNKNOWN:1' if i==0 else 'Urban city & town:1',selection_method='published polygon',peer_known_cells='0' if i==0 else '1',peer_unknown_cells='1' if i==0 else '0',peer_method='UNKNOWN_PEER_COVERAGE' if i==0 else 'single class'))
        rows[1].update(peer_percentile='',peer_percentile_display='<10',independent_grade='J')
        rows[2].update(peer_percentile='',peer_percentile_display='>=90',independent_grade='A')
        text=build_report(rows,{})
        self.assertIn('56 mapped policies have an available complete-site peer comparison; 1 have an unavailable complete-site peer result',text)
        self.assertIn('4.10 — Midsomer Norton',text)
        self.assertNotIn('41.7',text)
        self.assertNotIn('vs B&NES C',text)
        self.assertTrue(all(r['policy_source_url'] in text for r in rows))

        # A geometry success claim must be backed by the complete current-context
        # block and independent parent-review binding, rather than renderer defaults.
        invalid_context={'current_geometry_verification': {
            'status': 'PASS_CURRENT_OFFICIAL_GEOMETRY_MATCH_AFTER_EXPLICIT_EPSG4326_NORMALIZATION; HISTORICAL_LOCAL_CAPTURE_ORIGIN_UNRESOLVED',
            'features_compared': 583,
            'matching_ids': 583,
            'property_mismatches': 0,
            'geometry_mismatches': 0,
            'crs_normalized_to': 'EPSG:4326',
            'historical_capture_route_date': 'UNKNOWN',
        }}
        invalid_text=build_report(rows,{},invalid_context)
        self.assertIn('Current ONS polygon-geometry equivalence is **unverified in this report context**',invalid_text)
        self.assertNotIn('matches all 583 retained identifiers and polygon coordinates',invalid_text)
        valid_context=json.loads((ROOT/'data/consultation-2026-09-18/connectivity-source-context.json').read_text())
        valid_text=build_report(rows,{},valid_context)
        self.assertIn('matches all 583 retained identifiers and polygon coordinates',valid_text)

if __name__=='__main__':unittest.main()
