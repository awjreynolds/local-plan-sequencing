"""Deterministic capacity and dated sequencing calculations.

No source discovery, policy interpretation or arbitrary planning thresholds live here.
Unknown quantities propagate. Asset headroom is counted once, irrespective of how many
allocations link to it. Dates refer to scenario delivery, not proof of commissioning.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_FLOOR
import re

from infrastructure_common import display, number

ZERO = Decimal(0)
CONFIDENCES = {"CONFIRMED", "PROVISIONAL", "INFERRED", "UNKNOWN", "DISPUTED"}
FUNDING_STATUSES = {"FUNDED", "PART_FUNDED", "UNFUNDED", "UNKNOWN", "CONTRIBUTION_REQUESTED"}
COMMITMENT_STATUSES = {"PROPOSED", "COMMITTED", "COMMISSIONED"}
# A physical asset can be real while its allocation-to-asset relationship is only
# a candidate.  Such a relationship must not turn the asset's headroom into an
# allocation-specific capacity conclusion.
UNCERTAIN_MAPPING = {"PROVISIONAL", "INFERRED", "UNKNOWN", "DISPUTED"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def unique(rows: list[dict], key: str) -> dict:
    result = {}
    for row in rows:
        require(row[key] not in result, f"Duplicate {key}: {row[key]}")
        result[row[key]] = row
    return result


def _evidence_refs(value: object, label: str, evidence_ids: set[str] | None = None) -> list[str]:
    """Validate the JSON reference shape before turning it into a set.

    A string is iterable too, so accepting one here can make ``set(refs)`` look
    valid while checking characters instead of evidence IDs.
    """
    require(isinstance(value, list) and bool(value), f"{label} requires evidence")
    require(all(isinstance(ref, str) and bool(ref) for ref in value),
            f"{label} contains an invalid evidence id")
    if evidence_ids is not None:
        require(set(value) <= evidence_ids, f"Unknown {label} evidence id")
    return value


def _parse_full_date(value: str, label: str) -> date:
    require(isinstance(value, str) and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)), f"{label} must be an ISO YYYY-MM-DD date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid {label}: {value}") from exc


def _parse_recorded_date(value: object, label: str) -> date | None:
    """Parse a baseline/forecast date, allowing the documented YYYY-MM precision."""
    if value in (None, ""):
        return None
    require(isinstance(value, str), f"{label} must be an ISO date or YYYY-MM")
    try:
        return date.fromisoformat(value)
    except ValueError:
        try:
            return date.fromisoformat(f"{value}-01")
        except ValueError as exc:
            raise ValueError(f"Invalid {label}: {value}") from exc


def _uncertain_mapping(value: object) -> bool:
    return value in UNCERTAIN_MAPPING


def demand_bounds(demand: dict) -> tuple[Decimal | None, Decimal | None]:
    """Read exact demand bounds when present, retaining compatibility with older rows."""
    require("additional_demand_min" in demand and "additional_demand_max" in demand,
            f"Demand {demand.get('demand_id', '<unknown>')} needs demand bounds")
    lo_key = "additional_demand_exact_min" if "additional_demand_exact_min" in demand else "additional_demand_min"
    hi_key = "additional_demand_exact_max" if "additional_demand_exact_max" in demand else "additional_demand_max"
    lo, hi = number(demand[lo_key]), number(demand[hi_key])
    require(lo is None or lo >= 0, f"Negative demand lower bound: {demand.get('demand_id', '<unknown>')}")
    require(hi is None or hi >= 0, f"Negative demand upper bound: {demand.get('demand_id', '<unknown>')}")
    require(lo is None or hi is None or lo <= hi,
            f"Demand bounds reversed: {demand.get('demand_id', '<unknown>')}")
    # Qualitative infrastructure rows (for example digital, waste or
    # community requirements) intentionally have no numeric unit.  A unit is
    # required once either bound is quantified and is checked again for every
    # linked asset.
    require((lo is None and hi is None) or bool(demand.get("demand_unit")),
            f"Demand {demand.get('demand_id', '<unknown>')} needs a unit when quantified")
    _evidence_refs(demand.get("evidence_ids"), f"Demand {demand.get('demand_id', '<unknown>')}")
    return lo, hi


def _check_asset_identities(assets: list[dict]) -> None:
    provider_ids = set()
    names = {}
    for asset in assets:
        kind = asset["infrastructure_type"]
        label = asset.get("receiving_asset")
        require(isinstance(label, str) and bool(label.strip()), "Missing receiving asset name")
        name = " ".join(label.casefold().split())
        provider = asset.get("provider_asset_id")
        if provider is not None:
            require(isinstance(provider, str) and provider.strip(),
                    "provider_asset_id must be a nonempty string")
            provider = provider.strip()
            require((kind, provider) not in provider_ids,
                    f"Duplicate provider_asset_id for {kind}: {provider}")
            provider_ids.add((kind, provider))
        # Similar names are a review trigger, never grounds for automatic merging.
        previous = names.get((kind, name))
        if previous is not None and not (previous.get("provider_asset_id") and provider):
            raise ValueError(f"Possible duplicate receiving asset {previous['asset_id']} and "
                             f"{asset['asset_id']}: reconcile or supply distinct provider_asset_id values")
        names[(kind, name)] = asset


def validate_model(model: dict, allocations: dict, evidence_ids: set[str]) -> None:
    assets = unique(model["assets"], "asset_id")
    unique(model["interventions"], "intervention_id")
    link_ids = set()
    totals = defaultdict(lambda: ZERO)
    for asset in assets.values():
        require(asset["confidence"] in CONFIDENCES, "Invalid asset confidence")
        require(bool(asset["unit"]), "Asset unit is required")
        mapping_confidence = asset.get("mapping_confidence")
        if mapping_confidence:
            require(mapping_confidence in CONFIDENCES, "Invalid asset mapping confidence")
        for key in ["baseline_capacity", "baseline_load", "background_reservation",
                    "forecast_capacity", "forecast_load"]:
            value = number(asset.get(key))
            require(value is None or value >= 0, f"Negative {key}")
        require(all(number(asset.get(k)) is None for k in ["forecast_capacity", "forecast_load"]),
                "Forecast series are not implemented: do not silently substitute or ignore forecast capacity/load")
        direct = number(asset.get("baseline_headroom"))
        capacity, load = number(asset.get("baseline_capacity")), number(asset.get("baseline_load"))
        if direct is not None and capacity is not None and load is not None:
            require(direct == capacity - load,
                    f"Inconsistent baseline headroom: {asset['asset_id']}")
        _parse_recorded_date(asset.get("baseline_date"), f"baseline date for {asset['asset_id']}")
        _parse_recorded_date(asset.get("forecast_date"), f"forecast date for {asset['asset_id']}")
        _evidence_refs(asset.get("evidence_ids"), f"Asset {asset['asset_id']}", evidence_ids)
        related = asset.get("related_allocation_ids", [])
        require(isinstance(related, list), f"Asset {asset['asset_id']} related allocations must be a list")
        require(all(isinstance(allocation, str) and allocation in allocations for allocation in related),
                f"Unknown related allocation for asset {asset['asset_id']}")
        require(not asset.get("baseline_includes_modelled_allocations", False),
                "Baseline already includes modelled allocations: reconcile before subtraction")
    for link in model["links"]:
        require(link["allocation_id"] in allocations, "Unknown linked allocation")
        require(link["asset_id"] in assets, "Unknown linked asset")
        asset = assets[link["asset_id"]]
        require(link["infrastructure_type"] == asset["infrastructure_type"], "Link type mismatch")
        require(link["confidence"] in CONFIDENCES, "Invalid link confidence")
        _evidence_refs(link.get("evidence_ids"), "Link", evidence_ids)
        identity = (link["allocation_id"], link["asset_id"], link["infrastructure_type"])
        require(identity not in link_ids, "Duplicate allocation-asset link")
        link_ids.add(identity)
        share = number(link["demand_share"])
        require(share is not None and 0 < share <= 1, "Demand share must be in (0, 1]")
        totals[(link["allocation_id"], link["infrastructure_type"])] += share
    for key, value in totals.items():
        require(value <= 1, f"Demand shares exceed one: {key}")
    _check_asset_identities(model["assets"])
    for item in model["interventions"]:
        require(item["asset_id"] in assets, "Unknown intervention asset")
        require(item["unit"] == assets[item["asset_id"]]["unit"], "Intervention unit mismatch")
        require(item["funding_status"] in FUNDING_STATUSES, "Invalid funding status")
        require(item["confidence"] in CONFIDENCES, "Invalid intervention confidence")
        require(item.get("commitment_status") in COMMITMENT_STATUSES,
                "Invalid commitment status")
        require(not item.get("included_in_baseline", False),
                "Intervention already included in baseline: reconcile before credit")
        value = number(item.get("capacity_increase"))
        require(value is None or value >= 0, "Negative capacity increase")
        _evidence_refs(item.get("evidence_ids"), "Intervention", evidence_ids)
        if item.get("delivery_date"):
            _parse_full_date(item["delivery_date"], "intervention delivery date")
    phase_ids = set()
    phase_totals = defaultdict(lambda: ZERO)
    for phase in model["phases"]:
        require(phase["phase_id"] not in phase_ids, "Duplicate phase")
        phase_ids.add(phase["phase_id"])
        require(phase["allocation_id"] in allocations, "Unknown phase allocation")
        _parse_full_date(phase["occupation_date"], "phase occupation date")
        homes = number(phase["homes"])
        require(homes is not None and homes >= 0, "Invalid phase homes")
        phase_totals[phase["allocation_id"]] += homes
        _evidence_refs(phase.get("evidence_ids"), "Phase", evidence_ids)
    for allocation, total in phase_totals.items():
        maximum = number(allocations[allocation].get("homes_max"))
        require(maximum is None or total <= maximum, f"Phases exceed allocation: {allocation}")
    validate_capacity_periods(model, evidence_ids)


def validate_capacity_periods(model: dict, evidence_ids: set[str] | None = None) -> dict:
    """Forecasts replace baseline load within explicit intervals, never credit upgrades.

    Forecast capacity cannot exceed the existing asset capacity. All increases
    must pass through interventions so a forecast cannot bypass the funding gate.
    """
    assets = unique(model["assets"], "asset_id")
    periods = unique(model.get("capacity_periods", []), "period_id")
    by_asset = defaultdict(list)
    for period in periods.values():
        aid = period["asset_id"]
        require(aid in assets, "Unknown capacity-period asset")
        asset = assets[aid]
        start = _parse_full_date(period["valid_from"], "capacity-period start")
        end = _parse_full_date(period["valid_to"], "capacity-period end")
        require(start <= end, "Capacity-period dates reversed")
        require(period["unit"] == asset["unit"], "Capacity-period unit mismatch")
        require(period["confidence"] in CONFIDENCES, "Invalid capacity-period confidence")
        require(period.get("baseline_includes_modelled_allocations") is False,
                "Capacity period must explicitly exclude modelled allocations after reconciliation")
        require(period.get("capacity_includes_interventions") is False,
                "Capacity period must explicitly exclude separately credited interventions")
        require(number(period.get("baseline_headroom")) is None,
                "Capacity periods require separate capacity/load fields, not direct headroom")
        for field in ("baseline_capacity", "baseline_load", "background_reservation"):
            value = number(period.get(field))
            require(value is None or value >= 0, f"Negative capacity-period {field}")
        capacity = number(period.get("baseline_capacity"))
        existing = number(asset.get("baseline_capacity"))
        require(capacity is None or (existing is not None and capacity <= existing),
                "Forecast capacity increase must be recorded as an intervention")
        _evidence_refs(period.get("evidence_ids"), "Capacity period", evidence_ids)
        by_asset[aid].append(period)
    for periods_for_asset in by_asset.values():
        periods_for_asset.sort(key=lambda p: p["valid_from"])
        for previous, current in zip(periods_for_asset, periods_for_asset[1:]):
            require(previous["valid_to"] < current["valid_from"], "Overlapping capacity periods")
    return by_asset


def headroom(asset: dict) -> Decimal | None:
    for key in ["confidence", "mapping_confidence"]:
        value = asset.get(key)
        if value:
            require(value in CONFIDENCES, f"Invalid asset {key}")
    direct = number(asset.get("baseline_headroom"))
    capacity, load = number(asset.get("baseline_capacity")), number(asset.get("baseline_load"))
    reservation = number(asset.get("background_reservation"))
    for key, value in [("baseline_capacity", capacity), ("baseline_load", load),
                        ("background_reservation", reservation)]:
        require(value is None or value >= 0, f"Negative {key}")
    if direct is not None and capacity is not None and load is not None:
        require(direct == capacity - load,
                f"Inconsistent baseline headroom: {asset.get('asset_id', '<unknown>')}")
    if (asset.get("confidence") in UNCERTAIN_MAPPING
            or _uncertain_mapping(asset.get("mapping_confidence"))):
        return None
    if direct is None:
        if capacity is None or load is None:
            return None
        direct = capacity - load
    # Unknown other commitments are not silently assumed zero.
    return None if reservation is None else direct - reservation


def credited_increase(items: list[dict], as_of: str | None = None) -> Decimal:
    total = ZERO
    target = _parse_full_date(as_of, "as-of date") if as_of else None
    for item in items:
        delivery_value = item.get("delivery_date")
        delivery = _parse_full_date(delivery_value, "intervention delivery date") if delivery_value else None
        if not (item["commitment_status"] in {"COMMITTED", "COMMISSIONED"}
                and item["funding_status"] == "FUNDED"
                and item["confidence"] == "CONFIRMED"
                and delivery is not None):
            continue
        if target is not None and delivery > target:
            continue
        value = number(item.get("capacity_increase"))
        if value is not None:
            require(value >= 0, "Negative capacity increase")
            total += value
    return total


def _demand_index(demands: list[dict]) -> tuple[dict, dict[tuple[str, str], dict]]:
    demand_index = unique(demands, "demand_id")
    by_allocation_type = {}
    for item in demand_index.values():
        key = (item.get("allocation_id"), item.get("infrastructure_type"))
        require(key[0] and key[1], f"Demand {item.get('demand_id', '<unknown>')} needs an allocation and type")
        require(key not in by_allocation_type,
                f"Duplicate allocation/type demand: {key[0]} {key[1]}")
        demand_bounds(item)
        by_allocation_type[key] = item
    return demand_index, by_allocation_type


def _link_index(model: dict, assets: dict,
                demands: dict[tuple[str, str], dict] | None = None
                ) -> tuple[dict[str, list[dict]], dict[tuple[str, str], Decimal]]:
    """Validate and index links so direct callers cannot silently double-count them."""
    by_asset = defaultdict(list)
    totals = defaultdict(lambda: ZERO)
    link_ids = set()
    for link in model.get("links", []):
        allocation = link.get("allocation_id")
        asset_id = link.get("asset_id")
        infrastructure_type = link.get("infrastructure_type")
        require(asset_id in assets, f"Unknown linked asset: {asset_id}")
        if demands is not None:
            require((allocation, infrastructure_type) in demands,
                    f"Missing demand for linked allocation/type: {allocation} {infrastructure_type}")
        require(infrastructure_type == assets[asset_id]["infrastructure_type"], "Link type mismatch")
        share = number(link.get("demand_share"))
        require(share is not None and 0 < share <= 1, "Demand share must be in (0, 1]")
        require(link.get("confidence") in CONFIDENCES, "Invalid link confidence")
        identity = (allocation, asset_id, infrastructure_type)
        require(identity not in link_ids, "Duplicate allocation-asset link")
        link_ids.add(identity)
        _evidence_refs(link.get("evidence_ids"), "Link")
        totals[(allocation, infrastructure_type)] += share
        by_asset[asset_id].append(link)
    for key, total in totals.items():
        require(total <= 1, f"Demand shares exceed one: {key}")
    return by_asset, totals


def _asset_mapping_is_uncertain(asset: dict, links: list[dict]) -> bool:
    return (_uncertain_mapping(asset.get("confidence"))
            or _uncertain_mapping(asset.get("mapping_confidence"))
            or any(_uncertain_mapping(link.get("confidence")) for link in links))


def _dated_headroom(asset: dict, as_of: str, links: list[dict]) -> tuple[Decimal | None, str]:
    """Return only baseline capacity known to exist by the requested date."""
    target = _parse_full_date(as_of, "as-of date")
    baseline_date = _parse_recorded_date(asset.get("baseline_date"),
                                         f"baseline date for {asset.get('asset_id', '<unknown>')}")
    if baseline_date is None:
        return None, "BASELINE_DATE_UNKNOWN"
    if baseline_date > target:
        return None, "BASELINE_NOT_YET_AVAILABLE"
    # A YYYY-MM source date does not establish which day in that month the
    # baseline applies.  Do not invent same-day availability for a phase in
    # that month; later phases can use it.
    if isinstance(asset.get("baseline_date"), str) and len(asset["baseline_date"]) == 7:
        if target.strftime("%Y-%m") == asset["baseline_date"]:
            return None, "BASELINE_DATE_NOT_PRECISE"
    if _asset_mapping_is_uncertain(asset, links):
        return None, "ASSET_MAPPING_UNCERTAIN"
    result = headroom(asset)
    return (result, "BASELINE_AVAILABLE" if result is not None else "BASELINE_CAPACITY_UNKNOWN")


def aggregate_assets(model: dict, demands: list[dict]) -> list[dict]:
    _, by_allocation_type = _demand_index(demands)
    assets = unique(model["assets"], "asset_id")
    links_by_asset, shares_by_pair = _link_index(model, assets, by_allocation_type)
    output = []
    for asset in sorted(assets.values(), key=lambda a: a["asset_id"]):
        links = links_by_asset.get(asset["asset_id"], [])
        lower = upper = ZERO
        unknown_min = unknown_max = 0
        refs = set(_evidence_refs(asset.get("evidence_ids"), f"Asset {asset['asset_id']}"))
        mapped_share = ZERO
        unmapped_share = ZERO
        partial_allocations = 0
        for link in links:
            demand = by_allocation_type[(link["allocation_id"], link["infrastructure_type"])]
            require(demand["demand_unit"] == asset["unit"], f"Demand/asset unit mismatch: {asset['asset_id']}")
            share = number(link["demand_share"])
            lo, hi = demand_bounds(demand)
            mapped_share += share
            pair = (link["allocation_id"], link["infrastructure_type"])
            if shares_by_pair[pair] < 1:
                partial_allocations += 1
                unmapped_share += 1 - shares_by_pair[pair]
            if lo is None:
                unknown_min += 1
            else:
                lower += lo * share
            if hi is None:
                unknown_max += 1
            else:
                upper += hi * share
            refs.update(link["evidence_ids"])
            refs.update(demand["evidence_ids"])
        items = [i for i in model["interventions"] if i["asset_id"] == asset["asset_id"]]
        for item in items:
            refs.update(_evidence_refs(item.get("evidence_ids"), "Intervention"))
        committed = credited_increase(items)
        mapping_uncertain = _asset_mapping_is_uncertain(asset, links)
        available = None if mapping_uncertain else headroom(asset)
        residual_best = None if available is None or unknown_min else available + committed - lower
        residual_worst = None if available is None or unknown_max else available + committed - upper
        status = "CAPACITY UNKNOWN"
        if residual_best is not None and residual_best < 0:
            status = "MODELLED SHORTFALL"
        elif residual_worst is not None:
            status = "MODELLED HEADROOM" if residual_worst >= 0 else "RANGE CROSSES CAPACITY"
        if not links:
            basis = "NO_LINKED_DEMAND"
        elif mapping_uncertain:
            basis = "ASSET_MAPPING_UNCERTAIN"
        elif partial_allocations:
            basis = "PARTIAL_CATCHMENT_MAPPING"
        elif unknown_min or unknown_max:
            basis = "PARTIAL_KNOWN_DEMAND"
        else:
            basis = "FULLY_MAPPED_DEMAND"
        output.append({
            **asset,
            "allocation_ids": ";".join(sorted({link["allocation_id"] for link in links})),
            "allocation_count": len(links),
            "additional_demand_min": display(lower) if links and unknown_min < len(links) else "",
            "additional_demand_max": "" if unknown_max or not links else display(upper),
            "additional_demand_exact_min": str(lower) if links and unknown_min < len(links) else "",
            "additional_demand_exact_max": "" if unknown_max or not links else str(upper),
            "unknown_demand_count": unknown_min,
            "open_upper_bound_count": unknown_max,
            "additional_demand_scope": "PARTIAL_KNOWN_SUBTOTAL" if (unknown_min or unknown_max) else "LINKED_ALLOCATIONS",
            "mapped_demand_share": display(mapped_share),
            "unmapped_demand_share": display(unmapped_share),
            "partial_mapping_count": partial_allocations,
            "capacity_assessment_basis": basis,
            "committed_capacity_increase": display(committed),
            "committed_capacity_increase_exact": str(committed),
            "assessed_headroom_exact": str(available) if available is not None else "",
            "commitment_note": "Quantified, confirmed, funded and dated records only; zero means none evidenced in the model.",
            "residual_capacity_min": display(residual_worst),
            "residual_capacity_max": display(residual_best),
            "residual_capacity_exact_min": str(residual_worst) if residual_worst is not None else "",
            "residual_capacity_exact_max": str(residual_best) if residual_best is not None else "",
            "minimum_additional_capacity_required": display(max(ZERO, -residual_best)) if residual_best is not None else "",
            "constraint_status": status,
            "catchment_coverage": "Partial: allocations outside the modelled inventory and unmapped demand are not established.",
            "evidence_ids": ";".join(sorted(refs)),
        })
    return output


def sequence_phases(model: dict, rates: dict[tuple[str, str], Decimal | None],
                    rate_evidence: dict[tuple[str, str], list[str]] | None = None) -> list[dict]:
    """Evaluate each dated phase against cumulative occupation and dated upgrades.

    Same-day phases are simultaneous. Allocation order in a file cannot give priority.
    A delay scenario can be evaluated by changing delivery dates in a separate model.
    """
    assets = unique(model["assets"], "asset_id")
    periods_by_asset = validate_capacity_periods(model)
    # Dated sequencing is only meaningful for demand that has an explicit
    # receiving-asset link.  Reuse the same share checks as the undated view.
    links_by_asset, shares_by_pair = _link_index(model, assets)
    for phase in model.get("phases", []):
        homes = number(phase.get("homes"))
        require(homes is not None and homes >= 0, "Invalid phase homes")
        _parse_full_date(phase.get("occupation_date"), "phase occupation date")
    for key, rate in rates.items():
        value = number(rate)
        require(value is None or value >= 0, f"Negative demand rate: {key}")
    rate_evidence = rate_evidence or {}
    positive_allocations = {p["allocation_id"] for p in model["phases"] if number(p["homes"]) > 0}
    linked_allocations = {link["allocation_id"] for link in model.get("links", [])}
    completely_unlinked = positive_allocations - linked_allocations
    unassigned_by_type = defaultdict(set)
    for allocation, kind in rates:
        if allocation in positive_allocations and shares_by_pair[(allocation, kind)] < 1:
            unassigned_by_type[kind].add(allocation)
    # A site without any receiving link can affect other unrecorded domains.
    # Keep every asset result partial until its receiving assets are confirmed.
    dates = {p["occupation_date"] for p in model["phases"]}
    if dates:
        start, end = min(dates), max(dates)
        # Catch capacity/load changes between occupation events. Do not infer
        # an assessment horizon beyond the supplied occupation scenario.
        events = {i["delivery_date"] for i in model["interventions"] if i.get("delivery_date")}
        for periods in periods_by_asset.values():
            for period in periods:
                events.add(period["valid_from"])
                last = date.fromisoformat(period["valid_to"])
                if last < date.max:
                    events.add((last + timedelta(days=1)).isoformat())
        dates.update(day for day in events if start <= day <= end)
    output = []
    for day in sorted(dates):
        active_unassigned = {p["allocation_id"] for p in model["phases"]
                             if p["occupation_date"] <= day and number(p["homes"]) > 0}
        for aid, asset in sorted(assets.items()):
            links = links_by_asset.get(aid, [])
            unassigned_phased = (unassigned_by_type[asset["infrastructure_type"]]
                                 | completely_unlinked) & active_unassigned
            demand = ZERO
            unknown = False
            occupied = ZERO
            mapped_share = ZERO
            unmapped_share = ZERO
            partial_allocations = 0
            for link in links:
                homes = sum((number(p["homes"]) for p in model["phases"]
                             if p["allocation_id"] == link["allocation_id"] and p["occupation_date"] <= day), ZERO)
                if homes == 0:
                    continue
                share = number(link["demand_share"])
                occupied += homes * share
                mapped_share += share
                pair = (link["allocation_id"], link["infrastructure_type"])
                if shares_by_pair[pair] < 1:
                    partial_allocations += 1
                    unmapped_share += 1 - shares_by_pair[pair]
                rate = rates.get((link["allocation_id"], link["infrastructure_type"]))
                if rate is None:
                    unknown = True
                else:
                    demand += homes * rate * number(link["demand_share"])
            increase = credited_increase([i for i in model["interventions"] if i["asset_id"] == aid], day)
            baseline, baseline_status = _dated_headroom(asset, day, links)
            active_period = None
            if aid not in periods_by_asset:
                baseline, baseline_status = None, "CAPACITY_PERIOD_NOT_SUPPLIED"
            else:
                active_period = next((p for p in periods_by_asset[aid]
                                      if p["valid_from"] <= day <= p["valid_to"]), None)
                if active_period is None:
                    baseline, baseline_status = None, "CAPACITY_PERIOD_NOT_COVERED"
                elif baseline_status not in {"BASELINE_DATE_UNKNOWN", "BASELINE_NOT_YET_AVAILABLE",
                                             "BASELINE_DATE_NOT_PRECISE", "ASSET_MAPPING_UNCERTAIN"}:
                    # The asset establishes an existing capacity ceiling and
                    # mapping; the period supplies the dated background load.
                    baseline = headroom(active_period)
                    baseline_status = "FORECAST_PERIOD_AVAILABLE" if baseline is not None else "FORECAST_CAPACITY_UNKNOWN"
            residual = None if baseline is None or unknown else baseline + increase - demand
            if baseline_status not in {"BASELINE_AVAILABLE", "FORECAST_PERIOD_AVAILABLE"}:
                basis = baseline_status
            elif _asset_mapping_is_uncertain(asset, links):
                basis = "ASSET_MAPPING_UNCERTAIN"
            elif unassigned_phased:
                basis = "UNASSIGNED_PHASED_DEMAND"
            elif partial_allocations:
                basis = "PARTIAL_CATCHMENT_MAPPING"
            elif unknown:
                basis = "UNKNOWN_DEMAND_RATE"
            else:
                basis = "FULLY_MAPPED_DEMAND"
            output.append({
                "occupation_date": day, "asset_id": aid, "occupied_homes": display(occupied),
                "cumulative_demand": "" if unknown else display(demand), "unit": asset["unit"],
                "capacity_increase_available_by_date": display(increase), "residual_capacity": display(residual),
                "mapped_demand_share": display(mapped_share),
                "unmapped_demand_share": display(unmapped_share),
                "partial_mapping_count": partial_allocations,
                "unassigned_phased_allocation_ids": ";".join(sorted(unassigned_phased)),
                "baseline_availability_status": baseline_status,
                "capacity_period_id": active_period["period_id"] if active_period else "",
                "assessed_headroom_exact": str(baseline) if baseline is not None else "",
                "cumulative_demand_exact": "" if unknown else str(demand),
                "residual_capacity_exact": str(residual) if residual is not None else "",
                "capacity_increase_available_exact": str(increase),
                "minimum_additional_capacity_required": display(max(ZERO, -residual)) if residual is not None else "",
                "minimum_additional_capacity_required_exact": str(max(ZERO, -residual)) if residual is not None else "",
                "evidence_ids": ";".join(sorted(set(asset["evidence_ids"])
                    | {e for link in links for e in link["evidence_ids"]}
                    | {e for p in model["phases"] if p["occupation_date"] <= day
                       and any(link["allocation_id"] == p["allocation_id"] for link in links)
                       for e in p["evidence_ids"]}
                    | {e for i in model["interventions"] if i["asset_id"] == aid for e in i["evidence_ids"]}
                    | {e for link in links for e in rate_evidence.get(
                        (link["allocation_id"], link["infrastructure_type"]), [])}
                    | set(active_period["evidence_ids"] if active_period else []))),
                "capacity_assessment_basis": basis,
                "status": "CAPACITY UNKNOWN" if residual is None else
                          "INFRASTRUCTURE-FIRST REQUIRED" if residual < 0 else
                          "PARTIAL MODELLED CAPACITY" if unassigned_phased else "WITHIN MODELLED CAPACITY",
            })
    return output


def capacity_equivalent_homes(available: Decimal | None, rate: Decimal | None) -> int | None:
    """Analytical headroom equivalent only; never a binding occupation threshold."""
    if available is None or rate is None or rate <= 0:
        return None
    return int((max(ZERO, available) / rate).to_integral_value(rounding=ROUND_FLOOR))
