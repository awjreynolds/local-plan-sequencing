"""Build the current allocation inventory from the reviewed publication quantities.

The typed quantities remain authoritative. The small dwelling-model projection is
an explicitly qualified scenario, not a housing trajectory or capacity finding.
"""
from __future__ import annotations

import hashlib
import json
import csv
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/consultation-2026-09-18"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_review_binding(records: list, review_path: Path | None = None) -> dict:
    path = review_path or ROOT / "research/launch-2026-09-18/published-inventory-independent-review.json"
    if not path.exists():
        return {}
    review = json.loads(path.read_text())
    records_sha = hashlib.sha256(json.dumps(records, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    if not str(review.get("verdict", "")).startswith("PASS") or review.get("records_sha256") != records_sha:
        return {}
    return {"review_status": "BOUNDED_INDEPENDENT_PROJECTION_REVIEW_PASSED",
            "independent_review": {"path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                                   "sha256": sha(path), "records_sha256": records_sha}}


def dwelling_projection(record: dict, excluded: dict) -> dict:
    policy = record["policy_id"]
    if policy in excluded:
        return {"included": False, "expression": "unquantified",
                "status": excluded[policy]["scope_status"],
                "basis": excluded[policy]["reason"], "quantity_ids": []}
    if policy == "2.1":
        return {"included": True, "expression": ">=70", "status": "MINIMUM_COMPONENT_ONLY",
                "basis": "Minimum 70 residential units at Bath Quays North. The around-60-flat Bath College component is conditional and is retained separately, not added to the minimum. No finite whole-policy upper bound is established.",
                "quantity_ids": ["current-3"], "excluded_conditional_quantity_ids": ["current-4"]}
    if policy in {"2.2", "2.3"}:
        return {"included": True, "expression": "unquantified", "status": "COMPONENTS_REQUIRE_RECONCILIATION",
                "basis": {"2.2": "The over-500-unit Sydenham Park component is not a reconciled whole-policy C3 dwelling total; mixed residential uses and existing/committed components must remain distinct.",
                          "2.3": "The 176 dwellings are an approved, commenced subcomponent. They are not a quantified net additional whole-policy demand or a second demand credit; retained separately without treating them as a whole-policy lower bound."}[policy],
                "quantity_ids": []}
    if policy == "4.5":
        return {"included": True, "expression": "300 within B&NES", "status": "APPROXIMATE_BANES_COMPONENT_SCENARIO",
                "basis": "Around 300 homes is the B&NES component. The around-1,020-home cross-boundary whole site is retained separately and is not added again. The numerical scenario is not a minimum or maximum.",
                "quantity_ids": ["current-1"]}
    quantities = [q for q in record["current_quantities"]
                  if q["unit"] == "homes" and "whole allocation" in q["component"]
                  and "initial" not in q["component"]]
    if quantities:
        if len(quantities) != 1:
            raise ValueError(f"Ambiguous whole-allocation dwelling projection: {policy}")
        q = quantities[0]
        value = q["value"]
        expression = "-".join(str(v) for v in value) if isinstance(value, list) else str(value)
        return {"included": True, "expression": expression,
                "status": "APPROXIMATE_RANGE_SCENARIO" if isinstance(value, list) else "APPROXIMATE_NOMINAL_SCENARIO",
                "basis": "The published around quantity is used only as an illustrative dwelling-demand scenario. Its numerical endpoints are not proven minimum/maximum capacity, delivery or net additional supply. Named phases remain components of this total.",
                "quantity_ids": [q["quantity_id"]]}
    return {"included": True, "expression": "unquantified",
            "status": "CONDITIONAL_RESIDENTIAL_EXCEPTION" if policy == "2.7" else "UNQUANTIFIED_RESIDENTIAL_OR_MIXED_USE",
            "basis": "No reconciled C3 dwelling quantity is established by the reviewed policy. Unknown demand is retained, not replaced by zero. Employment, PBSA and other development quantities are retained in their own units.",
            "quantity_ids": []}


def main() -> None:
    quantities_path = DATA / "topic-reviews/hra-current-policy-quantities.json"
    mapped_path = DATA / "mapped-sites.json"
    exclusions_path = ROOT / "data/infrastructure/scope-exclusions.json"
    quantities = json.loads(quantities_path.read_text())
    mapped = {r["policy_id"]: r for r in json.loads(mapped_path.read_text())["sites"]}
    excluded = {r["policy"]: r for r in json.loads(exclusions_path.read_text())}
    records = []
    for r in sorted(quantities["records"], key=lambda r: tuple(map(int, r["policy_id"].split(".")))):
        source = r["current_source"]
        if sha(ROOT / source["document"]) != source["sha256"]:
            raise ValueError(f"Current policy source changed: {r['policy_id']}")
        m = mapped.get(r["policy_id"])
        records.append({"policy": r["policy_id"], "site": r["current_title"],
                        "area": {"2": "Bath", "3": "Keynsham and northern corridor", "4": "Somer Valley", "5": "Rural areas"}[r["policy_id"].split(".")[0]],
                        "policy_source": source,
                        "published_quantities": r["current_quantities"],
                        "quantity_note": r["current_quantity_note"],
                        "dwelling_model": dwelling_projection(r, excluded),
                        "geometry": {"status": "PUBLISHED_KMZ_POLYGON" if m else "NO_NUMBERED_ALLOCATION_POLYGON_IN_PUBLISHED_KMZ",
                                     "source_path": m["source_path"] if m else None,
                                     "source_sha256": m["source_sha256"] if m else None,
                                     "policy_id": r["policy_id"],
                                     "locator": m["locator"] if m else "Policy 4.10 requires a separately verified town-centre boundary; no point or proxy is inferred."}})
    if len(records) != 58 or len(mapped) != 57 or sum(r["dwelling_model"]["included"] for r in records) != 51:
        raise ValueError("Published allocation scope changed; review before regenerating")
    result = {"schema_version": "1.0", "evidence_date": "2026-09-18",
              "baseline": "Published current area policies; no pre-launch geometry or quantities",
              "review_status": "PENDING_INDEPENDENT_PROJECTION_REVIEW",
              "method": "Retain all source-bound current quantities and units; separately identify a qualified 51-policy dwelling-scope inventory containing numerical and unquantified records and 57 published mapped policies. These scopes are not interchangeable. Unknown demand is not zero; application-stage and conditional components are not automatically additional.",
              "inputs": [{"path": str(p.relative_to(ROOT)), "sha256": sha(p)} for p in (quantities_path, mapped_path, exclusions_path)],
              "records": records}
    result.update(independent_review_binding(records))
    (DATA / "published-allocation-inventory.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(f"Built {len(records)} published policies: 57 mapped; 51 dwelling-model scope; {result['review_status']}.")


def export_csv() -> None:
    """Export mapped connectivity scope without modifying the typed inventory."""
    path = DATA / "published-allocation-inventory.json"
    payload = json.loads(path.read_text())
    records = payload["records"]
    rows = []
    for record in records:
        geometry = record["geometry"]
        if geometry["status"] != "PUBLISHED_KMZ_POLYGON":
            continue
        source, model = record["policy_source"], record["dwelling_model"]
        if sha(ROOT / geometry["source_path"]) != geometry["source_sha256"]:
            raise ValueError("Published geometry source changed")
        if sha(ROOT / source["document"]) != source["sha256"]:
            raise ValueError("Published policy source changed")
        rows.append({
            "policy": record["policy"], "site": record["site"], "area": record["area"],
            "homes": model["expression"], "dwelling_model_included": str(model["included"]).lower(),
            "dwelling_projection_status": model["status"], "dwelling_projection_basis": model["basis"],
            "published_quantity_summary": "; ".join(q["raw_quote"] + " [" + q["component"] + "]" for q in record["published_quantities"]),
            "geometry_source": "published_kmz", "geometry_refs": record["policy"],
            "geometry_path": geometry["source_path"], "geometry_sha256": geometry["source_sha256"],
            "geometry_member": "doc.kml", "geometry_locator": geometry["locator"],
            "geometry_quality": "Published allocation polygon; not developable envelope, access point or infrastructure catchment",
            "policy_physical_pages": ";".join(map(str, source["physical_pdf_pages"])),
            "policy_source_url": source["url"], "policy_source_sha256": source["sha256"],
            "policy_source_path": source["document"], "typed_inventory_sha256": sha(path),
        })
    if len(records) != 58 or len(rows) != 57 or {r["policy"] for r in records} - {r["policy"] for r in rows} != {"4.10"}:
        raise ValueError("Published connectivity scope changed")
    target = ROOT / "data/allocations.csv"
    with target.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Exported 57 mapped policies; typed inventory unchanged; 4.10 explicitly unmapped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-csv", action="store_true", help="Read existing typed inventory; do not regenerate it")
    args = parser.parse_args()
    export_csv() if args.export_csv else main()
