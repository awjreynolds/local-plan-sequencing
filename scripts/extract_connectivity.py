# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "httpx>=0.28,<1",
#   "mapbox-vector-tile>=2.2,<3",
#   "pyproj>=3.7,<4",
#   "shapely>=2.1,<3",
# ]
# ///
"""Extract DfT 100 m Overall connectivity cells for the Reg 19 site inventory."""

from __future__ import annotations

import csv
import argparse
import hashlib
import json
import math
import os
import sys
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import pairwise
from pathlib import Path
from statistics import fmean, median
from typing import Any

import httpx
import mapbox_vector_tile
from pyproj import Transformer
from shapely.geometry import Point, box, mapping, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree
from build_published_geography import parse_kml

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "data" / "allocations.csv"
TYPED_INVENTORY = ROOT / "data/consultation-2026-09-18/published-allocation-inventory.json"
RUC = Path(os.environ.get("LOCALPLAN_RUC_PATH", ROOT / "sources" / "ons_ruc2011_banes_oa.geojson"))
MATRIX = Path(os.environ.get("LOCALPLAN_MATRIX_PATH", ROOT / "sources" / "dft" / "connectivity-matrix.json"))
TILE_CACHE = Path(os.environ.get("LOCALPLAN_TILE_CACHE", ROOT / "data" / "raw" / "dft_tiles_z15"))
OUT = Path(os.environ.get("LOCALPLAN_CONNECTIVITY_OUTPUT_DIR", ROOT / "outputs"))
TILE_URL = "https://connectivity-tool-lite.dft.gov.uk/maptiles/scores/15/{x}/{y}.pbf"
Z = 15

TO_BNG = Transformer.from_crs(4326, 27700, always_xy=True)
TO_WGS = Transformer.from_crs(27700, 4326, always_xy=True)

RUC_TO_PEER = {
    "A1": "urbanMajorConurbation",
    "B1": "urbanMinorConurbation",
    "C1": "urbanCityAndTown",
    "C2": "urbanCityAndTown",
    "D1": "ruralTownAndFringe",
    "D2": "ruralTownAndFringe",
    "E1": "ruralVillage",
    "E2": "ruralVillage",
    "F1": "ruralHamletsAndIsolatedDwellings",
    "F2": "ruralHamletsAndIsolatedDwellings",
}
PEER_LABEL = {
    "urbanMajorConurbation": "Urban major conurbation",
    "urbanMinorConurbation": "Urban minor conurbation",
    "urbanCityAndTown": "Urban city & town",
    "ruralTownAndFringe": "Rural town & fringe",
    "ruralVillage": "Rural village",
    "ruralHamletsAndIsolatedDwellings": "Rural hamlets / isolated",
}


@dataclass(frozen=True)
class GridCell:
    square_id: str
    easting: int
    northing: int
    score: float
    tile_x: int
    tile_y: int

    @property
    def centre(self) -> Point:
        return Point(self.easting, self.northing)

    @property
    def polygon(self):
        return box(self.easting - 50, self.northing - 50, self.easting + 50, self.northing + 50)


def load_features(path: Path, key: str) -> dict[str, dict[str, Any]]:
    data = json.loads(path.read_text())
    result: dict[str, dict[str, Any]] = {}
    for feature in data["features"]:
        value = feature["id"] if key == "id" else feature["properties"].get(key)
        if value:
            result[str(value).casefold()] = feature
    return result


def lonlat_to_tile(lon: float, lat: float) -> tuple[int, int]:
    n = 2**Z
    x = int((lon + 180.0) / 360.0 * n)
    lat_rad = math.radians(max(min(lat, 85.05112878), -85.05112878))
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x, y


def fetch_tile(client: httpx.Client, x: int, y: int, cache: Path = TILE_CACHE) -> tuple[bytes, str]:
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"15-{x}-{y}.pbf"
    if not path.exists():
        response = client.get(TILE_URL.format(x=x, y=y))
        response.raise_for_status()
        path.write_bytes(response.content)
        path.with_suffix(".capture.json").write_text(json.dumps({
            "url": TILE_URL.format(x=x, y=y),
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "sha256": hashlib.sha256(response.content).hexdigest(),
            "response_headers": {key: response.headers[key] for key in ("date", "etag", "last-modified", "content-type") if key in response.headers},
        }, indent=2) + "\n")
    content = path.read_bytes()
    return content, hashlib.sha256(content).hexdigest()


