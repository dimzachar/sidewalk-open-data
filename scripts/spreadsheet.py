"""An Excel workbook (.xlsx) from plain tables, without a library, because the build writes one for every town and must stay fast.
A CSV opens wrongly in a Greek Excel, which expects semicolons between the columns and a comma in the decimals: every row lands in one column. In a workbook a number is a number in every language.
The same tables always give the same bytes, so a deploy sends only the towns that changed.
"""
import io, re, zipfile
from html import escape

FOLDER = 'http://schemas.openxmlformats.org'
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
BROKEN = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]')      # characters that XML does not allow
STYLES = HEAD + f'''<styleSheet xmlns="{FOLDER}/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'''

def letters(n):
    """The name of a column: 0 is A, 26 is AA."""
    out = ''
    while n >= 0: out = chr(65 + n % 26) + out; n = n // 26 - 1
    return out

def workbook(sheets):
    """sheets: [(name, rows, widths of the columns in characters, prose)]. The first row of each is its head. Prose wraps; the other sheets keep their head in sight and can be filtered."""
    strings, parts = {}, {}
    for number, (_, rows, wide, prose) in enumerate(sheets, 1):
        names, lines = [letters(i) for i in range(len(wide))], []
        for r, row in enumerate(rows, 1):
            style = ' s="1"' if r == 1 else ' s="2"' if prose else ''; cells = []
            for c, v in zip(names, row):
                if v is None or v == '': continue
                if type(v) in (int, float): cells.append(f'<c r="{c}{r}"{style}><v>{v}</v></c>')
                else: cells.append(f'<c r="{c}{r}"{style} t="s"><v>{strings.setdefault(str(v), len(strings))}</v></c>')
            lines.append(f'<row r="{r}">{"".join(cells)}</row>')
        end = f'{names[-1]}{len(lines)}'
        parts[f'xl/worksheets/sheet{number}.xml'] = (HEAD + f'<worksheet xmlns="{FOLDER}/spreadsheetml/2006/main"><dimension ref="A1:{end}"/><sheetViews><sheetView workbookViewId="0"{" tabSelected=" + chr(34) + "1" + chr(34) if number == 1 else ""}>'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>' + ''.join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(wide, 1))
            + '</cols><sheetData>' + ''.join(lines) + '</sheetData>' + ('' if prose else f'<autoFilter ref="A1:{end}"/>') + '</worksheet>')
    many = range(1, len(sheets) + 1)
    parts['xl/sharedStrings.xml'] = HEAD + f'<sst xmlns="{FOLDER}/spreadsheetml/2006/main" uniqueCount="{len(strings)}">' + ''.join(f'<si><t xml:space="preserve">{escape(BROKEN.sub("", s), False)}</t></si>' for s in strings) + '</sst>'
    parts['xl/styles.xml'] = STYLES
    parts['xl/workbook.xml'] = HEAD + f'<workbook xmlns="{FOLDER}/spreadsheetml/2006/main" xmlns:r="{FOLDER}/officeDocument/2006/relationships"><sheets>' + ''.join(f'<sheet name="{escape(s[0])}" sheetId="{i}" r:id="rId{i}"/>' for i, s in enumerate(sheets, 1)) + '</sheets></workbook>'
    relation = lambda i, kind, target: f'<Relationship Id="rId{i}" Type="{FOLDER}/officeDocument/2006/relationships/{kind}" Target="{target}"/>'
    relations = lambda inside: HEAD + f'<Relationships xmlns="{FOLDER}/package/2006/relationships">{inside}</Relationships>'
    parts['xl/_rels/workbook.xml.rels'] = relations(''.join(relation(i, 'worksheet', f'worksheets/sheet{i}.xml') for i in many) + relation(len(sheets) + 1, 'styles', 'styles.xml') + relation(len(sheets) + 2, 'sharedStrings', 'sharedStrings.xml'))
    parts['_rels/.rels'] = relations(relation(1, 'officeDocument', 'xl/workbook.xml'))
    kind = 'application/vnd.openxmlformats-officedocument.spreadsheetml'
    parts['[Content_Types].xml'] = (HEAD + f'<Types xmlns="{FOLDER}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{kind}.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="{kind}.styles+xml"/><Override PartName="/xl/sharedStrings.xml" ContentType="{kind}.sharedStrings+xml"/>'
        + ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{kind}.worksheet+xml"/>' for i in many) + '</Types>')
    body = io.BytesIO()
    with zipfile.ZipFile(body, 'w') as z:
        for name in ('[Content_Types].xml', *(n for n in parts if n[0] != '[')): z.writestr(zipfile.ZipInfo(name), parts[name], zipfile.ZIP_DEFLATED, 6)
    return body.getvalue()
