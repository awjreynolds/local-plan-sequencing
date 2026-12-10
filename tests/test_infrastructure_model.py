from __future__ import annotations

import copy
import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from infrastructure_common import housing_bounds
from infrastructure_model import aggregate_assets, credited_increase, headroom, sequence_phases, validate_model


def fixture():
    # Deliberately synthetic: proves cumulative and sequencing behaviour, not site evidence.
    asset = {"asset_id": "school", "receiving_asset": "Synthetic school",
             "infrastructure_type": "primary", "unit": "pupil_places",
             "baseline_capacity": "100", "baseline_load": "80", "background_reservation": "0",
             "baseline_date": "2025-01-01",
             "confidence": "CONFIRMED", "evidence_ids": ["synthetic"]}
    links = [{"allocation_id": a, "asset_id": "school", "infrastructure_type": "primary",
              "demand_share": "1", "confidence": "CONFIRMED", "evidence_ids": ["synthetic"]}
             for a in ["A", "B"]]
    period = {"period_id": "synthetic-period", "asset_id": "school",
              "valid_from": "2028-01-01", "valid_to": "2035-12-31",
              "baseline_capacity": "100", "baseline_load": "80", "background_reservation": "0",
              "unit": "pupil_places", "confidence": "CONFIRMED",
              "baseline_includes_modelled_allocations": False,
              "capacity_includes_interventions": False, "evidence_ids": ["synthetic"]}
    return {"assets": [asset], "links": links, "interventions": [], "phases": [],
            "capacity_periods": [period]}


def demand(a, lo="15", hi="15", unit="pupil_places"):
    return {"demand_id": a, "allocation_id": a, "infrastructure_type": "primary",
            "additional_demand_min": lo, "additional_demand_max": hi, "demand_unit": unit,
            "evidence_ids": ["synthetic"]}


def intervention(**changes):
    return {"intervention_id": "extension", "asset_id": "school", "unit": "pupil_places",
            "capacity_increase": "20", "funding_status": "FUNDED", "confidence": "CONFIRMED",
            "commitment_status": "COMMITTED", "delivery_date": "2030-09-01",
            "evidence_ids": ["synthetic"], **changes}


