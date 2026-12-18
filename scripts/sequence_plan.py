"""Run a source-referenced local-plan capacity and phase scenario.

The input is a reviewed scenario, not a policy extractor or site-selection model.
No capacity is inferred from a missing value, tentative asset link, or proposal.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from infrastructure_common import number, write_csv, write_json
from infrastructure_model import (
    aggregate_assets,
    demand_bounds,
    sequence_phases,
    validate_model,
)
from infrastructure_requirements import capacity_requirements


ASSET_FIELDS = [
    "asset_id", "receiving_asset", "infrastructure_type", "unit", "allocation_ids",
    "related_allocation_ids",
    "additional_demand_min", "additional_demand_max", "assessed_headroom_exact",
    "committed_capacity_increase", "residual_capacity_min", "residual_capacity_max",
    "constraint_status", "capacity_assessment_basis", "confidence", "mapping_confidence",
    "evidence_ids",
]
TIMELINE_FIELDS = [
    "occupation_date", "asset_id", "occupied_homes", "cumulative_demand", "unit",
    "capacity_increase_available_by_date", "residual_capacity", "status",
    "capacity_assessment_basis", "baseline_availability_status", "capacity_period_id",
    "unassigned_phased_allocation_ids", "evidence_ids",
]
ACTION_FIELDS = [
    "triage_tier", "triage_basis", "target_kind", "target_id", "affected_allocations",
    "action", "reason", "first_assessed_date", "responsible_body", "closure_condition",
    "evidence_ids",
]
SITE_FIELDS = [
    "allocation_id", "site_name", "assessment_status", "infrastructure_type",
    "demand_min", "demand_max", "demand_unit", "linked_asset_ids",
    "link_confidence", "unassigned_share", "related_asset_ids",
    "qualitative_summary", "dependency_status", "evidence_ids",
]
SITE_PHASE_FIELDS = ["allocation_id", "site_name", "first_occupation_date",
                     "last_occupation_date", "phased_homes", "unphased_to_max",
                     "phase_assessment", "unresolved_actions", "trigger_owners",
                     "trigger_closure_conditions", "evidence_ids"]
TRIAGE = {
    "RESOLVE_DATED_BREACH": (1, "Negative residual at an assessed scenario event"),
    "RESOLVE_DATED_UNKNOWN": (2, "Capacity unresolved at an assessed occupation event"),
    "PLAN_CAPACITY_RESPONSE": (3, "Known lower-scenario static capacity shortfall"),
}


def _rows(value: object, label: str) -> list[dict]:
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise ValueError(f"{label} must be an array of objects")
    return value


def _unique(rows: list[dict], key: str, label: str) -> dict[str, dict]:
    indexed = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value:
            raise ValueError(f"{label} needs a nonempty {key}")
        if value in indexed:
            raise ValueError(f"Duplicate {label} {key}: {value}")
        indexed[value] = row
    return indexed


def _refs(row: dict, label: str, evidence_ids: set[str]) -> None:
    refs = row.get("evidence_ids")
    if not isinstance(refs, list) or not refs or not all(isinstance(ref, str) and ref for ref in refs):
        raise ValueError(f"{label} needs evidence_ids")
    missing = set(refs) - evidence_ids
    if missing:
        raise ValueError(f"{label} cites unknown evidence: {', '.join(sorted(missing))}")


def load_scenario(path: Path) -> tuple[dict, dict[str, dict], dict[tuple[str, str], Decimal | None]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("scenario_id"), str) or not data["scenario_id"]:
        raise ValueError("Input needs scenario_id")
    allocations = _unique(_rows(data.get("allocations"), "allocations"), "allocation_id", "allocation")
    if not allocations:
        raise ValueError("Input needs at least one allocation")
    evidence = _unique(_rows(data.get("evidence"), "evidence"), "evidence_id", "evidence")
    if not evidence:
        raise ValueError("Input needs evidence")
    for item in evidence.values():
        if item.get("evidence_status") in {"ASSUMPTION", "UNKNOWN"}:
            if not isinstance(item.get("basis"), str) or not item["basis"].strip():
                raise ValueError(f"Evidence {item['evidence_id']} needs basis")
            if item.get("source_ref") not in (None, ""):
                raise ValueError(f"Evidence {item['evidence_id']} assumption or unknown needs no source_ref")
        elif not item.get("source_ref"):
            raise ValueError(f"Evidence {item['evidence_id']} needs source_ref")
    evidence_ids = set(evidence)
    for allocation in allocations.values():
        status = allocation.get("assessment_status")
        if status not in (None, "IN_SCOPE", "NON_DWELLING_REVIEWED"):
            raise ValueError(f"Allocation {allocation['allocation_id']} has invalid assessment_status")
        if status == "NON_DWELLING_REVIEWED":
            _refs(allocation, f"Allocation {allocation['allocation_id']} scope", evidence_ids)
        for dependency in _rows(allocation.get("qualitative_dependencies", []),
                                f"Allocation {allocation['allocation_id']} qualitative_dependencies"):
            if not dependency.get("infrastructure_type") or not dependency.get("summary"):
                raise ValueError(f"Allocation {allocation['allocation_id']} has incomplete qualitative dependency")
            _refs(dependency, f"Allocation {allocation['allocation_id']} qualitative dependency", evidence_ids)
            if dependency.get("occupation_trigger"):
                status = dependency.get("trigger_status", "UNRESOLVED")
                if status not in {"UNRESOLVED", "SATISFIED"}:
                    raise ValueError("Qualitative trigger needs UNRESOLVED or SATISFIED status")
                if status == "UNRESOLVED" and not (dependency.get("responsible_body")
                                                   and dependency.get("closure_condition")):
                    raise ValueError("Unresolved qualitative trigger needs owner and closure condition")
                if status == "SATISFIED":
                    _refs({"evidence_ids": dependency.get("resolution_evidence_ids")},
                          "Satisfied qualitative trigger", evidence_ids)
    demands = _rows(data.get("demands"), "demands")
    _unique(demands, "demand_id", "demand")
    demand_pairs = set()
    for demand in demands:
        allocation = demand.get("allocation_id")
        kind = demand.get("infrastructure_type")
        if allocation not in allocations or not isinstance(kind, str) or not kind:
            raise ValueError(f"Demand {demand['demand_id']} needs a known allocation and infrastructure_type")
        pair = (allocation, kind)
        if pair in demand_pairs:
            raise ValueError(f"Duplicate demand allocation/type: {pair}")
        demand_pairs.add(pair)
        _refs(demand, f"Demand {demand['demand_id']}", evidence_ids)
    for allocation in allocations.values():
        if allocation.get("assessment_status") == "NON_DWELLING_REVIEWED" and any(
            pair[0] == allocation["allocation_id"] for pair in demand_pairs
        ):
            raise ValueError(f"Non-dwelling allocation has numeric demand: {allocation['allocation_id']}")
    model = data.get("model")
    if not isinstance(model, dict):
        raise ValueError("Input needs model")
    for field in ("assets", "links", "interventions", "phases", "capacity_periods"):
        model[field] = _rows(model.get(field, []), f"model.{field}")
        for row in model[field]:
            _refs(row, f"model.{field}", evidence_ids)
    validate_model(model, allocations, evidence_ids)
    for phase in model["phases"]:
        basis = phase.get("date_basis")
        if basis not in {"SOURCE_EXACT", "SCENARIO_ASSUMPTION"}:
            raise ValueError(f"Phase {phase.get('phase_id')} needs explicit date_basis")
        if basis == "SCENARIO_ASSUMPTION" and not phase.get("date_assumption"):
            raise ValueError(f"Phase {phase.get('phase_id')} needs date_assumption")
    rates: dict[tuple[str, str], Decimal | None] = {}
    for rate in _rows(data.get("rates", []), "rates"):
        pair = (rate.get("allocation_id"), rate.get("infrastructure_type"))
        if pair not in demand_pairs:
            raise ValueError(f"Rate has no matching demand: {pair}")
        if pair in rates:
            raise ValueError(f"Duplicate rate: {pair}")
        _refs(rate, f"Rate {pair}", evidence_ids)
        value = number(rate.get("per_home"))
        if value is not None and value < 0:
            raise ValueError(f"Negative rate: {pair}")
        rates[pair] = value
    # A partial trajectory need not meet the full demand minimum. Reject only
    # contradictions which no completion of the stated trajectory could fix.
    phased = defaultdict(Decimal)
    for phase in model["phases"]:
        phased[phase["allocation_id"]] += number(phase["homes"])
    for demand in demands:
        aid = demand["allocation_id"]
        rate = rates.get((aid, demand["infrastructure_type"]))
        if rate is None or not phased[aid]:
            continue
        lower, upper = demand_bounds(demand)
        maximum = number(allocations[aid].get("homes_max"))
        if ((upper is not None and phased[aid] * rate > upper)
                or (lower is not None and maximum is not None and maximum * rate < lower)):
            raise ValueError(f"Demand {demand['demand_id']} conflicts with per-home rate and housing bounds")
    return data, allocations, rates


def action_queue(data: dict, catchments: list[dict], timeline: list[dict], requirements: list[dict]) -> list[dict]:
    model = data["model"]
    queue: list[dict] = []
    seen: set[tuple[str, str, str, str, str, str]] = set()
    asset_allocations = defaultdict(set)
    for link in model["links"]:
        asset_allocations[link["asset_id"]].add(link["allocation_id"])
    for asset in model["assets"]:
        asset_allocations[asset["asset_id"]].update(asset.get("related_allocation_ids", []))
    linked_allocations = {link["allocation_id"] for link in model["links"]}

    def add(kind: str, target: str, action: str, reason: str, refs: str, day: str = "",
            owner: str = "", closure: str = "") -> None:
        trigger = action == "RESOLVE_QUALITATIVE_TRIGGER"
        key = (kind, target, action, reason if trigger else "",
               owner if trigger else "", closure if trigger else "")
        if key not in seen:
            tier, basis = TRIAGE.get(action, (4, "Undated evidence or scenario input gap"))
            affected = sorted(asset_allocations[target]) if kind == "asset" else [target]
            queue.append({"triage_tier": tier, "triage_basis": basis,
                          "target_kind": kind, "target_id": target,
                          "affected_allocations": ";".join(affected), "action": action,
                          "reason": reason, "first_assessed_date": day,
                          "responsible_body": owner, "closure_condition": closure,
                          "evidence_ids": refs})
            seen.add(key)

    shares = defaultdict(lambda: Decimal(0))
    for link in model["links"]:
        shares[(link["allocation_id"], link["infrastructure_type"])] += number(link["demand_share"])
    occupations = defaultdict(list)
    for phase in model["phases"]:
        if number(phase["homes"]) > 0:
            occupations[phase["allocation_id"]].append(phase)
    assessed_allocations = {demand["allocation_id"] for demand in data["demands"]}
    for allocation in data["allocations"]:
        aid = allocation["allocation_id"]
        phases = occupations[aid]
        if phases:
            maximum = number(allocation.get("homes_max"))
            total = sum(number(p["homes"]) for p in phases)
            if maximum is None or total < maximum:
                gap = "Unknown housing upper bound" if maximum is None else f"{maximum - total} homes to upper bound"
                refs = set(allocation.get("evidence_ids", []))
                refs.update(e for phase in phases for e in phase["evidence_ids"])
                add("allocation", aid, "REVIEW_PHASE_COVERAGE",
                    f"{gap}. Reconcile the trajectory or record the partial scenario scope.",
                    ";".join(sorted(refs)))
        if aid not in assessed_allocations:
            status = allocation.get("assessment_status")
            if status == "NON_DWELLING_REVIEWED":
                if not allocation.get("qualitative_dependencies"):
                    add("allocation", aid, "REVIEW_QUALITATIVE_DEPENDENCY",
                        "Non-dwelling policy has no recorded qualitative dependency review",
                        ";".join(allocation["evidence_ids"]))
            else:
                action = "ASSESS_ALLOCATION_SCOPE" if not status else "COMPLETE_ALLOCATION_ASSESSMENT"
                add("allocation", aid, action,
                    "No demand or dependency assessment is recorded for this allocation",
                    ";".join(allocation.get("evidence_ids", [])))
        for dependency in allocation.get("qualitative_dependencies", []):
            if dependency.get("occupation_trigger") and dependency.get("trigger_status", "UNRESOLVED") == "UNRESOLVED":
                first = min((p["occupation_date"] for p in phases), default="")
                add("allocation", aid, "RESOLVE_QUALITATIVE_TRIGGER",
                    dependency["occupation_trigger"],
                    ";".join(dependency["evidence_ids"]), first,
                    dependency["responsible_body"], dependency["closure_condition"])
    for aid, phases in occupations.items():
        if not phases or aid in linked_allocations:
            continue
        add("allocation", aid, "UNTESTED_PHASE",
            "Dated occupation has no receiving-asset link; shared capacity remains unresolved",
            ";".join(sorted({e for p in phases for e in p["evidence_ids"]})),
            min(p["occupation_date"] for p in phases))
    unmapped = defaultdict(list)
    unmapped_refs = defaultdict(set)
    qualitative = defaultdict(list)
    qualitative_refs = defaultdict(set)
    for demand in data["demands"]:
        pair = (demand["allocation_id"], demand["infrastructure_type"])
        if shares[pair] < 1:
            if number(demand.get("additional_demand_min")) is None and number(
                demand.get("additional_demand_max")
            ) is None:
                qualitative[pair[0]].append(pair[1])
                qualitative_refs[pair[0]].update(demand["evidence_ids"])
            else:
                unmapped[pair[0]].append(f"{pair[1]} ({1 - shares[pair]} unassigned)")
                unmapped_refs[pair[0]].update(demand["evidence_ids"])
    for allocation in sorted(unmapped):
        add("allocation", allocation, "CONFIRM_RECEIVING_ASSET",
            "Unassigned demand shares: " + "; ".join(sorted(unmapped[allocation])),
            ";".join(sorted(unmapped_refs[allocation])))
    for allocation in sorted(qualitative):
        add("allocation", allocation, "REVIEW_QUALITATIVE_DEPENDENCY",
            "Unmapped qualitative requirements: " + ", ".join(sorted(qualitative[allocation])),
            ";".join(sorted(qualitative_refs[allocation])))

    phases = {phase["allocation_id"] for phase in model["phases"] if number(phase["homes"]) > 0}
    rates = {(row["allocation_id"], row["infrastructure_type"]): row for row in data.get("rates", [])}
    missing_phases = defaultdict(set)
    missing_rates = defaultdict(set)
    missing_refs = defaultdict(set)
    for row in catchments:
        aid = row["asset_id"]
        if not row["allocation_count"]:
            if row.get("related_allocation_ids"):
                add("asset", aid, "REVIEW_RELATED_ASSET",
                    "Asset has related policies but no quantified site-to-asset demand links",
                    row["evidence_ids"])
            continue
        refs = row["evidence_ids"]
        if row["capacity_assessment_basis"] == "ASSET_MAPPING_UNCERTAIN":
            add("asset", aid, "CONFIRM_ASSET_MAPPING",
                "Asset or site-to-asset relationship is uncertain", refs)
        if row["assessed_headroom_exact"] == "":
            add("asset", aid, "ESTABLISH_RECONCILED_HEADROOM",
                "Capacity, load, reservation, or confidence does not support a numeric headroom", refs)
        if row["unknown_demand_count"] or row["open_upper_bound_count"]:
            add("asset", aid, "QUANTIFY_LINKED_DEMAND",
                "At least one linked demand bound is unknown", refs)
        for allocation in row["allocation_ids"].split(";"):
            if allocation not in phases:
                missing_phases[allocation].add(row["infrastructure_type"])
                missing_refs[allocation].update(refs.split(";"))
            elif (allocation, row["infrastructure_type"]) not in rates or number(
                rates[(allocation, row["infrastructure_type"])].get("per_home")
            ) is None:
                missing_rates[allocation].add(row["infrastructure_type"])
                missing_refs[allocation].update(refs.split(";"))
        for intervention in model["interventions"]:
            if intervention["asset_id"] == aid and (
                intervention["commitment_status"] not in {"COMMITTED", "COMMISSIONED"}
                or intervention["funding_status"] != "FUNDED"
                or intervention["confidence"] != "CONFIRMED"
                or not intervention.get("delivery_date")
                or number(intervention.get("capacity_increase")) is None
            ):
                add("asset", aid, "VERIFY_INTERVENTION",
                    f"{intervention['intervention_id']} lacks confirmed commitment, funding, capacity, or date",
                    ";".join(intervention["evidence_ids"]))
        if row["constraint_status"] == "MODELLED SHORTFALL":
            add("asset", aid, "PLAN_CAPACITY_RESPONSE",
                "Linked lower-scenario demand exceeds the reconciled static capacity", refs)

    for allocation in sorted(missing_phases):
        add("allocation", allocation, "SUPPLY_OCCUPATION_PHASES",
            "No dated occupation scenario for linked domains: " + ", ".join(sorted(missing_phases[allocation])),
            ";".join(sorted(missing_refs[allocation] - {""})))
    for allocation in sorted(missing_rates):
        add("allocation", allocation, "SUPPLY_DEMAND_RATE",
            "Dated demand needs a per-home rate for: " + ", ".join(sorted(missing_rates[allocation])),
            ";".join(sorted(missing_refs[allocation] - {""})))

    for row in requirements:
        aid = row["asset_id"]
        if row["first_modelled_uncovered_date"]:
            add("asset", aid, "RESOLVE_DATED_BREACH",
                "Dated scenario exceeds capacity available at an assessed event",
                row["evidence_ids"], row["first_modelled_uncovered_date"])
        elif row["dated_status"] == "CAPACITY UNKNOWN AT OCCUPATION":
            add("asset", aid, "RESOLVE_DATED_UNKNOWN",
                "Occupation is dated, but a capacity conclusion is unsupported",
                row["evidence_ids"], row["unknown_capacity_dates"].split(";")[0])
    return sorted(queue, key=lambda row: (
        row["triage_tier"], row["first_assessed_date"] or "9999-12-31",
        row["target_kind"], row["target_id"], row["action"]
    ))


def site_dependencies(data: dict) -> list[dict]:
    """Show every allocation's quantitative and qualitative asset relationships."""
    model = data["model"]
    demands = {(row["allocation_id"], row["infrastructure_type"]): row for row in data["demands"]}
    links = defaultdict(list)
    for link in model["links"]:
        links[(link["allocation_id"], link["infrastructure_type"])].append(link)
    related = defaultdict(list)
    for asset in model["assets"]:
        for aid in asset.get("related_allocation_ids", []):
            related[(aid, asset["infrastructure_type"])].append(asset)
    rows = []
    for allocation in sorted(data["allocations"], key=lambda row: row["allocation_id"]):
        aid = allocation["allocation_id"]
        qualitative = defaultdict(list)
        for dependency in allocation.get("qualitative_dependencies", []):
            qualitative[dependency["infrastructure_type"]].append(dependency)
        kinds = ({kind for site, kind in demands if site == aid}
                 | {kind for site, kind in links if site == aid}
                 | {kind for site, kind in related if site == aid}
                 | set(qualitative))
        for kind in sorted(kinds) if kinds else [""]:
            demand = demands.get((aid, kind))
            attached = sorted(links.get((aid, kind), []), key=lambda item: item["asset_id"])
            related_assets = sorted(related.get((aid, kind), []), key=lambda item: item["asset_id"])
            notes = qualitative.get(kind, [])
            refs = set(allocation.get("evidence_ids", []))
            if demand:
                refs.update(demand["evidence_ids"])
            for item in attached:
                refs.update(item["evidence_ids"])
            for item in related_assets:
                refs.update(item["evidence_ids"])
            for item in notes:
                refs.update(item["evidence_ids"])
            quantified = demand and (number(demand.get("additional_demand_min")) is not None
                                     or number(demand.get("additional_demand_max")) is not None)
            share = sum((number(link["demand_share"]) for link in attached), Decimal(0))
            if quantified:
                status = ("UNASSIGNED_RECEIVING_ASSET" if share == 0 else
                          "PARTIAL_RECEIVING_ASSET" if share < 1 else "LINKED_ASSET")
            elif kinds:
                status = "QUALITATIVE_DEPENDENCY"
            else:
                status = "SCOPE_REVIEW_REQUIRED"
            rows.append({
                "allocation_id": aid, "site_name": allocation.get("name", ""),
                "assessment_status": allocation.get("assessment_status", ""),
                "infrastructure_type": kind,
                "demand_min": (demand.get("additional_demand_exact_min", demand.get("additional_demand_min", ""))
                               if demand else ""),
                "demand_max": (demand.get("additional_demand_exact_max", demand.get("additional_demand_max", ""))
                               if demand else ""),
                "demand_unit": demand.get("demand_unit", "") if demand else "",
                "linked_asset_ids": ";".join(link["asset_id"] for link in attached),
                "link_confidence": ";".join(f"{link['asset_id']}:{link['confidence']}" for link in attached),
                "unassigned_share": str(1 - share) if quantified else "",
                "related_asset_ids": ";".join(asset["asset_id"] for asset in related_assets),
                "qualitative_summary": " | ".join(item["summary"] for item in notes),
                "dependency_status": status, "evidence_ids": ";".join(sorted(refs)),
            })
    return rows


