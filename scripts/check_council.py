"""Check a council case's structure and retained source hashes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from infrastructure_common import norm


REQUIRED_DIRS = ("sources", "evidence", "inputs", "outputs", "reviews", "decisions")
REQUIRED_FILES = ("case.json", "evidence/source-manifest.json", "inputs/plan.json")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SOURCE_PLACEHOLDERS = {"sources/README.md", "sources/.gitkeep", "sources/.DS_Store"}
LOCATOR_FIELDS = ("source_page", "source_pdf_page", "source_locator")
PAGE_LINE = re.compile(r"(?:\b(?:page|pages|p\.?|pp\.?|line|lines)\s*\d+\b|^\d+$)", re.I)


def source_locators(row: dict) -> dict[str, str]:
    """Return explicit page/line locators without treating an absent field as a match."""
    return {key: str(row[key]).strip() for key in LOCATOR_FIELDS
            if row.get(key) is not None and str(row[key]).strip()}


def _matches_text_quote(quote: object, locators: dict[str, str], lines: list[str]) -> bool:
    """Match a retained plain-text excerpt within a one-based line or range."""
    if not isinstance(quote, str) or not norm(quote):
        return False
    locator = locators.get("source_locator") or locators.get("source_page", "")
    span = re.fullmatch(r"lines?\s+(\d+)(?:\s*[-–]\s*(\d+))?", locator, re.I)
    if not span:
        return False
    start, end = int(span[1]), int(span[2] or span[1])
    return (1 <= start <= end <= len(lines)
            and norm(quote) in norm(" ".join(lines[start - 1:end])))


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
                  check_evidence_refs: bool = True,
                  source_bound: bool = False) -> tuple[int, list[str]]:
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
    external_evidence = (plan.get("evidence") if isinstance(plan, dict) else None)
    has_external = isinstance(external_evidence, list) and any(
        isinstance(row, dict) and row.get("evidence_status") == "EXTERNAL_REVIEWED"
        for row in external_evidence
    )
    if (require_sources or (source_bound and not has_external)) and not sources:
        errors.append("source manifest has no retained originals")
    ids: set[str] = set()
    registered_paths: set[str] = set()
    paths_by_id: dict[str, str] = {}
    verified_text: dict[str, Path] = {}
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
        if isinstance(source_id, str) and source_id:
            paths_by_id[source_id] = value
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
        elif source_bound and path.suffix.lower() in {".txt", ".md"}:
            verified_text[value] = path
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
    if source_bound:
        if not isinstance(plan, dict) or not isinstance(plan.get("allocations"), list) or not plan["allocations"]:
            errors.append("source-bound case needs at least one allocation")
        evidence = plan.get("evidence") if isinstance(plan, dict) else None
        evidence_by_id: dict[str, dict] = {}
        if not isinstance(evidence, list) or not evidence:
            errors.append("source-bound case needs evidence records")
        else:
            evidence_ids: set[str] = set()
            for row in evidence:
                if not isinstance(row, dict):
                    errors.append("source-bound evidence record must be an object")
                    continue
                evidence_id = row.get("evidence_id")
                if not isinstance(evidence_id, str) or not evidence_id:
                    errors.append("source-bound evidence record needs evidence_id")
                    continue
                if evidence_id in evidence_ids:
                    errors.append(f"duplicate evidence_id: {evidence_id}")
                evidence_ids.add(evidence_id)
                evidence_by_id[evidence_id] = row
                status = row.get("evidence_status")
                reference = row.get("source_ref")
                locators = source_locators(row)
                if status == "RETAINED_ORIGINAL":
                    if not isinstance(reference, str) or reference not in registered_paths:
                        errors.append(f"evidence {evidence_id} needs an exact registered sources/ path")
                    if not isinstance(row.get("source_id"), str) or paths_by_id.get(row["source_id"]) != reference:
                        errors.append(f"evidence {evidence_id} source_id must match the source manifest")
                    if not locators or not all(PAGE_LINE.search(value) for value in locators.values()):
                        errors.append(f"evidence {evidence_id} needs a page or line locator")
                elif status == "EXTERNAL_REVIEWED":
                    try:
                        parsed = urlsplit(reference) if isinstance(reference, str) else None
                    except ValueError:
                        parsed = None
                    if not parsed or parsed.scheme != "https" or not parsed.netloc:
                        errors.append(f"evidence {evidence_id} needs an HTTPS public URL")
                    if not SHA256.fullmatch(str(row.get("source_sha256", ""))):
                        errors.append(f"evidence {evidence_id} needs a recorded source SHA-256")
                    try:
                        retrieved = row.get("retrieved_date", "")
                        if not isinstance(retrieved, str) or date.fromisoformat(retrieved).isoformat() != retrieved:
                            raise ValueError
                    except ValueError:
                        errors.append(f"evidence {evidence_id} needs a YYYY-MM-DD retrieval date")
                    if not locators or not all(PAGE_LINE.search(value) for value in locators.values()):
                        errors.append(f"evidence {evidence_id} needs a page or line locator")
                elif status in {"ASSUMPTION", "UNKNOWN"}:
                    if not isinstance(row.get("basis"), str) or not row["basis"].strip():
                        errors.append(f"evidence {evidence_id} {status.lower()} needs a basis")
                    if reference not in (None, ""):
                        errors.append(f"evidence {evidence_id} {status.lower()} must not cite an unverified source_ref")
                else:
                    errors.append(f"evidence {evidence_id} needs explicit evidence_status")
        inventory = read_json("inputs/site-inventory.json")
        site_rows = inventory.get("sites") if isinstance(inventory, dict) else None
        if not isinstance(site_rows, list) or not site_rows:
            errors.append("source-bound case needs a populated site inventory")
        else:
            site_ids = [row.get("allocation_id") for row in site_rows if isinstance(row, dict)]
            if len(site_ids) != len(site_rows) or not all(isinstance(value, str) and value for value in site_ids):
                errors.append("site inventory needs an allocation_id for every site")
            elif len(set(site_ids)) != len(site_ids):
                errors.append("site inventory has duplicate allocation IDs")
            plan_rows = plan.get("allocations") if isinstance(plan, dict) else None
            plan_ids = {row.get("allocation_id") for row in plan_rows
                        if isinstance(row, dict)} if isinstance(plan_rows, list) else set()
            if set(site_ids) != plan_ids:
                errors.append("site inventory and plan allocation IDs differ")
            for row in site_rows:
                if not isinstance(row, dict):
                    continue
                refs = row.get("evidence_ids")
                if not isinstance(refs, list) or not refs or any(ref not in evidence_by_id for ref in refs):
                    errors.append(f"site inventory {row.get('allocation_id', '<unnamed>')} needs known evidence_ids")
        if isinstance(plan, dict) and isinstance(plan.get("allocations"), list):
            for row in plan["allocations"]:
                if not isinstance(row, dict):
                    continue
                refs = row.get("evidence_ids")
                if not isinstance(refs, list) or not refs or any(ref not in evidence_by_id for ref in refs):
                    errors.append(f"allocation {row.get('allocation_id', '<unnamed>')} needs known evidence_ids")
        ledger = read_json("evidence/claim-ledger.json")
        claims = ledger.get("claims") if isinstance(ledger, dict) else None
        if not isinstance(claims, list) or not claims:
            errors.append("source-bound case needs a populated claim ledger")
        else:
            claim_ids: set[str] = set()
            text_lines: dict[str, list[str]] = {}
            for claim in claims:
                if not isinstance(claim, dict):
                    errors.append("claim ledger row must be an object")
                    continue
                evidence_id = claim.get("evidence_id")
                if not isinstance(evidence_id, str) or evidence_id not in evidence_by_id:
                    errors.append(f"claim ledger has unknown evidence_id: {evidence_id}")
                    continue
                if evidence_id in claim_ids:
                    errors.append(f"duplicate claim ledger evidence_id: {evidence_id}")
                claim_ids.add(evidence_id)
                fact = evidence_by_id[evidence_id]
                fact_locators = source_locators(fact)
                claim_locators = source_locators(claim)
                if claim.get("source_id") != fact.get("source_id") or not fact_locators or claim_locators != fact_locators:
                    errors.append(f"claim ledger source locator differs for evidence {evidence_id}")
                if not (claim.get("quote") or claim.get("calculation_inputs")) or not claim.get("interpretation"):
                    errors.append(f"claim ledger evidence {evidence_id} needs quote or inputs and interpretation")
                reference = fact.get("source_ref")
                if (fact.get("evidence_status") == "RETAINED_ORIGINAL"
                        and isinstance(reference, str) and reference in verified_text
                        and "quote" in claim and claim["quote"] not in (None, "")):
                    if reference not in text_lines:
                        try:
                            text_lines[reference] = verified_text[reference].read_text(
                                encoding="utf-8-sig").splitlines()
                        except UnicodeDecodeError:
                            errors.append(f"{reference} needs UTF-8 text for quote checks")
                            continue
                    if not _matches_text_quote(claim["quote"], fact_locators, text_lines[reference]):
                        errors.append(f"claim {evidence_id} quote needs matching text at the cited lines of {reference}")
            for evidence_id, fact in evidence_by_id.items():
                if fact.get("evidence_status") in {"RETAINED_ORIGINAL", "EXTERNAL_REVIEWED"} and evidence_id not in claim_ids:
                    errors.append(f"factual evidence {evidence_id} is missing from claim ledger")
    return len(sources), errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_dir", type=Path)
    parser.add_argument("--require-sources", action="store_true",
                        help="fail if no original source files are retained")
    parser.add_argument("--source-bound", action="store_true",
                        help="require traceable evidence and matching site inventory; does not approve interpretation")
    args = parser.parse_args()
    count, errors = check_council(args.case_dir, args.require_sources, source_bound=args.source_bound)
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print(f"Checked {args.case_dir}: {count} retained sources match their hashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
