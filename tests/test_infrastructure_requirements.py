"""Synthetic proof cases; these are not B&NES asset capacity assumptions."""

import copy
import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from infrastructure_model import aggregate_assets, sequence_phases, validate_model
from infrastructure_requirements import capacity_requirements
from test_infrastructure_model import demand, fixture, intervention


def period(**changes):
    return {"period_id": "forecast", "asset_id": "school", "valid_from": "2030-01-01",
            "valid_to": "2031-12-31", "baseline_capacity": "100", "baseline_load": "90",
            "background_reservation": "0", "unit": "pupil_places", "confidence": "CONFIRMED",
            "baseline_includes_modelled_allocations": False, "capacity_includes_interventions": False,
            "evidence_ids": ["synthetic"], **changes}


def dated_model():
    model = fixture()
    model["phases"] = [{"phase_id": a, "allocation_id": a, "homes": "15",
                        "occupation_date": day, "evidence_ids": ["synthetic"]}
                       for a, day in [("A", "2030-01-01"), ("B", "2031-01-01")]]
    return model


RATES = {("A", "primary"): Decimal(1), ("B", "primary"): Decimal(1)}


class CapacityRequirementsTests(unittest.TestCase):
    def test_individually_fits_but_cumulatively_requires_increase_once(self):
        model = fixture()
        for allocation in ("A", "B"):
            single = copy.deepcopy(model)
            single["links"] = [l for l in single["links"] if l["allocation_id"] == allocation]
            self.assertEqual(aggregate_assets(single, [demand(allocation)])[0]["constraint_status"], "MODELLED HEADROOM")
        rows = capacity_requirements(aggregate_assets(model, [demand("A"), demand("B")]), [], model)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outstanding_capacity_increase_min"], "10")
        self.assertEqual(rows[0]["allocation_ids"], "A;B")
        self.assertEqual(rows[0]["first_modelled_uncovered_date"], "")

    def test_unknown_baseline_does_not_become_zero_requirement(self):
        model = fixture()
        model["assets"][0]["background_reservation"] = ""
        row = capacity_requirements(aggregate_assets(model, [demand("A"), demand("B")]), [], model)[0]
        self.assertEqual(row["outstanding_capacity_increase_min"], "")
        self.assertEqual(row["credited_committed_increase"], "0")

    def test_open_upper_bound_and_unknown_lower_are_preserved(self):
        model = fixture()
        row = capacity_requirements(aggregate_assets(model, [demand("A", hi=""), demand("B")]), [], model)[0]
        self.assertEqual(row["outstanding_capacity_increase_min"], "10")
        self.assertEqual(row["outstanding_capacity_increase_max"], "")
        row = capacity_requirements(aggregate_assets(model, [demand("A", lo="", hi=""), demand("B")]), [], model)[0]
        self.assertEqual(row["outstanding_capacity_increase_min"], "")

    def test_sub_display_precision_shortfall_remains_exact(self):
        model = fixture()
        row = capacity_requirements(aggregate_assets(model, [demand("A", lo="10.000001", hi="10.000001"),
                                                             demand("B", lo="10", hi="10")]), [], model)[0]
        self.assertEqual(Decimal(row["outstanding_capacity_increase_exact_min"]), Decimal("0.000001"))

    def test_timely_commitment_is_not_a_permanent_or_undated_credit(self):
        model = dated_model()
        model["interventions"] = [intervention(delivery_date="2031-06-01")]
        rows = sequence_phases(model, RATES)
        row = capacity_requirements(aggregate_assets(model, [demand("A"), demand("B")]), rows, model)[0]
        self.assertEqual(row["outstanding_capacity_increase_min"], "0")
        self.assertEqual(row["first_modelled_uncovered_date"], "2031-01-01")
        self.assertEqual(row["peak_outstanding_increase_at_assessed_dates"], "10")
        model["interventions"][0]["delivery_date"] = "2031-01-01"
        row = capacity_requirements(aggregate_assets(model, [demand("A"), demand("B")]), sequence_phases(model, RATES), model)[0]
        self.assertEqual(row["first_modelled_uncovered_date"], "")
        model["interventions"][0]["funding_status"] = "CONTRIBUTION_REQUESTED"
        row = capacity_requirements(aggregate_assets(model, [demand("A"), demand("B")]), sequence_phases(model, RATES), model)[0]
        self.assertEqual(row["outstanding_capacity_increase_min"], "10")

    def test_forecast_load_changes_capacity_between_occupation_events(self):
        model = dated_model()
        model["capacity_periods"] = [period(valid_to="2030-05-31", baseline_load="80"),
                                     period(period_id="later", valid_from="2030-06-01")]
        rows = sequence_phases(model, RATES)
        self.assertEqual([r["occupation_date"] for r in rows], ["2030-01-01", "2030-06-01", "2031-01-01"])
        self.assertEqual([r["residual_capacity"] for r in rows], ["5", "-5", "-20"])
        report = capacity_requirements(aggregate_assets(model, [demand("A"), demand("B")]), rows, model)[0]
        self.assertEqual(report["first_modelled_uncovered_date"], "2030-06-01")
        self.assertTrue(all(r["evidence_ids"] == "synthetic" for r in rows))

    def test_forecast_gap_does_not_fall_back_to_historic_spare_places(self):
        model = dated_model()
        model["capacity_periods"] = [period(valid_to="2030-05-31", baseline_load="80")]
        rows = sequence_phases(model, RATES)
        self.assertEqual(rows[1]["baseline_availability_status"], "CAPACITY_PERIOD_NOT_COVERED")
        self.assertEqual(rows[1]["residual_capacity"], "")
        self.assertEqual(rows[-1]["residual_capacity"], "")

    def test_forecast_ambiguity_and_unreconciled_capacity_are_rejected(self):
        for changes in [{"baseline_capacity": "101"}, {"baseline_load": "-1"},
                        {"baseline_headroom": "1000"}, {"unit": "sqm_NIA"},
                        {"baseline_includes_modelled_allocations": True},
                        {"capacity_includes_interventions": True},
                        {"evidence_ids": ["unregistered"]}, {"valid_from": "2032-01-01"}]:
            with self.subTest(changes=changes):
                model = dated_model()
                model["capacity_periods"] = [period(**changes)]
                with self.assertRaises(ValueError):
                    validate_model(model, {"A": {}, "B": {}}, {"synthetic"})
        model = dated_model()
        model["capacity_periods"] = [period(), period(period_id="overlap")]
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            sequence_phases(model, RATES)

    def test_forecast_cannot_clear_uncertain_mapping_or_disputed_load(self):
        for target in ("link", "period"):
            model = dated_model()
            model["capacity_periods"] = [period()]
            (model["links"][0] if target == "link" else model["capacity_periods"][0])["confidence"] = "DISPUTED"
            self.assertTrue(all(r["residual_capacity"] == "" for r in sequence_phases(model, RATES)))

    def test_missing_period_background_load_is_unknown(self):
        model = dated_model()
        model["capacity_periods"] = [period(background_reservation="")]
        self.assertEqual(sequence_phases(model, RATES)[0]["residual_capacity"], "")

    def test_forecast_order_does_not_change_results(self):
        model = dated_model()
        model["capacity_periods"] = [period(valid_to="2030-05-31", baseline_load="80"),
                                     period(period_id="later", valid_from="2030-06-01")]
        expected = sequence_phases(model, RATES)
        model["capacity_periods"].reverse()
        model["phases"].reverse()
        self.assertEqual(sequence_phases(model, RATES), expected)


if __name__ == "__main__":
    unittest.main()
