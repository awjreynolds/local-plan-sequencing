"""Shared, dependency-free infrastructure evidence utilities."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "infrastructure"
OUTPUT = ROOT / "outputs" / "infrastructure"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(text: str) -> str:
    return " ".join(text.replace("\u2011", "-").replace("\u2019", "'").split())


def pdf_pages(path: Path) -> list[str]:
    result = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], capture_output=True, check=True
    )
    pages = result.stdout.decode("utf-8").split("\f")
    return pages[:-1] if not pages[-1].strip() else pages


def number(value: str | int | float | Decimal | None) -> Decimal | None:
    if value is None or value == "":
        return None
    result = Decimal(str(value).replace(",", ""))
    if not result.is_finite():
        raise ValueError(f"Non-finite number: {value}")
    return result


def display(value: Decimal | None, places: int = 4) -> str:
    if value is None:
        return ""
    return format(value.quantize(Decimal(10) ** -places), "f").rstrip("0").rstrip(".") or "0"


def housing_bounds(text: str) -> tuple[Decimal | None, Decimal | None, str]:
    """Preserve open bounds and unknowns in the existing housing inventory."""
    if re.fullmatch(r"\d+", text):
        return number(text), number(text), "NOMINAL"
    if match := re.fullmatch(r"(\d+)-(\d+)", text):
        return number(match[1]), number(match[2]), "RANGE"
    if match := re.fullmatch(r">=(\d+)(?: / mixed)?", text):
        return number(match[1]), None, "LOWER_BOUND"
    if match := re.fullmatch(r"(\d+) within B&NES", text):
        return number(match[1]), number(match[1]), "BANES_COMPONENT_ONLY"
    if text in {"unquantified", "mixed"}:
        return None, None, "UNQUANTIFIED"
    raise ValueError(f"Unrecognised housing expression: {text!r}")


def policy_sort(policy: str) -> tuple[int, ...]:
    return tuple(int(part) for part in policy.split("."))


def evidence_ref(source: dict, pdf_page: int, text: str, **extra) -> dict:
    """PDF page is always one-based; printed page is an independent locator."""
    printed = re.search(r"Page:\s*(\d+)", text)
    return {
        "source_id": source["source_id"],
        "source_document": source["path"],
        "source_pdf_page": pdf_page,
        "source_page": printed[1] if printed else "",
        "source_date": source.get("source_date", ""),
        "source_kind": source["source_kind"],
        **extra,
    }


def publish_output_directory(staging: Path, destination: Path) -> None:
    """Publish a complete generation, restoring the previous generation if rename fails."""
    previous = Path(tempfile.mkdtemp(prefix=".infrastructure-previous-", dir=destination.parent))
    previous.rmdir()
    had_previous = destination.exists()
    try:
        if had_previous:
            destination.rename(previous)
        try:
            staging.rename(destination)
        except BaseException:
            if had_previous:
                previous.rename(destination)
            raise
    finally:
        if previous.exists() and destination.exists():
            shutil.rmtree(previous)