def tiles_for_geometry(geom_wgs) -> list[tuple[int, int]]:
    minx, miny, maxx, maxy = geom_wgs.bounds
    tx0, ty1 = lonlat_to_tile(minx, miny)
    tx1, ty0 = lonlat_to_tile(maxx, maxy)
    return [(x, y) for x in range(tx0 - 1, tx1 + 2) for y in range(ty0 - 1, ty1 + 2)]


def decode_cells(content: bytes, tile_x: int, tile_y: int) -> list[GridCell]:
    decoded = mapbox_vector_tile.decode(content)
    layer = decoded.get("default", {})
    cells: list[GridCell] = []
    for feature in layer.get("features", []):
        props = feature.get("properties", {})
        q, score = props.get("Q"), props.get("S46")
        if q is None or score is None:
            continue
        easting, northing = (int(v) for v in q.split("_"))
        cells.append(GridCell(q, easting, northing, float(score), tile_x, tile_y))
    return cells


def published_geometries(inventory):
    definitions = {(row["geometry_path"], row["geometry_sha256"], row["geometry_member"]) for row in inventory}
    if len(definitions) != 1 or any(row["geometry_source"] != "published_kmz" for row in inventory):
        raise ValueError("Current extraction requires one source-bound published KMZ")
    path, digest, member = next(iter(definitions))
    content = (ROOT / path).read_bytes()
    if hashlib.sha256(content).hexdigest() != digest:
        raise ValueError("Published KMZ hash changed")
    with zipfile.ZipFile(ROOT / path) as archive:
        sites, _ = parse_kml(archive.read(member))
    if set(sites) != {row["policy"] for row in inventory}:
        raise ValueError("Published KMZ and mapped inventory identities differ")
    return {policy: value[0] for policy, value in sites.items()}


def select_cells(geom_wgs, cells: list[GridCell], is_point: bool, geometry_label: str = "published allocation polygon") -> tuple[list[GridCell], str]:
    geom_bng = transform(TO_BNG.transform, geom_wgs)
    unique = {}
    for cell in cells:
        if cell.square_id in unique and unique[cell.square_id].score != cell.score:
            raise ValueError(f"Conflicting retained tile score for {cell.square_id}")
        unique.setdefault(cell.square_id, cell)
    if not unique:
        raise RuntimeError("No DfT cells decoded for allocation geometry")
    if is_point:
        selected = [min(unique.values(), key=lambda c: c.centre.distance(geom_bng))]
        return selected, "nearest 100 m cell to representative point"
    selected = [cell for cell in unique.values() if geom_bng.covers(cell.centre)]
    if selected:
        return sorted(selected, key=lambda c: c.square_id), f"cell centre covered by {geometry_label}"
    overlaps = [(cell.polygon.intersection(geom_bng).area, cell) for cell in unique.values() if cell.polygon.intersects(geom_bng)]
    if not overlaps:
        raise RuntimeError("No DfT grid cell intersects allocation geometry")
    return [max(overlaps, key=lambda item: (item[0], item[1].square_id))[1]], "maximum-overlap cell (no cell centre inside published polygon)"


def percentile(score: float, thresholds: dict[str, float]) -> tuple[float, str]:
    points = sorted((int(key[1:]), float(value)) for key, value in thresholds.items())
    if score < points[0][1]:
        return 5.0, "<10"
    if score >= points[-1][1]:
        return 95.0, ">=90"
    for (p0, s0), (p1, s1) in pairwise(points):
        if s0 <= score < s1:
            value = p0 + (score - s0) * (p1 - p0) / (s1 - s0)
            return value, f"{value:.1f}"
    raise AssertionError(score)


