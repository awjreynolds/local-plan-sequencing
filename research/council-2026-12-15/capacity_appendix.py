"""Typeset the validated capacity review and its policy index for Council."""
import csv
import re
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle

from site_grades import GREEN, HERE, INK, ROOT


def start_page(pdf, size, title):
    pdf.showPage()
    pdf.setPageSize(size)
    width, height = size
    pdf.setFillColor(GREEN)
    pdf.setFont('Helvetica-Bold', 9)
    pdf.drawString(32, height - 31, 'BATH AND NORTH EAST SOMERSET COUNCIL')
    pdf.drawRightString(width - 32, height - 31, f'15 December 2026   |   Appendix   |   {pdf.getPageNumber()}')
    pdf.setFont('Times-Bold', 21)
    pdf.setFillColor(INK)
    pdf.drawString(32, height - 62, title)
    return height - 76


def draw_shared_capacity(pdf):
    blocks = (HERE / 'shared-capacity.md').read_text().strip().split('\n\n')
    title = blocks.pop(0).removeprefix('# ')
    width = A4[0] - 64
    body = ParagraphStyle('review', fontName='Helvetica', fontSize=10.4, leading=13.3, textColor=INK)
    heading = ParagraphStyle('section', fontName='Helvetica-Bold', fontSize=14, leading=18, textColor=GREEN)
    y = start_page(pdf, A4, title)
    section = None
    for block in blocks:
        if block.startswith('## '):
            section = Paragraph(escape(block[3:]), heading)
            continue
        # Print citation titles and page locators. Repository-relative paths belong in the HTML edition.
        value = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', block)
        value = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', escape(value))
        paragraph = Paragraph(value, body)
        height = paragraph.wrap(width, A4[1])[1]
        section_height = section.wrap(width, A4[1])[1] + 3 if section else 0
        if y - height - section_height < 32:
            y = start_page(pdf, A4, title)
        if section:
            section.drawOn(pdf, 32, y - section_height + 3)
            y -= section_height
            section = None
        y -= height
        assert y >= 32
        paragraph.drawOn(pdf, 32, y)
        y -= 8
    draw_index(pdf)


def draw_index(pdf):
    index_path = ROOT / 'outputs/council-2026-12-15/shared-capacity-site-index.csv'
    with index_path.open(newline='') as source:
        records = list(csv.DictReader(source))
    assert len(records) == len({r['policy'] for r in records}) == 58
    size = landscape(A4)
    style = ParagraphStyle('index', fontName='Helvetica', fontSize=8.7, leading=10.6, textColor=INK)
    headings = ['Policy and site', 'Wastewater review and evidence', 'Candidate school links',
                'GP review area', 'Shared transport link']
    data = [headings]
    for r in records:
        values = [f"<b>{escape(r['policy'])}</b>  {escape(r['site'])}",
                  f"<b>{escape(r['wastewater_review_area'])}</b><br/>{escape(r['wastewater_basis'])}",
                  escape(r['school_candidate_links']), escape(r['gp_review_area']), escape(r['shared_transport_review'])]
        data.append([Paragraph(v, style) for v in values])
    table = Table(data, colWidths=[137, 165, 197, 145, size[0]-64-644], repeatRows=1)
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9), ('TEXTCOLOR', (0, 0), (-1, 0), GREEN),
        ('LINEBELOW', (0, 0), (-1, 0), 0.6, GREEN),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor('#f0f4f2'), HexColor('#ffffff')]),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    while table is not None:
        y = start_page(pdf, size, 'Shared services by draft site policy')
        pdf.setFont('Helvetica', 9)
        pdf.drawString(32, y-2, 'WRC = water recycling centre. PCN = primary care network. A review area identifies a service to check. Unassigned demand is unknown.')
        y -= 13
        width = size[0] - 64
        chunks = table.split(width, y - 30)
        if not chunks:
            raise ValueError('A site index row does not fit on an appendix page')
        page_table = chunks[0]
        height = page_table.wrap(width, y - 30)[1]
        page_table.drawOn(pdf, 32, y - height)
        table = chunks[1] if len(chunks) > 1 else None
