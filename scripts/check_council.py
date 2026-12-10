"""Check a council case's structure and retained source hashes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath


REQUIRED_DIRS = ("sources", "evidence", "inputs", "outputs", "reviews", "decisions")
REQUIRED_FILES = ("case.json", "evidence/source-manifest.json", "inputs/plan.json")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SOURCE_PLACEHOLDERS = {"sources/README.md", "sources/.gitkeep", "sources/.DS_Store"}


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_files(case_dir: Path) -> list[tuple[str, Path]]:
    return sorted(
        ((path.relative_to(case_dir).as_posix(), path)
         for path in (case_dir / "sources").rglob("*")
         if (path.is_file() or path.is_symlink())
         and path.relative_to(case_dir).as_posix() not in SOURCE_PLACEHOLDERS),
        key=lambda item: item[0],
    )


def check_council(case_dir: Path, require_sources: bool = False,
                  check_unregistered: bool = True,
                  check_evidence_refs: bool = True) -> tuple[int, list[str]]:
    errors: list[str] = []
    for name in REQUIRED_DIRS:
        if not (case_dir / name).is_dir():
            errors.append(f"missing directory: {name}")
        elif name == "sources" and (case_dir / name).is_symlink():
            errors.append("sources directory must not be a symlink")
    for name in REQUIRED_FILES:
        if not (case_dir / name).is_file():
            errors.append(f"missing file: {name}")
    if errors:
        return 0, errors

    def read_json(name: str):
        try:
            return json.loads((case_dir / name).read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            errors.append(f"invalid {name}: {exc}")
            return None

    case = read_json("case.json")
    if not isinstance(case, dict) or not isinstance(case.get("slug"), str) or not case.get("slug"):
        errors.append("case.json needs a slug")
    elif case["slug"] != case_dir.name:
        errors.append("case.json slug does not match folder name")
    if not isinstance(case, dict) or not isinstance(case.get("name"), str) or not case["name"].strip():
        errors.append("case.json needs a council name")

    plan = read_json("inputs/plan.json")
    required_plan = {"scenario_id", "allocations", "evidence", "demands", "model", "rates"}
    if not isinstance(plan, dict) or not required_plan <= set(plan):
        errors.append("inputs/plan.json needs scenario_id, allocations, evidence, demands, model, and rates")

    manifest = read_json("evidence/source-manifest.json")
    sources = manifest.get("sources") if isinstance(manifest, dict) else None
    if not isinstance(sources, list):
        errors.append("source-manifest.json needs a sources array")
        return 0, errors
    if require_sources and not sources:
        errors.append("source manifest has no retained originals")
    ids: set[str] = set()
    registered_paths: set[str] = set()
    root = case_dir.resolve()
    for index, source in enumerate(sources, 1):
        label = f"source {index}"
        if not isinstance(source, dict):
            errors.append(f"{label} must be an object")
            continue
        source_id = source.get("source_id")
        if not isinstance(source_id, str) or not source_id:
            errors.append(f"{label} needs source_id")
        elif source_id in ids:
            errors.append(f"duplicate source_id: {source_id}")
        else:
            ids.add(source_id)
            label = source_id
        value = source.get("path")
        if not isinstance(value, str) or "\\" in value:
            errors.append(f"{label} needs a case-relative path under sources/")
            continue
        relative = PurePosixPath(value)
        if relative.is_absolute() or not relative.parts or relative.parts[0] != "sources" or ".." in relative.parts:
            errors.append(f"{label} path must stay under sources/")
            continue
        if value in registered_paths:
            errors.append(f"duplicate source path: {value}")
        registered_paths.add(value)
        path = (case_dir / value).resolve()
        if (case_dir / value).is_symlink() or not path.is_relative_to(root / "sources") or not path.is_file():
            errors.append(f"{label} source file is missing or escapes sources/: {value}")
            continue
        expected = source.get("sha256")
        if not isinstance(expected, str) or not SHA256.fullmatch(expected):
            errors.append(f"{label} needs a lowercase SHA-256 hash")
            continue
        actual = hash_file(path)
        if actual != expected:
            errors.append(f"{label} SHA-256 mismatch: {value}")
    if check_unregistered:
        for value, _ in source_files(case_dir):
            if value not in registered_paths:
                errors.append(f"unregistered original source: {value}")
    if check_evidence_refs and isinstance(plan, dict) and isinstance(plan.get("evidence"), list):
        by_id = {row.get("source_id"): row.get("path") for row in sources
                 if isinstance(row, dict) and isinstance(row.get("source_id"), str)}
        for row in plan["evidence"]:
            if not isinstance(row, dict):
                continue
            reference = row.get("source_ref")
            if not isinstance(reference, str):
                continue
            local_path = reference.removeprefix("./")
            if not local_path.startswith("sources/"):
                continue
            evidence_id = row.get("evidence_id", "<unnamed>")
            if local_path not in registered_paths:
                errors.append(f"evidence {evidence_id} cites unregistered source: {local_path}")
            source_id = row.get("source_id")
            if source_id and by_id.get(source_id) != local_path:
                errors.append(f"evidence {evidence_id} source_id does not match manifest path")
    return len(sources), errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_dir", type=Path)
    parser.add_argument("--require-sources", action="store_true",
                        help="fail if no original source files are retained")
    args = parser.parse_args()
    count, errors = check_council(args.case_dir, args.require_sources)
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print(f"Checked {args.case_dir}: {count} retained sources match their hashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
