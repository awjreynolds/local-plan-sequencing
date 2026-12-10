"""Print the replacement grading page and full site appendix."""

import csv
import html
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import simpleSplit
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "outputs/connectivity-rerun-2026-12-10"
with (OUT / "site-comparison.csv").open(newline="") as handle:
    rows = list(csv.DictReader(handle))
assert len(rows) == 58

green = colors.HexColor("#245849")
ink = colors.HexColor("#183126")
pale = colors.HexColor("#EAF2ED")
styles = getSampleStyleSheet()
small = ParagraphStyle("cell",parent=styles["Normal"],fontName="Helvetica",fontSize=7.2,leading=8.7,textColor=ink,spaceAfter=0)
small_center = ParagraphStyle("cellcentre",parent=small,alignment=TA_CENTER)
small_head = ParagraphStyle("head",parent=small,fontName="Helvetica-Bold",fontSize=7.3,leading=9,textColor=colors.white)
body = ParagraphStyle("body",parent=styles["Normal"],fontName="Helvetica",fontSize=10,leading=14,textColor=ink,spaceAfter=10)
title = ParagraphStyle("title",parent=styles["Heading1"],fontName="Helvetica-Bold",fontSize=18,leading=22,textColor=green,spaceAfter=12)


def para(value, style=small):
    return Paragraph(html.escape(str(value or "")),style)


def footer(canvas, doc):
    canvas.saveState()
    w,_ = doc.pagesize
    canvas.setStrokeColor(colors.HexColor("#A9BFB4"))
    canvas.line(20,24,w-20,24)
    canvas.setFont("Helvetica",7)
    canvas.setFillColor(ink)
    canvas.drawString(20,13,"B&NES connectivity rerun | checked 10 December 2026 | source and detailed audit in companion workbook")
    canvas.drawRightString(w-20,13,f"Page {doc.page}")
    canvas.restoreState()


columns = ["Policy","Site","Council 2025","PDF p.","My grade","Full pos.","Council pos. calc.","My pos. calc.","Shift + earlier","Mean S46","Squares","Grade status","Council grade note","My grade limit"]
data = [[para(x,small_head) for x in columns]]
for r in rows:
    council_note = r["missing_council_reason"] or (r["council_match"] if r["published_council_grade"] not in "ABCDEFGHIJ" else "")
    my_note = r["missing_independent_reason"] or (f"DfT peer interval {r['peer_lower_bound']} to {r['peer_upper_bound']} supports one letter" if r["peer_lower_bound"] else "")
    data.append([
        para(r["policy"],small_center),para(r["site"]),para(r["published_council_grade"],small_center),
        para(r["council_source_pdf_page"],small_center),para(r["my_grade_display"],small_center),
        para(r["my_full_grade_position"],small_center),para(r["council_position_calculated"],small_center),
        para(r["my_paired_position_calculated"],small_center),
        para(("+" if r["signed_shift_earlier_positive"] and int(r["signed_shift_earlier_positive"])>0 else "")+r["signed_shift_earlier_positive"],small_center),
        para(f"{float(r['raw_s46_mean']):.1f}",small_center),para(r["sampled_squares"],small_center),
        para(r["my_grade_status"]),para(council_note),para(my_note),
    ])

appendix = OUT / "Banes_connectivity_site_appendix_10_December_2026.pdf"
doc = SimpleDocTemplate(str(appendix),pagesize=landscape(A3),leftMargin=20,rightMargin=20,topMargin=26,bottomMargin=36,
                        title="B&NES site connectivity grades and rank comparison",author="Adam Reynolds, evidence working copy")
story = [Paragraph("District-wide site connectivity grades",title),
         Paragraph(html.escape("Numbers such as 4.15 are site policy references in the B&NES draft Local Plan. All 58 policies are scored. A is highest. Current evidence checked 10 December 2026."),body),
         Paragraph(html.escape("Council letters are published 2025 option grades. My letters use current allocation polygons, except Policy 4.10's named-point estimate. A floor is the lower grade of a DfT range spanning two letters. Full and paired positions are calculated competition ranks by letter. Positive shift means earlier. Raw S46 orders rows within ties for display only."),body)]
table = Table(data,colWidths=[36,180,44,36,72,45,45,45,48,50,38,128,160,223],repeatRows=1,hAlign="LEFT",splitByRow=1)
table.setStyle(TableStyle([
    ("BACKGROUND",(0,0),(-1,0),green),("VALIGN",(0,0),(-1,-1),"TOP"),
    ("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4),
    ("TOPPADDING",(0,0),(-1,-1),2),("BOTTOMPADDING",(0,0),(-1,-1),2),
    ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,pale]),
    ("LINEBELOW",(0,0),(-1,0),0.8,green),
    ("LINEBELOW",(0,1),(-1,-1),0.25,colors.HexColor("#CFDED5")),
]))
story.extend([table,Spacer(1,9),Paragraph(html.escape("Source: 2025 B&NES Options document map pages; September 2026 draft allocation inventory and KMZ; current DfT score tiles and Matrix; ONS OA11 rural-urban service. Published option grades and analyst grades answer different questions. Neither grade establishes infrastructure capacity."),body)])
doc.build(story,onFirstPage=footer,onLaterPages=footer)

page = OUT / "Replacement_grading_page_15_December_2026.pdf"
doc2 = SimpleDocTemplate(str(page),pagesize=A4,leftMargin=44,rightMargin=44,topMargin=42,bottomMargin=40,
                         title="Replacement grading page for Council statement",author="Adam Reynolds, evidence working copy")
raw = (HERE / "replacement-grading-page.md").read_text().split("\n\n")
page_story = [Paragraph(html.escape(raw[0].removeprefix("# ").strip()),title)]
compact = ParagraphStyle("compact",parent=body,fontSize=9.2,leading=12.2,spaceAfter=8)
for paragraph in raw[1:]:
    if paragraph.strip():
        page_story.append(Paragraph(html.escape(paragraph.strip()),compact))
doc2.build(page_story)
print(appendix)
print(page)
