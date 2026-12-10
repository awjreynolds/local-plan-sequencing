"""Draw the submission appendix from the supplied workbooks and verified option maps."""
import json
from pathlib import Path
from openpyxl import load_workbook
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORKBOOK = ROOT / 'outputs/connectivity-rerun-2026-12-10/Banes_connectivity_recalculated_10_December_2026.xlsx'
INK = HexColor('#18251f')
GREEN = HexColor('#235348')


def comparison_rows():
    workbook = load_workbook(WORKBOOK, read_only=True, data_only=True)
    try:
        source = workbook['Site comparison'].values
        header = next(row for row in source if 'Policy' in row)
        columns = [header.index(name) for name in
                   ('Full pos.', 'Policy', 'Site', 'Council 2025', 'My grade', 'Council pos. calc.', 'My pos. calc.', 'Shift + earlier')]
        rows = [tuple(row[i] for i in columns) for row in source if len(row) > 1 and row[1]]
    finally:
        workbook.close()
    assert len(rows) == len({row[1] for row in rows}) == 58
    assert sum(row[-1] is not None for row in rows) == 34
    paired = [row for row in rows if row[-1] is not None]
    for _, _, _, old, new, before, after, shift in paired:
        assert before == 1 + sum(other[3] < old for other in paired)
        assert after == 1 + sum(other[4][0] < new[0] for other in paired)
        assert shift == before - after
    return rows


def draw_appendix(pdf):
    rows = comparison_rows()
    inventory = ROOT / 'data/consultation-2026-09-18/published-allocation-inventory.json'
    homes = {}
    for record in json.loads(inventory.read_text())['records']:
        model = record['dwelling_model']
        expression = model['expression']
        if expression.isdigit():
            estimate = f'{int(expression):,}'
        elif model['status'] == 'APPROXIMATE_RANGE_SCENARIO':
            estimate = '–'.join(f'{int(n):,}' for n in expression.split('-'))
        elif model['status'] == 'APPROXIMATE_BANES_COMPONENT_SCENARIO':
            whole = next(q for q in record['published_quantities'] if q['comparability_key'] == 'residential_whole_crossboundary')
            estimate = f"{whole['value']:,}"
        elif model['status'] == 'MINIMUM_COMPONENT_ONLY':
            estimate = expression.replace('>=', '') + '+ (part)'
        elif model['included']:
            estimate = 'Unstated'
        else:
            estimate = 'N/A'
        homes[record['policy']] = estimate
    assert set(homes) == {r[1] for r in rows}
    width, height = landscape(A4)
    pdf.showPage()
    pdf.setPageSize((width, height))
    margin = 22
    panel = (width - 2 * margin - 16) / 2

    def label(x, y, value, size=8.4, font='Helvetica', colour=INK):
        pdf.setFillColor(colour)
        pdf.setFont(font, size)
        pdf.drawString(x, y, str(value))

    label(margin, height-25, 'BATH AND NORTH EAST SOMERSET COUNCIL', 9, 'Helvetica-Bold', GREEN)
    label(width-163, height-25, '15 December 2026   |   Appendix', 9)
    label(margin, height-53, 'Site grades, connectivity order and change in position', 21, 'Times-Bold')
    label(margin, height-70, 'I ranked all 58 draft site policies in the connectivity workbook accompanying this statement (10 December 2026, “Site comparison” sheet).', 10)
    label(margin, height-83, '“Council” gives the grades the Council published for its 2025 options. “Mine” gives my grades for the 2026 draft sites using the DfT Connectivity Matrix.', 9.5)
    label(margin, height-96, 'Read down the left column, then the right. A is the highest grade. Housing phases also depend on infrastructure capacity.', 9.5)

    # The first five columns apply to all sites. Paired ranks use an identical set on each side.
    offsets = (0, 26, 54, 213, 264, 304, 331, 370)
    for col in range(2):
        x = margin + col * (panel + 16)
        top = height - 101

        for dx, heading in zip(offsets, ('Order','Policy','Site','Est. homes','Council','Mine','Ranks','Shift')):
            label(x+dx,top-13,heading,8,'Helvetica-Bold', GREEN)
        for i, row in enumerate(rows[col*29:(col+1)*29]):
            order, policy, site, old, new, before, after, shift = row
            y = top-28-i*12.85
            if i % 2 == 0:
                pdf.setFillColor(HexColor('#f0f4f2'))
                pdf.rect(x-2, y-3, panel, 12.85, stroke=0, fill=1)
            new = new.replace(" (floor)", "¹").replace(" (point est.)", "²")
            delta = None if shift is None else (f'+{shift}' if shift>0 else str(shift))
            positions = f'{before} to {after}' if shift is not None else None
            values = (order, policy, site, homes[policy], old, new, positions, delta)
            for idx, (dx, value) in enumerate(zip(offsets, values)):
                font = 'Helvetica'
                size = 8.3
                if idx == 2:
                    # Preserve the complete workbook name and fit long labels on two lines.
                    if stringWidth(site, font, size) > 151:
                        words = site.split()
                        split = min(range(1,len(words)), key=lambda n: max(len(' '.join(words[:n])),len(' '.join(words[n:]))))
                        for j, line in enumerate((' '.join(words[:split]), ' '.join(words[split:]))):
                            assert stringWidth(line,font,6.9) < 153
                            label(x+dx,y+3.5-6.3*j,line,6.9,font)
                        continue
                label(x+dx,y,value if value is not None else '-',size,font)
    notes = [
        'Ranks compare Council and workbook positions among the same 34 sites. Tied grades share a rank. West Bishop Sutton stays F and moves from 34 to 14, up 20 places.',
        'Order ranks all 58 policies by grade. Of these, 49 have a single supported grade. ¹ Lower of two possible grades (8 sites). ² Four-point estimate without a site boundary.',
        'Est. homes uses September 2026 draft policy figures. Unstated means no whole-site total is specified. N/A denotes non-housing policies.',
        'Bath Quays North has a minimum of 70, plus a conditional college component. Writhlington has around 1,020 homes across the boundary, including 300 in B&NES.',
        'For North Keynsham, December proposal MOD64 would replace the September range with a minimum of 1,450. B/D shows two grades. * marks a wider option. A dash means no verified comparison.',
    ]
    for i,line in enumerate(notes):
        assert stringWidth(line,'Helvetica',8.35) < width-2*margin
        label(margin,77-12*i,line,8.35)
