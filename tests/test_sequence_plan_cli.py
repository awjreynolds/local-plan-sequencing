from __future__ import annotations

import copy
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from sequence_plan import load_scenario, run  # noqa: E402


class SequencePlanTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "examples/synthetic-sequencing/plan.json").read_text())

    def execute(self, scenario: dict) -> dict:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            input_path = base / "plan.json"
            input_path.write_text(json.dumps(scenario))
            result = run(input_path, base / "result")
            self.assertTrue((base / "result/result.json").exists())
            self.assertTrue((base / "result/action-queue.csv").exists())
            self.assertTrue((base / "result/evidence.json").exists())
            self.assertTrue((base / "result/site-dependencies.csv").exists())
            self.assertTrue((base / "result/site-phase-summary.csv").exists())
            return result

    def test_shared_asset_breaches_before_late_upgrade(self):
        result = self.execute(self.fixture)
        self.assertEqual(len(result["assets"]), 1)
        self.assertEqual(result["assets"][0]["allocation_ids"], "A;B")
        self.assertEqual({row["linked_asset_ids"] for row in result["site_dependencies"]}, {"school"})
        self.assertEqual(result["assets"][0]["residual_capacity_exact_min"], "9")
        timeline = {row["occupation_date"]: row for row in result["timeline"]}
        self.assertEqual(timeline["2030-01-01"]["residual_capacity_exact"], "5")
        self.assertEqual(timeline["2032-01-01"]["residual_capacity_exact"], "-10")
        self.assertEqual(timeline["2033-01-01"]["residual_capacity_exact"], "10")
        self.assertEqual(timeline["2034-01-01"]["residual_capacity_exact"], "9")
        actions = {row["action"] for row in result["actions"]}
        self.assertIn("RESOLVE_DATED_BREACH", actions)
        self.assertNotIn("PLAN_CAPACITY_RESPONSE", actions)
        self.assertEqual(result["actions"][0]["triage_tier"], 1)
        self.assertEqual(result["actions"][0]["affected_allocations"], "A;B")
        self.assertEqual(result["actions"][0]["first_assessed_date"], "2032-01-01")

    def test_dated_unknown_precedes_undated_gaps(self):
        plan = copy.deepcopy(self.fixture)
        plan["model"]["capacity_periods"][0]["baseline_load"] = ""
        result = self.execute(plan)
        self.assertEqual(result["actions"][0]["action"], "RESOLVE_DATED_UNKNOWN")
        self.assertEqual(result["actions"][0]["triage_tier"], 2)
        self.assertEqual(result["actions"][0]["first_assessed_date"], "2030-01-01")
        self.assertTrue(all(row["triage_tier"] == 4 for row in result["actions"][1:]))

    def test_unassessed_site_needs_explicit_reviewed_scope(self):
        plan = copy.deepcopy(self.fixture)
        plan["allocations"].append({"allocation_id": "C", "homes_max": ""})
        result = self.execute(plan)
        self.assertIn(("C", "ASSESS_ALLOCATION_SCOPE"),
                      {(row["target_id"], row["action"]) for row in result["actions"]})
        plan["allocations"][-1].update({"assessment_status": "NON_DWELLING_REVIEWED",
                                         "evidence_ids": ["synthetic"]})
        result = self.execute(plan)
        self.assertIn(("C", "REVIEW_QUALITATIVE_DEPENDENCY"),
                      {(row["target_id"], row["action"]) for row in result["actions"]})
        plan["allocations"][-1]["qualitative_dependencies"] = [
            {"infrastructure_type": "school", "summary": "School site is a shared project",
             "evidence_ids": ["synthetic"]}
        ]
        result = self.execute(plan)
        self.assertNotIn("C", {row["target_id"] for row in result["actions"]})
        self.assertEqual(result["allocations"][-1]["qualitative_dependencies"][0]["summary"],
                         "School site is a shared project")
        site = next(row for row in result["site_dependencies"] if row["allocation_id"] == "C")
        self.assertEqual(site["qualitative_summary"], "School site is a shared project")
        self.assertEqual(site["evidence_ids"], "synthetic")

    def test_intervention_without_capacity_figure_needs_verification(self):
        plan = copy.deepcopy(self.fixture)
        plan["model"]["interventions"][0]["capacity_increase"] = ""
        result = self.execute(plan)
        self.assertIn("VERIFY_INTERVENTION", {row["action"] for row in result["actions"]})
        self.assertEqual(result["assets"][0]["committed_capacity_increase_exact"], "0")

    def test_qualitative_asset_relationship_is_visible_without_numeric_link(self):
        plan = copy.deepcopy(self.fixture)
        plan["model"]["assets"].append({
            "asset_id": "bus", "receiving_asset": "Synthetic bus service",
            "infrastructure_type": "transport", "unit": "NO_COMPOSITE_CAPACITY_UNIT",
            "baseline_capacity": "", "baseline_load": "", "background_reservation": "",
            "confidence": "UNKNOWN", "related_allocation_ids": ["A", "B"],
            "evidence_ids": ["synthetic"],
        })
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            input_path = base / "plan.json"
            input_path.write_text(json.dumps(plan))
            result = run(input_path, base / "result")
            actions = [row for row in result["actions"] if row["target_id"] == "bus"]
            self.assertEqual(actions[0]["action"], "REVIEW_RELATED_ASSET")
            self.assertEqual(actions[0]["affected_allocations"], "A;B")
            with (base / "result/asset-capacity.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            bus = next(row for row in rows if row["asset_id"] == "bus")
            self.assertEqual(bus["related_allocation_ids"], "A;B")
            self.assertEqual(bus["constraint_status"], "CAPACITY UNKNOWN")
            related_rows = [row for row in result["site_dependencies"]
                            if row["infrastructure_type"] == "transport"]
            self.assertEqual({row["allocation_id"] for row in related_rows}, {"A", "B"})
            self.assertEqual({row["related_asset_ids"] for row in related_rows}, {"bus"})

    def test_banes_site_table_preserves_unassigned_sewage_and_shared_school(self):
        case = ROOT / "cases/banes/inputs/plan.json"
        self.assertTrue(case.exists())
        with tempfile.TemporaryDirectory() as directory:
            result = run(case, Path(directory) / "result")
        rows = {(row["allocation_id"], row["infrastructure_type"]): row
                for row in result["site_dependencies"]}
        sewage = rows[("5.6", "wastewater_treatment")]
        self.assertEqual(sewage["linked_asset_ids"], "")
        self.assertEqual(sewage["unassigned_share"], "1")
        self.assertEqual(sewage["dependency_status"], "UNASSIGNED_RECEIVING_ASSET")
        self.assertEqual(rows[("5.6", "primary")]["linked_asset_ids"], "st-marys-timsbury-primary")
        self.assertEqual(rows[("5.7", "primary")]["linked_asset_ids"], "st-marys-timsbury-primary")

    def test_unknown_mapping_and_missing_phases_remain_unresolved(self):
        plan = copy.deepcopy(self.fixture)
        plan["model"]["assets"][0]["baseline_load"] = ""
        plan["model"]["links"][0]["confidence"] = "INFERRED"
        plan["model"]["phases"] = []
        plan["model"]["interventions"][0]["funding_status"] = "UNFUNDED"
        plan["model"]["interventions"][0]["delivery_date"] = ""
        result = self.execute(plan)
        self.assertEqual(result["timeline"], [])
        self.assertEqual(result["assets"][0]["constraint_status"], "CAPACITY UNKNOWN")
        actions = {row["action"] for row in result["actions"]}
        self.assertTrue({"CONFIRM_ASSET_MAPPING", "ESTABLISH_RECONCILED_HEADROOM",
                         "SUPPLY_OCCUPATION_PHASES", "VERIFY_INTERVENTION"} <= actions)
        self.assertEqual(result["requirements"][0]["first_modelled_uncovered_date"], "")

    def test_excess_shared_asset_shares_fail(self):
        plan = copy.deepcopy(self.fixture)
        duplicate = dict(plan["model"]["links"][0])
        duplicate["asset_id"] = "school-two"
        plan["model"]["assets"].append({**plan["model"]["assets"][0], "asset_id": "school-two"})
        plan["model"]["links"].append(duplicate)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "shares exceed one"):
                load_scenario(path)

    def test_one_site_without_phases_or_rate_gets_its_own_action(self):
        plan = copy.deepcopy(self.fixture)
        plan["model"]["phases"] = plan["model"]["phases"][:1]
        plan["rates"] = plan["rates"][:1]
        result = self.execute(plan)
        self.assertIn(("B", "SUPPLY_OCCUPATION_PHASES"),
                      {(row["target_id"], row["action"]) for row in result["actions"]})
        plan["model"]["phases"] = self.fixture["model"]["phases"]
        result = self.execute(plan)
        self.assertIn(("B", "SUPPLY_DEMAND_RATE"),
                      {(row["target_id"], row["action"]) for row in result["actions"]})

    def test_missing_evidence_reference_fails(self):
        plan = copy.deepcopy(self.fixture)
        plan["demands"][0]["evidence_ids"] = ["missing"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "unknown evidence"):
                load_scenario(path)

    def test_unlinked_phase_generates_site_action_and_partial_asset_result(self):
        plan = copy.deepcopy(self.fixture)
        plan["allocations"].append({"allocation_id": "C", "name": "Unlinked site", "homes_max": "2"})
        plan["model"]["phases"] = plan["model"]["phases"][:1]
        plan["model"]["phases"].append({"phase_id": "C-1", "allocation_id": "C", "homes": "1",
                                        "occupation_date": "2030-01-01",
                                        "date_basis": "SCENARIO_ASSUMPTION",
                                        "date_assumption": "Illustrative first occupation",
                                        "evidence_ids": ["synthetic"]})
        result = self.execute(plan)
        self.assertIn(("C", "UNTESTED_PHASE"),
                      {(row["target_id"], row["action"]) for row in result["actions"]})
        self.assertEqual(result["timeline"][0]["status"], "PARTIAL MODELLED CAPACITY")
        self.assertEqual(result["requirements"][0]["dated_status"], "PARTIAL PHASED DEMAND SCENARIO")
        site = next(row for row in result["site_phase_summary"] if row["allocation_id"] == "C")
        self.assertEqual(site["phase_assessment"], "PHASE_RECEIVING_ASSET_UNRESOLVED")

    def test_provisional_link_queues_mapping_confirmation(self):
        plan = copy.deepcopy(self.fixture)
        plan["model"]["links"][0]["confidence"] = "PROVISIONAL"
        result = self.execute(plan)
        self.assertEqual(result["assets"][0]["assessed_headroom_exact"], "")
        self.assertEqual(result["timeline"][0]["residual_capacity_exact"], "")
        self.assertIn("CONFIRM_ASSET_MAPPING", {row["action"] for row in result["actions"]})

    def test_rate_evidence_reaches_dated_breach_action(self):
        plan = copy.deepcopy(self.fixture)
        plan["evidence"].append({"evidence_id": "rate-proof", "source_ref": "Synthetic rate source"})
        plan["rates"][0]["evidence_ids"] = ["rate-proof"]
        result = self.execute(plan)
        breach = next(row for row in result["actions"] if row["action"] == "RESOLVE_DATED_BREACH")
        self.assertIn("rate-proof", breach["evidence_ids"].split(";"))
        self.assertIn("rate-proof", result["timeline"][0]["evidence_ids"].split(";"))

    def test_qualitative_occupation_trigger_blocks_site_phase(self):
        plan = copy.deepcopy(self.fixture)
        plan["allocations"][0]["qualitative_dependencies"] = [{
            "infrastructure_type": "transport", "summary": "Bridge needed",
            "occupation_trigger": "Bridge required before first occupation",
            "responsible_body": "Highway authority", "closure_condition": "Bridge open to traffic",
            "evidence_ids": ["synthetic"]}]
        result = self.execute(plan)
        trigger = next(row for row in result["actions"] if row["action"] == "RESOLVE_QUALITATIVE_TRIGGER")
        self.assertEqual(trigger["target_id"], "A")
        self.assertEqual(trigger["responsible_body"], "Highway authority")
        self.assertEqual(trigger["closure_condition"], "Bridge open to traffic")
        self.assertEqual(trigger["evidence_ids"], "synthetic")
        site = next(row for row in result["site_phase_summary"] if row["allocation_id"] == "A")
        self.assertEqual(site["phase_assessment"], "QUALITATIVE_OCCUPATION_TRIGGER_UNRESOLVED")
        self.assertEqual(site["trigger_owners"], "Highway authority")
        self.assertEqual(site["trigger_closure_conditions"], "Bridge open to traffic")

    def test_phase_date_basis_and_assumption_are_required(self):
        for change, message in [({"date_basis": None}, "date_basis"),
                                ({"date_basis": "SCENARIO_ASSUMPTION", "date_assumption": ""},
                                 "date_assumption")]:
            plan = copy.deepcopy(self.fixture)
            plan["model"]["phases"][0].update(change)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "plan.json"
                path.write_text(json.dumps(plan))
                with self.assertRaisesRegex(ValueError, message):
                    load_scenario(path)

    def test_assumption_evidence_uses_basis_without_source_ref(self):
        plan = copy.deepcopy(self.fixture)
        plan["evidence"].append({"evidence_id": "timing-assumption",
                                 "evidence_status": "ASSUMPTION",
                                 "basis": "Annual homes assigned to 1 April for this scenario"})
        plan["model"]["phases"][0]["evidence_ids"].append("timing-assumption")
        self.execute(plan)
        plan["evidence"][-1]["basis"] = ""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "needs basis"):
                load_scenario(path)


if __name__ == "__main__":
    unittest.main()
