"""Fetch the public inputs recorded in the 10 December B&NES source manifest."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "references/connectivity-rerun-2026-12-10/manifest.json"
WORK = ROOT / "work"
CACHE = WORK / "tiles"
ONS_HASHES = ROOT / "data/ons-ruc-feature-hashes.json"


def relevant_ons_features(content):
    return sorted(({
        "geometry": feature["geometry"],
        "properties": {
            key: feature["properties"][key] for key in ("oa11cd", "RUCOA11CD")
        },
    } for feature in json.loads(content)["features"]), key=lambda feature: feature["properties"]["oa11cd"])


def ons_sha256(features):
    return hashlib.sha256(json.dumps(features, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verified_bytes(client, source, target, ons_digest=None):
    content = target.read_bytes() if target.exists() else None
    if content is None:
        response = client.get(source["url"])
        response.raise_for_status()
        content = response.content
    if hashlib.sha256(content).hexdigest() != source["sha256"]:
        if ons_digest is None or ons_sha256(relevant_ons_features(content)) != ons_digest:
            raise RuntimeError(f"Input SHA-256 differs from the December record: {source['url']}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(content)
    return content


def main():
    manifest = json.loads(MANIFEST.read_text())
    WORK.mkdir(exist_ok=True)
    with httpx.Client(timeout=45, follow_redirects=True) as client:
        kmz = manifest["council_kmz"]
        verified_bytes(client, kmz, ROOT / kmz["retained_path"])
        verified_bytes(client, manifest["dft_matrix"], WORK / "matrix.json")
        feature_sources = [manifest["ons_banes"], *manifest["ons_neighbour_queries"]]
        ons_digests = json.loads(ONS_HASHES.read_text())
        areas = {}
        for source in feature_sources:
            filename = source["file"]
            content = verified_bytes(client, source, WORK / filename, ons_digests[filename])
            for feature in relevant_ons_features(content):
                areas.setdefault(feature["properties"]["oa11cd"], feature)
        expected_areas = manifest["ons_banes"]["matched_features"] + manifest["ons_new_features"]
        if len(areas) != expected_areas:
            raise RuntimeError(f"Expected {expected_areas} ONS areas, got {len(areas)}")
        (WORK / "ons-ruc.geojson").write_text(json.dumps({
            "type": "FeatureCollection",
            "features": list(areas.values()),
        }))
        tiles = manifest["dft_tiles"]["records"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            for _ in pool.map(
                lambda tile: verified_bytes(client, tile, CACHE / Path(tile["retained_path"]).name),
                tiles,
            ):
                pass
    print(f"Verified the Council map, DfT Matrix, {len(tiles)} tiles and {len(areas)} ONS areas")


if __name__ == "__main__":
    main()
