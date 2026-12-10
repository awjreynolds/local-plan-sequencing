"""Derived capacity requirements: shared assets are assessed once, never ranked."""

from __future__ import annotations

from decimal import Decimal

from infrastructure_common import display, number

ZERO = Decimal(0)


def capacity_requirements(catchments: list[dict], timeline: list[dict], model: dict) -> list[dict]:
    """Summarise gross need, outstanding need and dates within the supplied scenario.

    The static view uses scenario bounds and all eligible dated commitments.
    The dated view uses capacity actually available at each assessed event.
    Neither view establishes a legal occupation threshold.
    """
    rows = []
    for asset in catchments:
        aid = asset["asset_id"]
        linked = bool(asset["allocation_count"])
        headroom = number(asset["assessed_headroom_exact"])
        lo = number(asset["additional_demand_exact_min"])
        hi = number(asset["additional_demand_exact_max"])
        complete_lower = not asset["unknown_demand_count"]
        credit = number(asset["committed_capacity_increase_exact"])
        gross = max(ZERO, lo - headroom) if linked and complete_lower and lo is not None and headroom is not None else None
        gross_upper = max(ZERO, hi - headroom) if linked and hi is not None and headroom is not None else None
        outstanding = max(ZERO, gross - credit) if gross is not None else None
        outstanding_upper = max(ZERO, gross_upper - credit) if gross_upper is not None else None
        dated = sorted((r for r in timeline if r["asset_id"] == aid), key=lambda r: r["occupation_date"])
        # Events before this asset's first occupation cannot attribute existing
        # deficits to these allocations. Keep the underlying timeline visible.
        occupied_events = [r for r in dated if number(r["occupied_homes"]) > 0]
        breaches = [r for r in occupied_events if number(r["residual_capacity_exact"]) is not None
                    and number(r["residual_capacity_exact"]) < 0]
        need_dates = [r["occupation_date"] for r in occupied_events
                      if number(r["assessed_headroom_exact"]) is not None
                      and number(r["cumulative_demand_exact"]) is not None
                      and number(r["cumulative_demand_exact"]) > number(r["assessed_headroom_exact"])]
        unknown_dates = [r["occupation_date"] for r in occupied_events if r["residual_capacity_exact"] == ""]
        unassigned_phased = any(r.get("unassigned_phased_allocation_ids") for r in dated)
        items = sorted((i for i in model["interventions"] if i["asset_id"] == aid), key=lambda i: i["intervention_id"])
        refs = set(asset["evidence_ids"].split(";"))
        refs.update(e for r in dated for e in r["evidence_ids"].split(";") if e)
        if not occupied_events:
            dated_status = "NO_LINKED_OCCUPATION_SCENARIO"
        elif breaches:
            dated_status = "INFRASTRUCTURE-FIRST REQUIRED IN SCENARIO"
        elif unknown_dates:
            dated_status = "CAPACITY UNKNOWN AT OCCUPATION"
        elif unassigned_phased:
            dated_status = "PARTIAL PHASED DEMAND SCENARIO"
        else:
            dated_status = "WITHIN MODELLED CAPACITY AT ASSESSED DATES"
        rows.append({
            "asset_id": aid, "receiving_asset": asset["receiving_asset"],
            "infrastructure_type": asset["infrastructure_type"], "unit": asset["unit"],
            "allocation_ids": asset["allocation_ids"],
            "related_allocation_ids": ";".join(asset.get("related_allocation_ids", [])),
            "capacity_assessment_basis": asset["capacity_assessment_basis"],
            "additional_demand_min": asset["additional_demand_min"],
            "additional_demand_max": asset["additional_demand_max"],
            "capacity_increase_required_before_commitments_min": display(gross),
            "capacity_increase_required_before_commitments_max": display(gross_upper),
            "credited_committed_increase": display(credit),
            "outstanding_capacity_increase_min": display(outstanding),
            "outstanding_capacity_increase_max": display(outstanding_upper),
            "outstanding_capacity_increase_exact_min": str(outstanding) if outstanding is not None else "",
            "outstanding_capacity_increase_exact_max": str(outstanding_upper) if outstanding_upper is not None else "",
            "static_status": asset["constraint_status"],
            "first_modelled_need_date": min(need_dates) if need_dates else "",
            "first_modelled_uncovered_date": breaches[0]["occupation_date"] if breaches else "",
            "peak_outstanding_increase_at_assessed_dates": display(max(
                (number(r["minimum_additional_capacity_required_exact"]) for r in occupied_events
                 if r["minimum_additional_capacity_required_exact"] != ""), default=None)),
            "unknown_capacity_dates": ";".join(unknown_dates),
            "dated_status": dated_status,
            "intervention_ids": ";".join(i["intervention_id"] for i in items),
            "commitment_and_funding": " | ".join(
                f"{i['intervention_id']}: {i['commitment_status']}, {i['funding_status']}" for i in items) or "NOT_VERIFIED",
            "delivery_dates": " | ".join(f"{i['intervention_id']}: {i.get('delivery_date') or 'UNKNOWN'}" for i in items),
            "responsible_bodies": ";".join(sorted({i["responsible_body"] for i in items if i.get("responsible_body")})),
            "evidence_ids": ";".join(sorted(refs - {""})),
            "interpretation": "Linked dwelling-demand scenario only; missing demand and mappings remain in the allocation matrix. "
                              "Gross need includes any existing shortfall, not a developer liability. Static commitments may arrive after occupation. "
                              "Dates are assessed scenario events, not binding deadlines. Zero credit means no eligible increase evidenced; blank need means unknown.",
        })
    return rows


