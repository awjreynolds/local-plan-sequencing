"""Release contract for the qualified B&NES worked case."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from infrastructure_model import aggregate_assets, sequence_phases, validate_model


class BanesExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = json.loads((ROOT / "cases/banes/inputs/plan.json").read_text())

    def test_full_policy_scope_and_evidence_references(self):
        case = self.case
        allocations = {row["allocation_id"]: row for row in case["allocations"]}
        evidence_ids = {row["evidence_id"] for row in case["evidence"]}
        self.assertEqual(len(allocations), 58)
        self.assertEqual(sum(bool(row["dwelling_scope_included"]) for row in allocations.values()), 51)
        excluded = [row for row in allocations.values() if not row["dwelling_scope_included"]]
        self.assertEqual(len(excluded), 7)
        self.assertTrue(all(row["assessment_status"] == "NON_DWELLING_REVIEWED"
                            and set(row["evidence_ids"]) <= evidence_ids for row in excluded))
        self.assertTrue(all(row["assessment_status"] == "IN_SCOPE"
                            for row in allocations.values() if row["dwelling_scope_included"]))
        self.assertEqual(len(case["demands"]), 969)
        self.assertEqual(len(case["model"]["links"]), 38)
        self.assertTrue(all(row["source_ref"] for row in case["evidence"]))
        validate_model(case["model"], allocations, evidence_ids)

    def test_unresolved_capacity_does_not_create_a_sequence(self):
        case = self.case
        assets = aggregate_assets(case["model"], case["demands"])
        self.assertEqual(len(assets), 16)
        self.assertTrue(all(row["constraint_status"] == "CAPACITY UNKNOWN" for row in assets))
        rates = {(row["allocation_id"], row["infrastructure_type"]): row["per_home"] or None
                 for row in case["rates"]}
        self.assertEqual(sequence_phases(case["model"], rates), [])


if __name__ == "__main__":
    unittest.main()
