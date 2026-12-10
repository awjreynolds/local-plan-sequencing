"""Register new originals dropped into a council case's sources folder."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from check_council import check_council, hash_file, source_files


def register_sources(case_dir: Path) -> list[str]:
    """Append new paths in sorted order; never bless a changed registered file."""
    _, errors = check_council(case_dir, check_unregistered=False, check_evidence_refs=False)
    if errors:
        raise ValueError("\n".join(errors))
    root = (case_dir / "sources").resolve()
    manifest_path = case_dir / "evidence" / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    known_paths = {row["path"] for row in manifest["sources"]}
    known_ids = {row["source_id"] for row in manifest["sources"]}
    additions = []
    for relative, path in source_files(case_dir):
        if relative in known_paths:
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"source must be a regular file under sources/: {relative}")
        source_id = "src-" + hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
        if source_id in known_ids:
            raise ValueError(f"generated source ID collision: {relative}")
        known_ids.add(source_id)
        additions.append({"source_id": source_id, "path": relative, "sha256": hash_file(path)})
    manifest["sources"].extend(additions)
    if additions:
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return [row["path"] for row in additions]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_dir", type=Path)
    args = parser.parse_args()
    try:
        additions = register_sources(args.case_dir)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    for path in additions:
        print(f"registered {path}")
    print(f"Registered {len(additions)} new sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
