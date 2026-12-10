"""The workspace initializer and source integrity check are usable together."""

from __future__ import annotations

import hashlib
import json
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


if __name__ == "__main__":
    unittest.main()
