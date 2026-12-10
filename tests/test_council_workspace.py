"""The workspace initializer and source integrity check are usable together."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_council import check_council
from init_council import init_council
from register_sources import register_sources


class CouncilWorkspaceTests(unittest.TestCase):
    def test_new_case_has_valid_empty_workspace_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("westshire", "Westshire Council", Path(directory))
            count, errors = check_council(case)
            self.assertEqual((count, errors), (0, []))
            self.assertEqual(json.loads((case / "case.json").read_text())["name"], "Westshire Council")
            self.assertIn("source manifest has no retained originals", check_council(case, True)[1])
            with self.assertRaises(FileExistsError):
                init_council("westshire", "Changed", Path(directory))

    def test_source_hash_change_and_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("eastvale", "Eastvale", Path(directory))
            source_path = case / "sources" / "plan.pdf"
            source_path.write_bytes(b"original document")
            manifest_path = case / "evidence" / "source-manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["sources"] = [{
                "source_id": "plan-v1", "path": "sources/plan.pdf",
                "sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
                "source_date": "2026-01-01", "url": "https://example.org/plan.pdf",
            }]
            manifest_path.write_text(json.dumps(manifest))
            self.assertEqual(check_council(case, True), (1, []))
            source_path.write_bytes(b"replaced document")
            self.assertTrue(any("SHA-256 mismatch" in error for error in check_council(case)[1]))
            manifest["sources"][0]["path"] = "sources/../../outside.pdf"
            manifest_path.write_text(json.dumps(manifest))
            self.assertTrue(any("path must stay" in error for error in check_council(case)[1]))

    def test_bad_slug_and_duplicate_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                init_council("../another", "Another", Path(directory))
            case = init_council("north-borough", "North Borough", Path(directory))
            source_path = case / "sources" / "a.txt"
            source_path.write_text("a")
            row = {"source_id": "a", "path": "sources/a.txt",
                   "sha256": hashlib.sha256(b"a").hexdigest()}
            manifest_path = case / "evidence" / "source-manifest.json"
            manifest_path.write_text(json.dumps({"schema_version": 1, "sources": [row, row]}))
            self.assertTrue(any("duplicate source_id" in error for error in check_council(case)[1]))

    def test_drop_register_check_and_preserve_existing_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("river-city", "River City", Path(directory))
            nested = case / "sources" / "transport"
            nested.mkdir()
            (nested / "map.geojson").write_text('{"type":"FeatureCollection","features":[]}')
            (case / "sources" / "plan.pdf").write_bytes(b"plan version 1")
            errors = check_council(case)[1]
            self.assertEqual(sum("unregistered original source" in e for e in errors), 2)
            self.assertEqual(register_sources(case), ["sources/plan.pdf", "sources/transport/map.geojson"])
            self.assertEqual(check_council(case, True), (2, []))
            manifest_path = case / "evidence" / "source-manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["sources"][0]["source_date"] = "2026-01-01"
            manifest_path.write_text(json.dumps(manifest))
            self.assertEqual(register_sources(case), [])
            self.assertEqual(json.loads(manifest_path.read_text())["sources"][0]["source_date"], "2026-01-01")
            (case / "sources" / "plan.pdf").write_bytes(b"plan version 2")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                register_sources(case)

    def test_local_evidence_reference_must_match_registered_source(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("north-town", "North Town", Path(directory))
            plan_path = case / "inputs" / "plan.json"
            plan = json.loads(plan_path.read_text())
            plan["evidence"] = [{"evidence_id": "plan-p1", "source_ref": "sources/plan.pdf",
                                  "source_id": "plan-original"}]
            plan_path.write_text(json.dumps(plan))
            self.assertTrue(any("cites unregistered source" in e for e in check_council(case)[1]))
            (case / "sources" / "plan.pdf").write_bytes(b"plan")
            register_sources(case)
            self.assertTrue(any("source_id does not match" in e for e in check_council(case)[1]))
            manifest = json.loads((case / "evidence" / "source-manifest.json").read_text())
            plan["evidence"][0]["source_id"] = manifest["sources"][0]["source_id"]
            plan_path.write_text(json.dumps(plan))
            self.assertEqual(check_council(case), (1, []))

    def test_reviewed_case_rejects_unbound_and_unclassified_claims(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("new-council", "New Council", Path(directory))
            (case / "sources" / "real.txt").write_text("Published allocation")
            register_sources(case)
            manifest = json.loads((case / "evidence" / "source-manifest.json").read_text())
            source_id = manifest["sources"][0]["source_id"]
            plan_path = case / "inputs" / "plan.json"
            plan = json.loads(plan_path.read_text())
            plan["allocations"] = [{"allocation_id": "A"}]
            plan["evidence"] = [{"evidence_id": "claim", "source_ref": "missing.pdf",
                                  "source_id": source_id, "source_page": "line 1"}]
            plan_path.write_text(json.dumps(plan))
            self.assertEqual(check_council(case, True), (1, []))
            self.assertTrue(any("explicit evidence_status" in e for e in check_council(case, source_bound=True)[1]))
            plan["evidence"][0]["evidence_status"] = "RETAINED_ORIGINAL"
            plan_path.write_text(json.dumps(plan))
            self.assertTrue(any("exact registered" in e for e in check_council(case, source_bound=True)[1]))
            plan["evidence"][0]["evidence_status"] = "ASSUMPTION"
            plan["evidence"][0]["basis"] = "Training-only scenario"
            plan_path.write_text(json.dumps(plan))
            self.assertTrue(any("must not cite" in e for e in check_council(case, source_bound=True)[1]))

    def test_reviewed_case_accepts_bound_original_and_classified_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("reviewed-council", "Reviewed Council", Path(directory))
            (case / "sources" / "plan.txt").write_text("Allocation A")
            register_sources(case)
            manifest = json.loads((case / "evidence" / "source-manifest.json").read_text())
            source_id = manifest["sources"][0]["source_id"]
            plan_path = case / "inputs" / "plan.json"
            plan = json.loads(plan_path.read_text())
            plan["allocations"] = [{"allocation_id": "A", "evidence_ids": ["policy"]}]
            plan["evidence"] = [
                {"evidence_id": "policy", "evidence_status": "RETAINED_ORIGINAL",
                 "source_ref": "sources/plan.txt", "source_id": source_id, "source_page": "line 1"},
                {"evidence_id": "capacity-gap", "evidence_status": "UNKNOWN",
                 "basis": "No provider capacity statement supplied"},
            ]
            plan_path.write_text(json.dumps(plan))
            (case / "inputs" / "site-inventory.json").write_text(json.dumps({
                "schema_version": 1, "sites": [{"allocation_id": "A", "name": "Test site", "evidence_ids": ["policy"]}],
            }))
            (case / "evidence" / "claim-ledger.json").write_text(json.dumps({
                "schema_version": 1, "claims": [{"evidence_id": "policy", "source_id": source_id,
                    "source_page": "line 1", "quote": "Allocation A", "interpretation": "One site"}],
            }))
            self.assertEqual(check_council(case, source_bound=True), (1, []))

    def test_fictional_officer_case_is_bound_and_detects_inventory_drift(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "officer-mini-case"
        self.assertEqual(check_council(example, source_bound=True), (2, []))
        with tempfile.TemporaryDirectory() as directory:
            case = Path(directory) / "officer-mini-case"
            shutil.copytree(example, case)
            inventory_path = case / "inputs" / "site-inventory.json"
            inventory = json.loads(inventory_path.read_text())
            inventory["sites"].pop()
            inventory_path.write_text(json.dumps(inventory))
            self.assertTrue(any("allocation IDs differ" in e
                                for e in check_council(case, source_bound=True)[1]))

    def test_claim_ledger_needs_matching_nonempty_locator(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "officer-mini-case"
        with tempfile.TemporaryDirectory() as directory:
            case = Path(directory) / "officer-mini-case"
            shutil.copytree(example, case)
            ledger_path = case / "evidence" / "claim-ledger.json"
            ledger = json.loads(ledger_path.read_text())
            ledger["claims"][0]["source_page"] = "line 999"
            ledger_path.write_text(json.dumps(ledger))
            self.assertTrue(any("source locator differs" in error
                                for error in check_council(case, source_bound=True)[1]))
            del ledger["claims"][0]["source_page"]
            ledger_path.write_text(json.dumps(ledger))
            self.assertTrue(any("source locator differs" in error
                                for error in check_council(case, source_bound=True)[1]))

    def test_external_reviewed_evidence_has_explicit_url_hash_and_date(self):
        with tempfile.TemporaryDirectory() as directory:
            case = init_council("external-town", "External Town", Path(directory))
            plan_path = case / "inputs" / "plan.json"
            plan = json.loads(plan_path.read_text())
            plan["allocations"] = [{"allocation_id": "A", "evidence_ids": ["policy"]}]
            evidence = {"evidence_id": "policy", "evidence_status": "EXTERNAL_REVIEWED",
                        "source_id": "public-plan", "source_ref": "https://example.org/policy.pdf",
                        "source_page": "page 2", "source_sha256": "a" * 64,
                        "retrieved_date": "2026-01-01"}
            plan["evidence"] = [evidence]
            plan_path.write_text(json.dumps(plan))
            (case / "inputs" / "site-inventory.json").write_text(json.dumps({
                "sites": [{"allocation_id": "A", "evidence_ids": ["policy"]}],
            }))
            (case / "evidence" / "claim-ledger.json").write_text(json.dumps({
                "claims": [{"evidence_id": "policy", "source_id": "public-plan", "source_page": "page 2",
                            "quote": "Fictional policy", "interpretation": "One allocation"}],
            }))
            self.assertEqual(check_council(case, source_bound=True), (0, []))
            evidence["source_ref"] = "missing.pdf"
            plan_path.write_text(json.dumps(plan))
            self.assertTrue(any("HTTPS public URL" in error
                                for error in check_council(case, source_bound=True)[1]))

    def test_fictional_officer_case_runs_with_unresolved_trigger(self):
        root = Path(__file__).resolve().parents[1]
        case = root / "examples" / "officer-mini-case"
        with tempfile.TemporaryDirectory() as directory:
            run = subprocess.run([
                sys.executable, str(root / "scripts" / "sequence_plan.py"),
                "--input", str(case / "inputs" / "plan.json"),
                "--output-dir", str(Path(directory) / "run"),
            ], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            import csv
            with (Path(directory) / "run" / "site-phase-summary.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            canal = next(row for row in rows if row["allocation_id"] == "B")
            self.assertIn("RESOLVE_QUALITATIVE_TRIGGER", canal["unresolved_actions"])
            mill_field = next(row for row in rows if row["allocation_id"] == "A")
            self.assertEqual(mill_field["phase_assessment"], "MODELLED_CAPACITY_BREACH")


if __name__ == "__main__":
    unittest.main()