def grade(pct: float) -> str:
    if pct >= 90:
        return "A"
    if pct < 10:
        return "J"
    return {8: "B", 7: "C", 6: "D", 5: "E", 4: "F", 3: "G", 2: "H", 1: "I"}[int(pct // 10)]


def ruc_index(path: Path = RUC):
    data = json.loads(path.read_text())
    features = data["features"]
    geometries = [shape(feature["geometry"]) for feature in features]
    return features, geometries, STRtree(geometries)


def classify_ruc(cell: GridCell, features, geometries, tree) -> tuple[str, str, str]:
    lon, lat = TO_WGS.transform(cell.easting, cell.northing)
    point = Point(lon, lat)
    matches = []
    for index in tree.query(point):
        if geometries[index].covers(point):
            raw = str(features[index]["properties"].get("RUCOA11CD", ""))
            code = raw[-2:] if raw[-2:] in RUC_TO_PEER else raw
            matches.append((code, str(features[index]["properties"].get("oa11cd", ""))))
    codes = {code for code, _ in matches}
    ids = ";".join(sorted(oa for _, oa in matches))
    if len(codes) == 1 and next(iter(codes)) in RUC_TO_PEER:
        return next(iter(codes)), "ONS OA RUC2011 spatial join", ids
    return "", "UNKNOWN: no covering OA or invalid/ambiguous RUC code", ids


def peer_result(samples, matrix):
    """Never silently treat classified cells as a complete-site peer result."""
    if any(not item["ruc2011"] for item in samples):
        return None, "UNKNOWN_PEER_COVERAGE"
    peers = {RUC_TO_PEER[item["ruc2011"]] for item in samples}
    if len(peers) == 1:
        value, _ = percentile(fmean(item["overall_score"] for item in samples), matrix["ruralUrban"][next(iter(peers))])
        return value, "site mean interpolated against single observed peer class"
    if any(item.get("peer_tail_censored", False) or item["peer_percentile"] in (5.0, 95.0) for item in samples):
        return None, "UNAVAILABLE_MIXED_PEER_CENSORED_TAILS"
    return fmean(item["peer_percentile"] for item in samples), "mean per-cell peer percentiles; mixed observed classes"


def format_pct(value: float) -> str:
    if value < 10:
        return "<10"
    if value >= 90:
        return ">=90"
    return f"{value:.1f}"


def percentile_fields(prefix: str, value: float | None) -> dict:
    """Export a bounded display, never the computational tail representative."""
    return {
        f"{prefix}_percentile": round(value, 1) if value is not None and 10 <= value < 90 else None,
        f"{prefix}_percentile_display": format_pct(value) if value is not None else "UNKNOWN",
    }


def load_council_sites(path: Path, inventory_path: Path | None = None):
    """Load WGS84 polygons keyed by policy, retaining unmapped inventory rows."""
    source = json.loads(path.read_text())
    if source.get("type") != "FeatureCollection" or source.get("crs"):
        raise ValueError("Council sites must be a WGS84 GeoJSON FeatureCollection without a CRS override")
    geometries = {}
    names = {}
    for feature in source.get("features", []):
        props = feature.get("properties") or {}
        raw_policy, raw_site = props.get("policy"), props.get("site")
        if not isinstance(raw_policy, str) or not isinstance(raw_site, str):
            raise ValueError("Every GeoJSON feature needs unique non-empty policy and site properties")
        policy, site = raw_policy.strip(), raw_site.strip()
        if not policy or not site or policy in geometries:
            raise ValueError("Every GeoJSON feature needs unique non-empty policy and site properties")
        geom = shape(feature["geometry"])
        if geom.is_empty or not geom.is_valid or geom.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValueError(f"{policy}: expected a valid Polygon or MultiPolygon")
        if not (-180 <= geom.bounds[0] <= geom.bounds[2] <= 180 and -90 <= geom.bounds[1] <= geom.bounds[3] <= 90):
            raise ValueError(f"{policy}: coordinates must be WGS84 longitude and latitude")
        geometries[policy] = geom
        names[policy] = site
    if not geometries:
        raise ValueError("Council GeoJSON has no allocation polygons")
    if inventory_path is None:
        inventory = [{"policy": policy, "site": site} for policy, site in names.items()]
        unmapped = []
    else:
        with inventory_path.open(newline="") as handle:
            raw_inventory = list(csv.DictReader(handle))
        inventory = []
        for row in raw_inventory:
            policy, site = row.get("policy"), row.get("site")
            if not isinstance(policy, str) or not isinstance(site, str) or not policy.strip() or not site.strip():
                raise ValueError("Council inventory needs unique non-empty policy and site columns")
            inventory.append({**row, "policy": policy.strip(), "site": site.strip()})
        ids = [row["policy"] for row in inventory]
        if not inventory or len(set(ids)) != len(ids):
            raise ValueError("Council inventory needs unique non-empty policy and site columns")
        index = {row["policy"]: row for row in inventory}
        if set(geometries) - set(index):
            raise ValueError("GeoJSON contains policy IDs absent from the council inventory")
        if any(index[policy]["site"] != site for policy, site in names.items()):
            raise ValueError("GeoJSON and inventory site names differ for the same policy ID")
        unmapped = [{"policy": policy, "site": index[policy]["site"], "reason": "No polygon supplied", "score": None} for policy in ids if policy not in geometries]
        inventory = [index[policy] for policy in ids if policy in geometries]
    return inventory, geometries, unmapped


def parse_args(argv=None):
    supplied = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="Extract DfT S46 connectivity for B&NES or council-supplied WGS84 site polygons")
    parser.add_argument("--sites-geojson", type=Path, help="Council polygons with policy and site properties")
    parser.add_argument("--site-inventory", type=Path, help="Optional CSV of all policy,site rows, including unmapped policies")
    parser.add_argument("--ruc", type=Path, default=RUC, help="ONS 2011 OA RUC GeoJSON")
    parser.add_argument("--matrix", type=Path, default=MATRIX, help="DfT connectivity Matrix JSON")
    parser.add_argument("--tile-cache", type=Path, default=TILE_CACHE)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument("--geometry-date", help="Publication date of supplied polygons, YYYY-MM-DD")
    args = parser.parse_args(supplied)
    if args.site_inventory and not args.sites_geojson:
        parser.error("--site-inventory requires --sites-geojson")
    if args.sites_geojson and args.output_dir.resolve() == (ROOT / "outputs").resolve():
        parser.error("Council runs need a separate --output-dir so B&NES outputs are not overwritten")
    if args.sites_geojson and not any(item == "--ruc" or item.startswith("--ruc=") for item in supplied) and "LOCALPLAN_RUC_PATH" not in os.environ:
        parser.error("Council runs need an explicit --ruc or LOCALPLAN_RUC_PATH")
    if args.sites_geojson and not args.ruc.exists():
        parser.error("Council runs need an ONS RUC GeoJSON through --ruc or LOCALPLAN_RUC_PATH")
    if args.geometry_date:
        try:
            from datetime import date
            if date.fromisoformat(args.geometry_date).isoformat() != args.geometry_date:
                raise ValueError
        except ValueError:
            parser.error("--geometry-date must use YYYY-MM-DD")
    return args


def main(argv=None) -> None:
    args = parse_args(argv)
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    matrix = json.loads(args.matrix.read_text())["S46"]
    ruc_features, ruc_geometries, ruc_tree = ruc_index(args.ruc)
    custom = args.sites_geojson is not None
    if custom:
        inventory, geometries, unmapped = load_council_sites(args.sites_geojson, args.site_inventory)
    else:
        inventory = list(csv.DictReader(INVENTORY.open()))
        typed = json.loads(TYPED_INVENTORY.read_text())
        expected = {r["policy"] for r in typed["records"] if r["geometry"]["status"] == "PUBLISHED_KMZ_POLYGON"}
        if len(inventory) != 57 or len({r["policy"] for r in inventory}) != 57 or {r["policy"] for r in inventory} != expected:
            raise ValueError("Expected exact 57 published mapped policies")
        if any(r["typed_inventory_sha256"] != hashlib.sha256(TYPED_INVENTORY.read_bytes()).hexdigest() for r in inventory):
            raise ValueError("CSV projection is stale; export current typed inventory")
        geometries = published_geometries(inventory)
        unmapped = [{"policy": "4.10", "reason": "No numbered allocation polygon in published KMZ; no point or proxy inferred", "score": None}]
    initial_cache = {p.name for p in args.tile_cache.glob("*.pbf")}
    previous_provenance = json.loads((output_dir / "provenance.json").read_text()) if (output_dir / "provenance.json").exists() else {}

    all_samples: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    tile_hashes: dict[str, str] = {}
    tile_captures: dict[str, dict] = {}
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        for row in inventory:
            geom_wgs = geometries[row["policy"]]
            decoded: list[GridCell] = []
            for x, y in tiles_for_geometry(geom_wgs):
                content, digest = fetch_tile(client, x, y, args.tile_cache)
                tile_hashes[f"15/{x}/{y}"] = digest
                key = f"15/{x}/{y}"
                capture_path = args.tile_cache / f"15-{x}-{y}.capture.json"
                if capture_path.exists():
                    capture = json.loads(capture_path.read_text())
                    if capture["sha256"] != digest:
                        raise ValueError(f"Tile capture hash changed: {key}")
                    tile_captures[key] = capture
                elif key in previous_provenance.get("tile_captures", {}):
                    capture = previous_provenance["tile_captures"][key]
                    if capture["sha256"] != digest:
                        raise ValueError(f"Retained tile provenance hash changed: {key}")
                    tile_captures[key] = capture
                else:
                    known = previous_provenance.get("tile_sha256", {}).get(key) == digest
                    tile_captures[key] = {"sha256": digest, "url": TILE_URL.format(x=x,y=y), "retrieved_utc": None,
                                          "retained_by_utc": previous_provenance.get("generated_utc") if known else None,
                                          "qualification": "Legacy retained tile; exact retrieval time unavailable. Retained-by timestamp identifies prior extraction, not underlying score date."}
                decoded.extend(decode_cells(content, x, y))
            selected, selection_method = select_cells(geom_wgs, decoded, False, "input polygon" if custom else "published allocation polygon")
            site_samples: list[dict[str, Any]] = []
            for cell in selected:
                code, ruc_method, oa_ids = classify_ruc(cell, ruc_features, ruc_geometries, ruc_tree)
                peer = RUC_TO_PEER.get(code)
                peer_pct = percentile(cell.score, matrix["ruralUrban"][peer])[0] if peer else None
                tail_censored = peer_pct in (5.0, 95.0)
                lon, lat = TO_WGS.transform(cell.easting, cell.northing)
                sample = {
                    "policy": row["policy"],
                    "site": row["site"],
                    "square_id": cell.square_id,
                    "easting": cell.easting,
                    "northing": cell.northing,
                    "longitude": round(lon, 7),
                    "latitude": round(lat, 7),
                    "overall_score": cell.score,
                    "ruc2011": code,
                    "ons_spatial_ruc2011": code,
                    "oa2011_ids": oa_ids,
                    "peer_group": PEER_LABEL[peer] if peer else "UNKNOWN",
                    "peer_percentile": None if tail_censored else peer_pct,
                    "peer_percentile_display": format_pct(peer_pct) if peer_pct is not None else "UNKNOWN",
                    "peer_tail_censored": tail_censored,
                    "ruc_method": ruc_method,
                    "ons_spatial_ruc_method": ruc_method,
                    "tile": f"15/{cell.tile_x}/{cell.tile_y}",
                }
                site_samples.append(sample)
                all_samples.append(sample)

            scores = [item["overall_score"] for item in site_samples]
            mean_score = fmean(scores)
            ruc_counts = Counter(item["ruc2011"] for item in site_samples)
            spatial_ruc_counts = Counter(item["ons_spatial_ruc2011"] for item in site_samples)
            peer_counts = Counter(item["peer_group"] for item in site_samples)
            peer_pct, peer_method = peer_result(site_samples, matrix)
            national_pct, _ = percentile(mean_score, matrix["national"])
            summaries.append({
                **row,
                "score_mean": round(mean_score, 1),
                "score_median": round(median(scores), 1),
                "score_min": round(min(scores), 1),
                "score_max": round(max(scores), 1),
                "sample_cells": len(scores),
                "observed_ruc": "/".join(sorted(ruc_counts)),
                "ruc_cell_counts": "; ".join(f"{key}:{value}" for key, value in sorted(ruc_counts.items())),
                "ons_spatial_ruc": "/".join(sorted(spatial_ruc_counts)),
                "ons_spatial_ruc_cell_counts": "; ".join(f"{key}:{value}" for key, value in sorted(spatial_ruc_counts.items())),
                "observed_peer_groups": "; ".join(f"{key}:{value}" for key, value in sorted(peer_counts.items())),
                **percentile_fields("peer", peer_pct),
                "peer_comparison_available": peer_pct is not None,
                "independent_grade": grade(peer_pct) if peer_pct is not None else "",
                "peer_method": peer_method,
                "peer_known_cells": sum(bool(item["ruc2011"]) for item in site_samples),
                "peer_unknown_cells": sum(not item["ruc2011"] for item in site_samples),
                **percentile_fields("national", national_pct),
                "selection_method": selection_method,
            })

    summaries.sort(key=lambda item: (-float(item["score_mean"]), item["policy"]))
    summary_fields = list(summaries[0].keys())
    with (output_dir / "allocation_connectivity_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=summary_fields)
        writer.writeheader()
        writer.writerows(summaries)
    sample_fields = list(all_samples[0].keys())
    with (output_dir / "allocation_connectivity_grid_samples.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=sample_fields)
        writer.writeheader()
        writer.writerows(all_samples)
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": mapping(Point(item["longitude"], item["latitude"])), "properties": {k: v for k, v in item.items() if k not in {"longitude", "latitude"}}}
            for item in all_samples
        ],
    }
    (output_dir / "allocation_connectivity_grid_samples.geojson").write_text(json.dumps(geojson, indent=2) + "\n")
    provenance = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tile_url_template": TILE_URL,
        "tile_zoom": Z,
        "score_property": "S46",
        "tile_sha256": dict(sorted(tile_hashes.items())),
        "tile_captures": dict(sorted(tile_captures.items())),
        "tile_capture_counts": {"legacy_retained_exact_retrieval_unknown": sum(c.get("retrieved_utc") is None for c in tile_captures.values()),
                                "dated_retrieval_capture": sum(c.get("retrieved_utc") is not None for c in tile_captures.values())},
        "matrix_sha256": hashlib.sha256(args.matrix.read_bytes()).hexdigest(),
        "allocation_csv_sha256": hashlib.sha256((args.site_inventory or INVENTORY).read_bytes()).hexdigest() if not custom or args.site_inventory else None,
        "summary_csv_sha256": hashlib.sha256((output_dir / "allocation_connectivity_summary.csv").read_bytes()).hexdigest(),
        "samples_csv_sha256": hashlib.sha256((output_dir / "allocation_connectivity_grid_samples.csv").read_bytes()).hexdigest(),
        "samples_geojson_sha256": hashlib.sha256((output_dir / "allocation_connectivity_grid_samples.geojson").read_bytes()).hexdigest(),
        "extractor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "geometry_evidence_date": args.geometry_date or ("UNKNOWN" if custom else "2026-09-18"),
        "mapped_policies": len(inventory),
        "unmapped_policies": unmapped,
        "reused_tile_count": sum(f"15-{key.split('/')[1]}-{key.split('/')[2]}.pbf" in initial_cache for key in tile_hashes),
        "newly_fetched_tiles": [key for key in sorted(tile_hashes) if f"15-{key.split('/')[1]}-{key.split('/')[2]}.pbf" not in initial_cache],
        "tile_vintage_qualification": "Existing cache files are reused; missing tiles are fetched. Per-tile capture metadata and the reused/newly-fetched counts record the inputs used in this run. Capture time does not establish the underlying DfT score reference date or a common data vintage.",
        "ons_ruc_sha256": hashlib.sha256(args.ruc.read_bytes()).hexdigest(),
        "site_score_statistic": "arithmetic mean of S46 for cells whose centres are covered by input polygon; maximum-overlap cell if none; no point/proxy geometries" if custom else "arithmetic mean of S46 for cells whose centres are covered by published polygon; maximum-overlap cell if none; no point/proxy geometries",
        "homogeneous_peer_method": "linear interpolation of the site mean score against the applicable DfT peer thresholds",
        "heterogeneous_peer_method": "arithmetic mean of uncensored per-cell peer interpolations after OA-level RUC2011 spatial join; rank/grade unavailable if any cell is in a censored tail",
        "unknown_peer_method": "Any unknown cell leaves whole-site peer result/grade unknown; national score remains available",
        "tail_percentiles": "reported as <10 or >=90 because DfT publishes decile thresholds, not exact tail percentiles",
        "numeric_percentile_exports": "Censored peer and national tail values are null/blank; bounded displays and homogeneous analytical grades remain. Availability is explicit and does not depend on a populated numeric percentile.",
    }
    if custom:
        provenance.update({
            "geometry_source": "council_supplied_wgs84_geojson",
            "geometry_source_path": str(args.sites_geojson),
            "geometry_source_sha256": hashlib.sha256(args.sites_geojson.read_bytes()).hexdigest(),
            "site_inventory_path": str(args.site_inventory) if args.site_inventory else None,
            "site_inventory_sha256": hashlib.sha256(args.site_inventory.read_bytes()).hexdigest() if args.site_inventory else None,
            "inventory_scope": "full supplied policy inventory" if args.site_inventory else "mapped polygons only; unmapped policies not known",
        })
    else:
        provenance.update({
            "typed_inventory_sha256": hashlib.sha256(TYPED_INVENTORY.read_bytes()).hexdigest(),
            "published_kmz_path": inventory[0]["geometry_path"],
            "published_kmz_sha256": inventory[0]["geometry_sha256"],
            "published_kmz_member": inventory[0]["geometry_member"],
            "geometry_parser_sha256": hashlib.sha256((ROOT / "scripts/build_published_geography.py").read_bytes()).hexdigest(),
        })
    (output_dir / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"Wrote {len(summaries)} allocation summaries and {len(all_samples)} grid samples")


if __name__ == "__main__":
    main()