def requirement_report(rows: list[dict], matrix: list[dict], evidence: dict, scenario_id: str) -> str:
    allocations = {r["allocation_id"] for r in matrix}
    quantified = [r for r in rows if r["outstanding_capacity_increase_min"] != ""]
    positive = [r for r in quantified if number(r["outstanding_capacity_increase_exact_min"]) > 0]
    incomplete_mapping = sum(number(r.get("unassigned_demand_share")) > 0 for r in matrix)
    lines = ["# Infrastructure capacity requirements and delivery test", "",
             f"Scenario: `{scenario_id}`. Coverage: {len(allocations)} policy assessments and {len(matrix)} allocation/domain rows.", "",
             f"Of {len(rows)} shared asset/project groups, {len(quantified)} support a numerical outstanding-increase calculation "
             f"and {len(positive)} have a positive lower-scenario requirement. {len(rows) - len(quantified)} remain numerically unknown. "
             f"{incomplete_mapping} allocation/domain rows have demand shares without an assigned receiving asset.", "",
             "These counts describe the retained model, not infrastructure adequacy across the district. "
             "Unknown is not zero. Different units and overlapping service roles are never totalled into a district capacity number.", "",
             "[District demand](district-demand.csv), [full assessment and Timsbury worked example](allocation-infrastructure-report.md), "
             "[allocation sequencing](sequencing-risk.csv), [machine-readable requirements](capacity-requirements.csv), "
             "[dated asset test](dated-sequencing.csv) and [resolution evidence queue](resolution-pathways.csv) supply the detail.", "",
             "## Where, how much and when", "",
             "Required increases are calculated once per receiving asset: max(0, linked demand − reconciled headroom). "
             "Outstanding increases deduct only eligible confirmed, funded, committed and dated interventions. "
             "An existing deficit is included in this arithmetic but is not attributed as a developer obligation. "
             "The static view is a housing sensitivity; it is not a forecast for a particular year.", "",
             "| Asset / policies | Unit | Gross need, lower scenario | Credited increase | Outstanding need, lower scenario | First uncovered scenario date | Evidence |",
             "|---|---|---:|---:|---:|---|---|"]
    for r in rows:
        refs = []
        for eid in r["evidence_ids"].split(";"):
            if eid not in evidence:
                raise ValueError(f"Unknown capacity-requirement evidence: {eid}")
            refs.append(eid)
        # Evidence IDs resolve through the generated evidence index; avoid
        # reproducing a many-page source register in this compact view.
        values = [r["receiving_asset"] + " / " + (r["allocation_ids"] or r["related_allocation_ids"]), r["unit"],
                  r["capacity_increase_required_before_commitments_min"] or "Unknown",
                  r["credited_committed_increase"], r["outstanding_capacity_increase_min"] or "Unknown",
                  r["first_modelled_uncovered_date"] or r["dated_status"],
                  f"[Evidence IDs in CSV](capacity-requirements.csv) ({len(refs)})"]
        lines.append("| " + " | ".join(str(v).replace("|", "\\|") for v in values) + " |")
    lines += ["", "## Sequencing and evidence limits", "",
              "A first modelled need date identifies additional capacity needed at an assessed event before intervention credits. "
              "A first uncovered date identifies demand exceeding the capacity and eligible interventions available by that event. "
              "Earlier unknown periods prevent a claim that this is the earliest possible breach. "
              "Period boundaries and intervention dates are checked between the first and last supplied occupation dates; "
              "there is no extrapolation beyond that scenario horizon.", "",
              "Where forecasts are supplied, they must exclude the modelled housing demand and separately credited upgrades after reconciliation. "
              "Missing periods stay unknown. Historic baseline calculations, annual forecasts and legal occupation triggers remain separate.", "",
              "Where infrastructure is late, a negative dated residual identifies the need to test rephasing or an evidenced interim solution. "
              "A homes-before-infrastructure allowance requires an explicit occupation order and all relevant dependencies, "
              "not a division of shared headroom among sites. Funding requests and candidate connections cannot establish early delivery.", "",
              "See [source records](source-register.csv) and [evidence records](evidence.json) for dates, source kinds, exact pages and confidence. "
              "This report is independently calculated from the retained inputs; it does not certify a current provider position.", ""]
    return "\n".join(lines)