class CapacityTests(unittest.TestCase):
    def test_individually_acceptable_collectively_exhausts_capacity(self):
        model = fixture()
        alone = copy.deepcopy(model)
        alone["links"] = alone["links"][:1]
        self.assertEqual(aggregate_assets(alone, [demand("A")])[0]["residual_capacity_min"], "5")
        combined = aggregate_assets(model, [demand("A"), demand("B")])[0]
        self.assertEqual(combined["residual_capacity_min"], "-10")
        self.assertEqual(combined["minimum_additional_capacity_required"], "10")

    def test_capacity_is_counted_once_with_multiple_allocations(self):
        model = fixture()
        model["interventions"] = [intervention()]
        self.assertEqual(aggregate_assets(model, [demand("A"), demand("B")])[0]["residual_capacity_min"], "10")

    def test_unfunded_undated_or_applicant_proposal_is_not_capacity(self):
        for change in [{"funding_status": "UNFUNDED"}, {"funding_status": "PART_FUNDED"},
                       {"delivery_date": ""}, {"confidence": "PROVISIONAL"},
                       {"commitment_status": "PROPOSED"}]:
            self.assertEqual(credited_increase([intervention(**change)]), Decimal(0))

    def test_unknown_capacity_or_background_demand_stays_unknown(self):
        for change in [{"baseline_load": None}, {"confidence": "DISPUTED"},
                       {"background_reservation": None}]:
            model = fixture()
            model["assets"][0].update(change)
            result = aggregate_assets(model, [demand("A"), demand("B")])[0]
            self.assertEqual(result["residual_capacity_min"], "")
            self.assertEqual(result["constraint_status"], "CAPACITY UNKNOWN")

    def test_inferred_mapping_cannot_be_used_as_allocation_capacity(self):
        for change in [{"mapping_confidence": "INFERRED"}, {"confidence": "INFERRED"}]:
            model = fixture()
            model["assets"][0].update(change)
            result = aggregate_assets(model, [demand("A"), demand("B")])[0]
            self.assertEqual(result["residual_capacity_min"], "")
            self.assertEqual(result["capacity_assessment_basis"], "ASSET_MAPPING_UNCERTAIN")

        model = fixture()
        model["links"][0]["confidence"] = "INFERRED"
        result = aggregate_assets(model, [demand("A"), demand("B")])[0]
        self.assertEqual(result["residual_capacity_min"], "")
        self.assertEqual(result["capacity_assessment_basis"], "ASSET_MAPPING_UNCERTAIN")

    def test_partial_catchment_share_is_reported_and_not_replaced_by_full_demand(self):
        model = fixture()
        model["links"][0]["demand_share"] = "0.4"
        result = aggregate_assets(model, [demand("A"), demand("B")])[0]
        self.assertEqual(result["additional_demand_exact_min"], "21.0")
        self.assertEqual(result["unmapped_demand_share"], "0.6")
        self.assertEqual(result["partial_mapping_count"], 1)
        self.assertEqual(result["capacity_assessment_basis"], "PARTIAL_CATCHMENT_MAPPING")

    def test_exact_demand_bounds_are_used_before_display_rounding(self):
        item = demand("A", lo="1.2346", hi="1.2346")
        item["additional_demand_exact_min"] = "1.23456"
        item["additional_demand_exact_max"] = "1.23456"
        result = aggregate_assets(fixture(), [item, demand("B")])[0]
        self.assertEqual(result["additional_demand_min"], "16.2346")
        self.assertEqual(result["additional_demand_exact_min"], "16.23456")

    def test_negative_or_reversed_demand_bounds_fail(self):
        for change in [{"additional_demand_min": "-1"},
                       {"additional_demand_min": "20", "additional_demand_max": "10"}]:
            item = demand("A")
            item.update(change)
            with self.assertRaises(ValueError):
                aggregate_assets(fixture(), [item, demand("B")])

    def test_duplicate_allocation_type_demands_fail(self):
        duplicate = demand("A-copy")
        duplicate["allocation_id"] = "A"
        with self.assertRaisesRegex(ValueError, "Duplicate allocation/type"):
            aggregate_assets(fixture(), [demand("A"), duplicate, demand("B")])

    def test_open_housing_bound_does_not_become_zero(self):
        self.assertEqual(housing_bounds(">=176 / mixed"), (Decimal(176), None, "LOWER_BOUND"))
        self.assertEqual(housing_bounds("unquantified"), (None, None, "UNQUANTIFIED"))
        result = aggregate_assets(fixture(), [demand("A", hi=""), demand("B")])[0]
        self.assertEqual(result["additional_demand_max"], "")
        self.assertEqual(result["residual_capacity_min"], "")
        self.assertEqual(result["additional_demand_scope"], "PARTIAL_KNOWN_SUBTOTAL")

    def test_missing_demand_suppresses_residual(self):
        result = aggregate_assets(fixture(), [demand("A", lo="", hi=""), demand("B")])[0]
        self.assertEqual(result["additional_demand_min"], "15")
        self.assertEqual(result["unknown_demand_count"], 1)
        self.assertEqual(result["residual_capacity_max"], "")

    def test_entirely_unknown_demand_is_not_zero(self):
        result = aggregate_assets(fixture(), [demand("A", lo="", hi=""), demand("B", lo="", hi="")])[0]
        self.assertEqual(result["additional_demand_min"], "")
        self.assertEqual(result["residual_capacity_min"], "")

    def test_unit_mismatch_fails(self):
        with self.assertRaisesRegex(ValueError, "unit mismatch"):
            aggregate_assets(fixture(), [demand("A", unit="sqm_NIA"), demand("B")])

    def test_duplicate_links_and_overallocated_shares_fail(self):
        model = fixture()
        model["links"].append(model["links"][0].copy())
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})
        model = fixture()
        other = {**model["assets"][0], "asset_id": "other-school"}
        model["assets"].append(other)
        model["links"].append({**model["links"][0], "asset_id": "other-school"})
        with self.assertRaisesRegex(ValueError, "exceed one"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})

    def test_late_infrastructure_changes_phase_result(self):
        model = fixture()
        model["interventions"] = [intervention()]
        model["phases"] = [{"phase_id": "A1", "allocation_id": "A", "homes": "30",
                            "occupation_date": "2029-09-01", "evidence_ids": ["synthetic"]},
                           {"phase_id": "B1", "allocation_id": "B", "homes": "10",
                            "occupation_date": "2031-09-01", "evidence_ids": ["synthetic"]}]
        rates = {("A", "primary"): Decimal(1), ("B", "primary"): Decimal(1)}
        rows = sequence_phases(model, rates)
        self.assertEqual([r["residual_capacity"] for r in rows], ["-10", "10", "0"])
        model["interventions"][0]["delivery_date"] = "2032-09-01"
        self.assertEqual(sequence_phases(model, rates)[-1]["residual_capacity"], "-20")

    def test_unknown_or_future_baseline_date_suppresses_dated_capacity(self):
        model = fixture()
        model["assets"][0]["baseline_date"] = ""
        model["phases"] = [{"phase_id": "A1", "allocation_id": "A", "homes": "10",
                            "occupation_date": "2029-09-01", "evidence_ids": ["synthetic"]}]
        row = sequence_phases(model, {("A", "primary"): Decimal(1)})[0]
        self.assertEqual(row["residual_capacity"], "")
        self.assertEqual(row["baseline_availability_status"], "BASELINE_DATE_UNKNOWN")

        model["assets"][0]["baseline_date"] = "2031-01"
        model["phases"][0]["occupation_date"] = "2030-09-01"
        row = sequence_phases(model, {("A", "primary"): Decimal(1)})[0]
        self.assertEqual(row["residual_capacity"], "")
        self.assertEqual(row["baseline_availability_status"], "BASELINE_NOT_YET_AVAILABLE")

        model["assets"][0]["baseline_date"] = "2030-09"
        row = sequence_phases(model, {("A", "primary"): Decimal(1)})[0]
        self.assertEqual(row["residual_capacity"], "")
        self.assertEqual(row["baseline_availability_status"], "BASELINE_DATE_NOT_PRECISE")

    def test_phase_occupied_homes_follow_partial_asset_share(self):
        model = fixture()
        model["links"][0]["demand_share"] = "0.4"
        model["phases"] = [{"phase_id": "A1", "allocation_id": "A", "homes": "10",
                            "occupation_date": "2030-01-01", "evidence_ids": ["synthetic"]},
                           {"phase_id": "B1", "allocation_id": "B", "homes": "5",
                            "occupation_date": "2030-01-01", "evidence_ids": ["synthetic"]}]
        row = sequence_phases(model, {("A", "primary"): Decimal(1),
                                      ("B", "primary"): Decimal(1)})[0]
        self.assertEqual(row["occupied_homes"], "9")
        self.assertEqual(row["cumulative_demand"], "9")
        self.assertEqual(row["unmapped_demand_share"], "0.6")

    def test_same_day_phases_have_no_file_order_priority(self):
        model = fixture()
        model["phases"] = [{"phase_id": a, "allocation_id": a, "homes": "15",
                            "occupation_date": "2030-01-01", "evidence_ids": ["synthetic"]}
                           for a in ["A", "B"]]
        rates = {("A", "primary"): Decimal(1), ("B", "primary"): Decimal(1)}
        before = sequence_phases(model, rates)
        model["phases"].reverse()
        self.assertEqual(before, sequence_phases(model, rates))
        self.assertEqual(before[0]["residual_capacity"], "-10")

    def test_baseline_that_already_includes_allocations_is_rejected(self):
        model = fixture()
        model["assets"][0]["baseline_includes_modelled_allocations"] = True
        with self.assertRaisesRegex(ValueError, "reconcile"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})

    def test_inconsistent_baseline_headroom_is_rejected(self):
        model = fixture()
        model["assets"][0]["baseline_headroom"] = "19"
        with self.assertRaisesRegex(ValueError, "Inconsistent baseline headroom"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})

    def test_recorded_dates_and_commitment_status_are_validated(self):
        model = fixture()
        model["assets"][0]["baseline_date"] = "yesterday"
        with self.assertRaisesRegex(ValueError, "Invalid baseline date"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})

        model = fixture()
        model["interventions"] = [intervention(commitment_status="APPROVED")]
        with self.assertRaisesRegex(ValueError, "Invalid commitment status"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})

    def test_evidence_references_must_be_id_lists(self):
        model = fixture()
        model["links"][0]["evidence_ids"] = "synthetic"
        with self.assertRaisesRegex(ValueError, "requires evidence"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})

    def test_phase_without_receiving_asset_link_keeps_asset_scenario_partial(self):
        model = fixture()
        model["phases"] = [{"phase_id": "C1", "allocation_id": "C", "homes": "1",
                            "occupation_date": "2030-01-01", "evidence_ids": ["synthetic"]}]
        validate_model(model, {"A": {}, "B": {}, "C": {}}, {"synthetic"})
        row = sequence_phases(model, {})[0]
        self.assertEqual(row["unassigned_phased_allocation_ids"], "C")
        self.assertEqual(row["status"], "PARTIAL MODELLED CAPACITY")
        self.assertEqual(row["capacity_assessment_basis"], "UNASSIGNED_PHASED_DEMAND")

    def test_dated_capacity_requires_an_active_period(self):
        model = fixture()
        model["phases"] = [{"phase_id": "A1", "allocation_id": "A", "homes": "10",
                            "occupation_date": "2030-01-01", "evidence_ids": ["synthetic"]}]
        model["capacity_periods"] = []
        row = sequence_phases(model, {("A", "primary"): Decimal(1)})[0]
        self.assertEqual(row["baseline_availability_status"], "CAPACITY_PERIOD_NOT_SUPPLIED")
        self.assertEqual(row["residual_capacity_exact"], "")

    def test_provisional_link_suppresses_dated_headroom(self):
        model = fixture()
        model["links"][0]["confidence"] = "PROVISIONAL"
        model["phases"] = [{"phase_id": "A1", "allocation_id": "A", "homes": "10",
                            "occupation_date": "2030-01-01", "evidence_ids": ["synthetic"]}]
        row = sequence_phases(model, {("A", "primary"): Decimal(1)})[0]
        self.assertEqual(row["capacity_assessment_basis"], "ASSET_MAPPING_UNCERTAIN")
        self.assertEqual(row["residual_capacity_exact"], "")

    def test_negative_and_nonfinite_numbers_fail(self):
        model = fixture()
        model["assets"][0]["baseline_capacity"] = "-1"
        with self.assertRaisesRegex(ValueError, "Negative"):
            validate_model(model, {"A": {}, "B": {}}, {"synthetic"})
        with self.assertRaises(ValueError):
            headroom({**fixture()["assets"][0], "baseline_capacity": "NaN"})


if __name__ == "__main__":
    unittest.main()
