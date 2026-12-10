"""Typeset the spoken paragraphs as one A4 reading sheet."""
from pathlib import Path
from site_grades import draw_appendix
from capacity_appendix import draw_shared_capacity
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

here = Path(__file__).resolve().parent
parts = (here/'statement.md').read_text().strip().split('\n\n')
dest = here.parents[1]/'outputs/council-2026-12-15/statement.pdf'
page = Canvas(str(dest), pagesize=A4)
page.setTitle('Statement on the draft Local Plan, 15 December 2026')
width, height = A4
page.setFillColor(HexColor('#235348'))
page.setFont('Helvetica-Bold', 11)
page.drawString(48, height-50, 'BATH AND NORTH EAST SOMERSET COUNCIL')
page.setFont('Helvetica', 11)
page.drawRightString(width-48, height-50, '15 December 2026')
page.setFillColor(HexColor('#18251f'))
page.setFont('Times-Bold', 24)
page.drawString(48, height-85, 'Statement on the draft Local Plan')
y = height-107
style = ParagraphStyle('body',fontName='Times-Roman',fontSize=15,leading=17.5,
                       textColor=HexColor('#18251f'))
for para in parts[1:-1]:
    body = Paragraph(para, style)
    _, h = body.wrap(width-96, height)
    y -= h
    body.drawOn(page,48,y)
    y -= 6
assert y >= 36, 'Text exceeds reading space'
draw_appendix(page)
draw_shared_capacity(page)
page.save()
