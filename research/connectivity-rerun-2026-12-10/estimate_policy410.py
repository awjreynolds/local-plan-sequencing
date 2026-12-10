"""Illustrative four-point screen for the unmapped town-centre framework policy."""

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from statistics import fmean
from urllib.parse import urlencode

from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import extract_connectivity as ex

OUT = ROOT / "outputs/connectivity-rerun-2026-12-10"
REF = ROOT / "references/connectivity-rerun-2026-12-10/policy410"
REF.mkdir(parents=True, exist_ok=True)
EXAMPLES = [
    ("High Street North", "Sainsbury's Midsomer Norton High Street", "Sainsbury's", 51.2865146, -2.4820895),
    ("High Street East", "Lidl Midsomer Norton High Street", "Lidl", 51.2883223, -2.4793639),
    ("Excelsior Terrace", "Excelsior Terrace, Midsomer Norton, Bath and North East Somerset", "Excelsior Terrace", 51.2858258, -2.4796332),
    ("High Street South", "South Road Midsomer Norton", "South Road", 51.2854277, -2.4810858),
]


def get(url, headers=()):
    return subprocess.run(["curl", "-fLsS", "--retry", "1", "--max-time", "35", *headers, url],
                          capture_output=True, check=True).stdout


features, geometries, tree = ex.ruc_index()
matrix = json.loads(ex.MATRIX.read_text())["S46"]
records = []
for area, query, expected_name, lat, lon in EXAMPLES:
    url = "https://nominatim.openstreetmap.org/search?" + urlencode({"q": query, "format": "jsonv2", "limit": 5})
    body = get(url, ("-H", "User-Agent: localplan-connectivity-audit/1.0 (public research)"))
    (REF / f"geocode-{area.lower().replace(' ', '-')}.json").write_bytes(body)
    geocodes = json.loads(body)
    assert any(expected_name.casefold() in g["display_name"].casefold() and
               abs(float(g["lat"])-lat)<1e-6 and abs(float(g["lon"])-lon)<1e-6 for g in geocodes), area
    tx, ty = ex.lonlat_to_tile(lon, lat)
    cells = {}
    for x in range(tx-1, tx+2):
        for y in range(ty-1, ty+2):
            tile_url = ex.TILE_URL.format(x=x,y=y)
            content = get(tile_url)
            (REF / f"15-{x}-{y}.pbf").write_bytes(content)
            for cell in ex.decode_cells(content,x,y):
                if cell.square_id in cells:
                    assert cells[cell.square_id].score == cell.score
                cells[cell.square_id] = cell
    easting,northing = ex.TO_BNG.transform(lon,lat)
    selected = min(cells.values(), key=lambda c: c.centre.distance(Point(easting,northing)))
    code,_,oa_ids = ex.classify_ruc(selected,features,geometries,tree)
    peer = ex.RUC_TO_PEER.get(code)
    pct, display = ex.percentile(selected.score,matrix["ruralUrban"][peer]) if peer else (None,"UNKNOWN")
    records.append({"opportunity_area": area, "reference_feature": expected_name,
                    "reference_latitude": lat, "reference_longitude": lon, "geocode_url": url,
                    "square_id": selected.square_id, "distance_to_square_centre_m": round(selected.centre.distance(Point(easting,northing)),1),
                    "overall_score": selected.score, "ons_ruc2011": code, "oa11cd": oa_ids,
                    "peer_group": peer, "peer_percentile_display": display,
                    "tile_url": ex.TILE_URL.format(x=selected.tile_x,y=selected.tile_y)})

with (OUT / "policy410-point-estimate.csv").open("w",newline="") as handle:
    writer=csv.DictWriter(handle,fieldnames=list(records[0]))
    writer.writeheader();writer.writerows(records)
mean_score=fmean(float(r["overall_score"]) for r in records)
peers={r["peer_group"] for r in records}
if len(peers)==1:
    pct,pct_display=ex.percentile(mean_score,matrix["ruralUrban"][next(iter(peers))])
    estimated_grade=ex.grade(pct)
else:
    estimated_grade=""
    pct_display="UNKNOWN_MIXED_REFERENCE_POINTS"
summary={"policy":"4.10", "method":"four named reference features, nearest DfT square to each, equal-weight arithmetic mean; point proxy only",
         "mean_score":mean_score,"sample_count":len(records),"peer_groups":sorted(peers),
         "peer_percentile_display":pct_display,"illustrative_grade":estimated_grade,
         "boundary_status":"No numbered Policy 4.10 polygon in Council sitesv100 KMZ; this framework covers multiple opportunity areas",
         "source":"Council 2025 masterplan physical p51; OSM Nominatim named-feature coordinates captured 10 December 2026"}
(OUT / "policy410-point-estimate.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary,indent=2))