def site_phase_summary(data: dict, timeline: list[dict], actions: list[dict]) -> list[dict]:
    """Report conditional site outcomes without treating an asset test as clearance."""
    rows = []
    links = defaultdict(set)
    for link in data["model"]["links"]:
        links[link["allocation_id"]].add(link["asset_id"])
    for allocation in sorted(data["allocations"], key=lambda row: row["allocation_id"]):
        aid = allocation["allocation_id"]
        phases = [p for p in data["model"]["phases"]
                  if p["allocation_id"] == aid and number(p["homes"]) > 0]
        first_occupation = min((p["occupation_date"] for p in phases), default="")
        total = sum((number(p["homes"]) for p in phases), Decimal(0))
        maximum = number(allocation.get("homes_max"))
        relevant = [r for r in timeline if r["asset_id"] in links[aid]
                    and first_occupation and r["occupation_date"] >= first_occupation]
        site_actions = [a for a in actions if aid in a["affected_allocations"].split(";")]
        kinds = {a["action"] for a in site_actions}
        if "RESOLVE_QUALITATIVE_TRIGGER" in kinds:
            assessment = "QUALITATIVE_OCCUPATION_TRIGGER_UNRESOLVED"
        elif not phases:
            assessment = "NO_DATED_OCCUPATION_SCENARIO"
        elif "UNTESTED_PHASE" in kinds or not links[aid]:
            assessment = "PHASE_RECEIVING_ASSET_UNRESOLVED"
        elif any(r["status"] == "INFRASTRUCTURE-FIRST REQUIRED" for r in relevant):
            assessment = "MODELLED_CAPACITY_BREACH"
        elif any(r["status"] != "WITHIN MODELLED CAPACITY" for r in relevant) or any(
            a in kinds for a in ("CONFIRM_RECEIVING_ASSET", "CONFIRM_ASSET_MAPPING")
        ):
            assessment = "CAPACITY_OR_CATCHMENT_UNRESOLVED"
        elif "REVIEW_PHASE_COVERAGE" in kinds:
            assessment = "PHASE_COVERAGE_UNRESOLVED"
        else:
            assessment = "LINKED_ASSETS_WITHIN_MODELLED_SCENARIO_ONLY"
        refs = set(allocation.get("evidence_ids", []))
        refs.update(e for p in phases for e in p["evidence_ids"])
        refs.update(e for a in site_actions for e in a["evidence_ids"].split(";") if e)
        triggers = [a for a in site_actions if a["action"] == "RESOLVE_QUALITATIVE_TRIGGER"]
        rows.append({"allocation_id": aid, "site_name": allocation.get("name", ""),
                     "first_occupation_date": first_occupation,
                     "last_occupation_date": max((p["occupation_date"] for p in phases), default=""),
                     "phased_homes": str(total) if phases else "",
                     "unphased_to_max": str(maximum - total) if maximum is not None and phases else "",
                     "phase_assessment": assessment,
                     "unresolved_actions": ";".join(sorted(kinds)),
                     "trigger_owners": ";".join(sorted({a["responsible_body"] for a in triggers})),
                     "trigger_closure_conditions": " | ".join(sorted({a["closure_condition"] for a in triggers})),
                     "evidence_ids": ";".join(sorted(refs))})
    return rows


