"""Regressions for disagreements between the officer case, claims and dated inputs."""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from check_council import check_council
from sequence_plan import run


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.case = Path(work.name) / 'officer-mini-case'
        shutil.copytree(ROOT / 'examples' / self.case.name, self.case)
        self.input = self.case / 'inputs/plan.json'
        self.plan = json.loads(self.input.read_text())
        self.output = self.case / 'result'

    def execute(self):
        self.input.write_text(json.dumps(self.plan))
        return run(self.input, self.output)

    def test_quoted_text_must_appear_at_the_retained_line(self):
        ledger = self.case / 'evidence/claim-ledger.json'
        doc = json.loads(ledger.read_text())
        for quote in ('Mill Field has 900 homes.', doc['claims'][1]['quote'], '   '):
            with self.subTest(quote=quote):
                doc['claims'][0]['quote'] = quote
                ledger.write_text(json.dumps(doc))
                errors = check_council(self.case, source_bound=True)[1]
                self.assertTrue(any('policy-a' in error and 'quote' in error for error in errors))

    def test_line_range_must_cover_the_quoted_passage(self):
        ledger = self.case / 'evidence/claim-ledger.json'
        doc = json.loads(ledger.read_text())
        claim = doc['claims'][0]
        claim['quote'] += '  ' + doc['claims'][1]['quote']
        for locator in ('lines 2-3', 'lines 3-2', 'line 0', 'lines 2-99', 'page 1'):
            with self.subTest(locator=locator):
                claim['source_page'] = self.plan['evidence'][0]['source_page'] = locator
                ledger.write_text(json.dumps(doc))
                self.input.write_text(json.dumps(self.plan))
                errors = check_council(self.case, source_bound=True)[1]
                self.assertEqual(bool(errors), locator != 'lines 2-3', errors)

    def test_static_and_dated_demand_must_reconcile(self):
        for rate in ('0.2', '1.2'):
            with self.subTest(rate=rate):
                self.plan['rates'][1]['per_home'] = rate
                with self.assertRaisesRegex(ValueError, 'B-primary'):
                    self.execute()
                self.assertFalse(self.output.exists())

    def test_partial_trajectory_remains_conditional_without_a_breach(self):
        self.plan['model']['phases'] = self.plan['model']['phases'][:1]
        self.plan['model']['phases'][0]['homes'] = '10'
        summary = self.execute()['site_phase_summary'][0]
        self.assertEqual(summary['phase_assessment'], 'PHASE_COVERAGE_UNRESOLVED')
        self.assertEqual(summary['unphased_to_max'], '5')

    def test_unknown_upper_bound_does_not_become_zero(self):
        self.plan['demands'][1]['additional_demand_max'] = ''
        self.plan['rates'][1]['per_home'] = '1.2'
        self.assertTrue(self.execute()['timeline'])

    def duplicate_school(self):
        model = self.plan['model']
        model['assets'].append(dict(model['assets'][0], asset_id='other',
                                    receiving_asset=' WESTSHIRE   Primary '))
        model['links'][1]['asset_id'] = 'other'
        model['capacity_periods'].append(dict(model['capacity_periods'][0],
                                              asset_id='other', period_id='other-period'))
        return model['assets']

    def test_possible_duplicate_requires_identity_review(self):
        assets = self.duplicate_school()
        with self.assertRaisesRegex(ValueError, 'receiving asset'):
            self.execute()
        assets[0]['provider_asset_id'] = 'district:123'
        assets[1]['provider_asset_id'] = 'district:456'
        self.assertEqual(len(self.execute()['assets']), 2)

    def test_different_names_cannot_duplicate_one_provider_identifier(self):
        assets = self.duplicate_school()
        assets[1]['receiving_asset'] = 'Westshire School'
        for asset in assets:
            asset['provider_asset_id'] = 'district:123'
        with self.assertRaisesRegex(ValueError, 'provider_asset_id'):
            self.execute()

    def test_partial_scenario_reports_residual_and_horizon_without_adding_homes(self):
        self.plan['model']['phases'].pop()
        result = self.execute()
        summary = result['site_phase_summary'][1]
        self.assertEqual(summary['unphased_to_max'], '1')
        self.assertEqual(summary['last_occupation_date'], '2032-04-01')
        self.assertIn('REVIEW_PHASE_COVERAGE', summary['unresolved_actions'])
        self.assertEqual(summary['phase_assessment'], 'QUALITATIVE_OCCUPATION_TRIGGER_UNRESOLVED')
        self.assertEqual(len(result['timeline']), 2)
        with (self.output / 'site-phase-summary.csv').open() as stream:
            self.assertEqual(list(csv.DictReader(stream))[1]['unphased_to_max'], '1')

    def test_open_housing_bound_does_not_imply_full_coverage(self):
        self.plan['allocations'][0]['homes_max'] = ''
        summary = self.execute()['site_phase_summary'][0]
        self.assertEqual(summary['unphased_to_max'], '')
        self.assertIn('REVIEW_PHASE_COVERAGE', summary['unresolved_actions'])
