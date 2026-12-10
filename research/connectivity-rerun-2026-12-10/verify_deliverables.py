"""Cross-check saved Excel and PDFs against the recalculated site data."""

import csv
import hashlib
import json
import re
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/connectivity-rerun-2026-12-10"
rows = list(csv.DictReader((OUT / "site-comparison.csv").open(newline="")))
samples = list(csv.DictReader((OUT / "allocation_connectivity_grid_samples.csv").open(newline="")))
manifest = json.loads((ROOT / "references/connectivity-rerun-2026-12-10/manifest.json").read_text())
summary = json.loads((OUT / "comparison-summary.json").read_text())
assert len(rows)==58 and len(samples)==1009
assert len({r["policy"] for r in rows})==58
assert summary["rerun_all_scored"]==58 and summary["rerun_band_supported_grades"]==49
assert summary["rerun_conservative_floor_grades"]==8 and summary["rerun_point_proxy_grades"]==1
assert summary["paired_rank_sites"]==34
assert manifest["dft_tiles"]["count"]==350 and manifest["dft_tiles"]["changed"]==0
assert manifest["ons_banes"]["matched_features"]==583 and manifest["ons_unknown_samples_checked"]==93
assert not manifest["ons_unresolved_samples"]

xlsx = OUT / "Banes_connectivity_recalculated_10_December_2026.xlsx"
wb = load_workbook(xlsx,read_only=False,data_only=True)
assert wb.sheetnames == ["Site comparison","Submitted vs rerun","Site history","Sample audit","Sources and rules"]
site_sheet = wb["Site comparison"]
assert "ConnectivitySites" in site_sheet.tables
assert site_sheet.tables["ConnectivitySites"].ref=="B6:S64"
assert site_sheet.tables["ConnectivitySites"].autoFilter is not None
for i,source in enumerate(rows,start=7):
    values=[site_sheet.cell(i,j).value for j in range(2,20)]
    assert values[0]==source["policy"] and values[1]==source["site"], (i,values[:2])
    assert (values[2] or "")==source["published_council_grade"]
    assert (values[4] or "")==source["my_grade_display"]
    assert values[5]==int(source["my_full_grade_position"])
    assert values[9]==float(source["raw_s46_mean"])
    assert values[10]==int(source["sampled_squares"])
    if source["signed_shift_earlier_positive"]:
        assert values[8]==int(source["signed_shift_earlier_positive"])
    else:
        assert values[8] is None
assert "SquareAudit" in wb["Sample audit"].tables
assert wb["Sample audit"].tables["SquareAudit"].ref=="B6:H1015"
for i,source in enumerate(samples,start=7):
    assert wb["Sample audit"].cell(i,2).value==source["policy"]
    assert wb["Sample audit"].cell(i,3).value==source["square_id"]
    assert wb["Sample audit"].cell(i,4).value==float(source["overall_score"])
assert not any(isinstance(cell.value,str) and cell.value.startswith(("#REF!","#VALUE!","#DIV/0!","#NAME?","#N/A")) for sh in wb for row in sh for cell in row)
wb.close()

appendix=OUT / "Banes_connectivity_site_appendix_10_December_2026.pdf"
pdf=PdfReader(appendix)
assert len(pdf.pages)==2
text=" ".join(re.sub(r"\s+"," ",page.extract_text()) for page in pdf.pages)
for row in rows:
    site=re.sub(r"\s+"," ",row["site"])
    found=text.find(site)
    assert found>=0, (row["policy"],site)
    tail=text[found+len(site):found+len(site)+180]
    assert row["my_grade_display"] in tail,(row["policy"],row["my_grade_display"],tail)
    if row["council_source_pdf_page"]:
        assert row["council_source_pdf_page"] in tail,(row["policy"],row["council_source_pdf_page"],tail)
    if row["missing_independent_reason"]:
        assert "No unique grade" in text or row["policy"]=="4.10"
page=OUT / "Replacement_grading_page_15_December_2026.pdf"
single=PdfReader(page)
assert len(single.pages)==1
page_text=single.pages[0].extract_text()
for term in ("58 numbered policies","Forty-nine","North Keynsham","Farrington Gurney South","South Saltford","policy references"):
    assert term in page_text,term
for policy,letter in (("4.15","A"),("3.8","G"),("3.1","I"),("4.10","C")):
    row=next(r for r in rows if r["policy"]==policy)
    assert row["my_grade"]==letter

files=[xlsx,appendix,page,OUT/"site-comparison.csv",OUT/"allocation_connectivity_summary.csv",OUT/"allocation_connectivity_grid_samples.csv"]
result={"status":"PASS","sites":58,"sample_squares":1009,"paired_rank_sites":34,
        "excel_table_rows":58,"excel_sample_rows":1009,"appendix_pages":2,"replacement_pages":1,
        "checked_files":{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}}
(OUT/"verification.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checked_files"},indent=2))