def run(input_path: Path, output_dir: Path) -> dict:
    data, _allocations, rates = load_scenario(input_path)
    catchments = aggregate_assets(data["model"], data["demands"])
    rate_evidence = {(r["allocation_id"], r["infrastructure_type"]): r["evidence_ids"]
                     for r in data.get("rates", [])}
    timeline = sequence_phases(data["model"], rates, rate_evidence)
    requirements = capacity_requirements(catchments, timeline, data["model"])
    actions = action_queue(data, catchments, timeline, requirements)
    dependencies = site_dependencies(data)
    phases = site_phase_summary(data, timeline, actions)
    result = {"scenario_id": data["scenario_id"], "allocations": data["allocations"],
              "assets": catchments,
              "timeline": timeline, "requirements": requirements, "actions": actions,
              "site_dependencies": dependencies,
              "site_phase_summary": phases,
              "interpretation": "Scenario arithmetic only. Unknowns and uncertain links are unresolved; no site rank or lawful occupation threshold is assigned."}
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sequence-", dir=output_dir.parent) as temporary:
        staging = Path(temporary) / "result"
        staging.mkdir()
        write_json(staging / "result.json", result)
        write_json(staging / "evidence.json", data["evidence"])
        asset_csv = [{**row, "related_allocation_ids": ";".join(row.get("related_allocation_ids", []))}
                     for row in catchments]
        write_csv(staging / "asset-capacity.csv", asset_csv, ASSET_FIELDS)
        write_csv(staging / "capacity-requirements.csv", requirements,
                  list(requirements[0]) if requirements else ["asset_id"])
        write_csv(staging / "dated-sequencing.csv", timeline, TIMELINE_FIELDS)
        write_csv(staging / "action-queue.csv", actions, ACTION_FIELDS)
        write_csv(staging / "site-dependencies.csv", dependencies, SITE_FIELDS)
        write_csv(staging / "site-phase-summary.csv", phases, SITE_PHASE_FIELDS)
        staging.rename(output_dir)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Reviewed scenario JSON")
    parser.add_argument("--output-dir", type=Path, required=True, help="New result directory")
    args = parser.parse_args()
    result = run(args.input, args.output_dir)
    print(f"{result['scenario_id']}: {len(result['assets'])} assets, "
          f"{len(result['timeline'])} dated rows, {len(result['actions'])} follow-up actions")


if __name__ == "__main__":
    main()
