"""Index existing shared-service evidence for every numbered draft site policy."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "data/consultation-2026-09-18/published-allocation-inventory.json"
LINKS = ROOT / "outputs/infrastructure/allocation-asset-links.csv"
ASSETS = ROOT / "outputs/infrastructure/asset-capacity.csv"
OUTPUT = ROOT / "outputs/council-2026-12-15/shared-capacity-site-index.csv"

# These are IDP review areas or expressly named sites, not verified pipe connections.
WASTEWATER = {}
for number in range(1, 15):
    WASTEWATER[f"2.{number}"] = ("Saltford WRC", "IDP Bath-area review only; site connection unconfirmed")
for number in range(1, 9):
    WASTEWATER[f"3.{number}"] = ("Keynsham WRC", "IDP Keynsham/Saltford group; site connection unconfirmed")
for number in (9, 13, 14):
    WASTEWATER[f"3.{number}"] = ("Avonmouth WRC", "IDP Hicks Gate/Whitchurch group; site connection unconfirmed")
WASTEWATER.update({
    "4.1": ("Cam Valley or Shoscombe WRC", "IDP says South Peasedown route needs investigation"),
    "4.2": ("Shoscombe WRC", "IDP names Bath Business Park; connection unconfirmed"),
    "4.3": ("Cam Valley WRC", "IDP Peasedown-area review; site connection unconfirmed"),
    "4.4": ("Radstock WRC", "IDP names North Radstock; connection unconfirmed"),
    "4.5": ("Radstock WRC", "IDP names Writhlington; direct route is a proposal"),
    "4.6": ("Radstock WRC", "IDP names Haydon; connection unconfirmed"),
    "4.7": ("Radstock WRC", "IDP names Westfield; employment load unquantified"),
    "5.5": ("Farmborough WRC", "IDP names South Farmborough; connection unconfirmed"),
    "5.6": ("Unconfirmed", "West Timsbury route not established by IDP"),
    "5.7": ("Cam Valley WRC", "IDP names East Timsbury; connection unconfirmed"),
    "5.9": ("Paulton WRC", "IDP names Clutton village; site connection unconfirmed"),
    "5.11": ("Paulton WRC", "IDP names Temple Cloud village; site connection unconfirmed"),
    "5.13": ("Chew Stoke WRC", "IDP Chew Stoke/Bishop Sutton group; connection unconfirmed"),
    "5.14": ("Chew Stoke WRC", "IDP Chew Stoke/Bishop Sutton group; connection unconfirmed"),
})
for number in range(11, 16):
    WASTEWATER[f"4.{number}"] = ("Paulton WRC", "IDP Paulton/Farrington Gurney village group; site connection unconfirmed")

TRANSPORT = {}
for number in range(1, 9):
    TRANSPORT[f"3.{number}"] = "North Keynsham access road/corridor: policy contribution review"
TRANSPORT["3.1"] = "North Keynsham strategic access road and railway crossing"
for policy in ("3.9", "3.13", "3.14"):
    TRANSPORT[policy] = "Hicks Gate/Whitchurch cross-boundary movement review"
TRANSPORT["3.12"] = "North Whitchurch school access host; no housing row"
for policy in ("5.6", "5.7"):
    TRANSPORT[policy] = "A39/Timsbury Road junction and Service 100"


def main():
    inventory = json.loads(INVENTORY.read_text())["records"]
    assert len(inventory) == 58
    assets = {}
    with ASSETS.open(newline="") as stream:
        for row in csv.DictReader(stream):
            assets[row["asset_id"]] = row["receiving_asset"]
    links = {}
    with LINKS.open(newline="") as stream:
        for row in csv.DictReader(stream):
            links.setdefault(row["allocation_id"], []).append(row)
    assert sum(map(len, links.values())) == 38
    rows = []
    for record in inventory:
        policy = record["policy"]
        area = record["area"]
        dwelling = record["dwelling_model"]
        if not dwelling["included"]:
            gp = "No allocated dwelling demand; GP patient demand not assigned"
        elif policy in ("3.9", "3.12", "3.13", "3.14"):
            gp = "BSW/BNSSG cross-boundary review; receiving practice unassigned"
        elif area == "Bath":
            gp = "Bath's four PCNs; receiving practice unassigned"
        elif area == "Keynsham and northern corridor":
            gp = "Keynsham PCN review area; receiving practice unassigned"
        else:
            gp = "Three Valleys/rural review area; receiving practice unassigned"
        area_name, basis = WASTEWATER.get(
            policy, ("Unassigned", "No site-to-works link established in checked IDP"))
        school_links = [link for link in links.get(policy, [])
                        if link["infrastructure_type"] in ("primary", "secondary", "post16")]
        named_schools = "; ".join(
            f'{assets[link["asset_id"]]} ({link["confidence"].lower()})'
            for link in school_links) or "Unassigned in model"
        if policy == "3.12":
            named_schools = "North Whitchurch secondary school site (host; no housing demand)"
        rows.append({
            "policy": policy,
            "site": record["site"],
            "dwelling_scope_status": dwelling["status"],
            "wastewater_review_area": area_name,
            "wastewater_basis": basis,
            "school_candidate_links": named_schools,
            "gp_review_area": gp,
            "shared_transport_review": TRANSPORT.get(policy, "No shared route assigned"),
        })
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert len({row["policy"] for row in rows}) == 58


if __name__ == "__main__":
    main()
