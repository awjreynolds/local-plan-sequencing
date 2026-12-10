"""Create an evidence workspace for a local planning authority."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "council"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")


def init_council(slug: str, name: str, cases_dir: Path) -> Path:
    if not SLUG.fullmatch(slug):
        raise ValueError("slug must use lowercase letters, digits, and single hyphens")
    if not name.strip():
        raise ValueError("council name is required")
    destination = cases_dir / slug
    if destination.exists():
        raise FileExistsError(f"case already exists: {destination}")
    shutil.copytree(TEMPLATE, destination)
    for path in destination.rglob("*"):
        if path.is_file() and path.suffix in {".json", ".md"}:
            content = path.read_text(encoding="utf-8")
            content = content.replace("{{COUNCIL_SLUG}}", slug).replace("{{COUNCIL_NAME}}", name.strip())
            path.write_text(content, encoding="utf-8")
    return destination


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slug", help="lowercase case identifier, for example westshire")
    parser.add_argument("--name", required=True, help="display name of the council")
    parser.add_argument("--cases-dir", type=Path, default=ROOT / "cases",
                        help="parent folder for council cases")
    args = parser.parse_args()
    try:
        destination = init_council(args.slug, args.name, args.cases_dir)
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
