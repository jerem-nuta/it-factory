// Small Excel writer: one formatted table per sheet, stable names so a new file can replace the old one.
import { zipSync, strToU8 } from 'fflate';

const X = (t: string) =>
  String(t)
    // eslint-disable-next-line no-control-regex -- characters that XML 1.0 forbids are removed on purpose
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f￾￿]/g, '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
const L = (n: number) => {
  let s = '';
  for (n += 1; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + ((n - 1) % 26)) + s;
  return s;
};
const HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',
  NS = 'http://schemas.openxmlformats.org/',
  M = NS + 'spreadsheetml/2006/main',
  R = NS + 'officeDocument/2006/relationships',
  PR = NS + 'package/2006/relationships',
  CT = 'application/vnd.openxmlformats-officedocument.spreadsheetml.';
export function workbook(sheets: any[], title: string) {
  const strings = new Map(),
    str = (t: string) => {
      if (!strings.has(t)) strings.set(t, strings.size);
      return strings.get(t);
    },
    f: Record<string, string> = {};
  sheets.forEach((s: any, i: number) => {
    const rows = s.rows.length ? s.rows : [s.cols.map(() => '')],
      end = L(s.cols.length - 1),
      ref = 'A1:' + end + (rows.length + 1);
    const cell = (v: any, c: any, r: number, head?: boolean) => {
      const at = L(c) + r;
      if (v === '' || v === null || v === undefined) return '<c r="' + at + '" s="2"/>';
      return typeof v === 'number' ? '<c r="' + at + '" s="3"><v>' + v + '</v></c>' : '<c r="' + at + '" s="' + (head ? 1 : 2) + '" t="s"><v>' + str(String(v)) + '</v></c>';
    };
    const lines = (row: any) =>
      Math.max(
        1,
        ...row.map((v: any, c: number) =>
          String(v === undefined ? '' : v)
            .split('\n')
            .reduce((t, p) => t + Math.max(1, Math.ceil(p.length / (s.cols[c].w - 2))), 0),
        ),
      );
    f['xl/worksheets/sheet' + (i + 1) + '.xml'] =
      HEAD +
      '<worksheet xmlns="' +
      M +
      '" xmlns:r="' +
      R +
      '"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><dimension ref="' +
      ref +
      '"/><sheetViews><sheetView showGridLines="0"' +
      (i ? '' : ' tabSelected="1"') +
      ' workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A2" sqref="A2"/></sheetView></sheetViews><sheetFormatPr defaultRowHeight="15"/><cols>' +
      s.cols.map((c: any, k: number) => '<col min="' + (k + 1) + '" max="' + (k + 1) + '" width="' + c.w + '" customWidth="1"/>').join('') +
      '</cols><sheetData><row r="1" ht="22" customHeight="1">' +
      s.cols.map((c: any, k: number) => cell(c.h, k, 1, true)).join('') +
      '</row>' +
      rows
        .map((row: any, k: number) => '<row r="' + (k + 2) + '" ht="' + (lines(row) * 13.5 + 4) + '" customHeight="1">' + s.cols.map((_: any, c: number) => cell(row[c], c, k + 2)).join('') + '</row>')
        .join('') +
      '</sheetData><pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/><pageSetup paperSize="9" orientation="landscape" fitToHeight="0"/><tableParts count="1"><tablePart r:id="rId1"/></tableParts></worksheet>';
    f['xl/worksheets/_rels/sheet' + (i + 1) + '.xml.rels'] =
      HEAD + '<Relationships xmlns="' + PR + '"><Relationship Id="rId1" Type="' + R + '/table" Target="../tables/table' + (i + 1) + '.xml"/></Relationships>';
    f['xl/tables/table' + (i + 1) + '.xml'] =
      HEAD +
      '<table xmlns="' +
      M +
      '" id="' +
      (i + 1) +
      '" name="' +
      s.table +
      '" displayName="' +
      s.table +
      '" ref="' +
      ref +
      '" totalsRowShown="0"><autoFilter ref="' +
      ref +
      '"/><tableColumns count="' +
      s.cols.length +
      '">' +
      s.cols.map((c: any, k: number) => '<tableColumn id="' + (k + 1) + '" name="' + X(c.h) + '"/>').join('') +
      '</tableColumns><tableStyleInfo name="TableStyleLight1" showFirstColumn="0" showLastColumn="0" showRowStripes="1" showColumnStripes="0"/></table>';
  });
  const list = [...strings.keys()];
  f['xl/sharedStrings.xml'] = HEAD + '<sst xmlns="' + M + '" uniqueCount="' + list.length + '">' + list.map((t: any) => '<si><t xml:space="preserve">' + X(t) + '</t></si>').join('') + '</sst>';
  f['xl/styles.xml'] =
    HEAD +
    '<styleSheet xmlns="' +
    M +
    '"><fonts count="2"><font><sz val="10"/><name val="Arial"/><family val="2"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/><family val="2"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF101A3A"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left/><right/><top/><bottom style="thin"><color rgb="FFDCE1EE"/></bottom><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center"/></xf><xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf><xf numFmtId="1" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';
  f['xl/workbook.xml'] =
    HEAD +
    '<workbook xmlns="' +
    M +
    '" xmlns:r="' +
    R +
    '"><bookViews><workbookView xWindow="0" yWindow="0" windowWidth="24000" windowHeight="12000"/></bookViews><sheets>' +
    sheets.map((s: any, i: number) => '<sheet name="' + X(s.name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>').join('') +
    '</sheets></workbook>';
  f['xl/_rels/workbook.xml.rels'] =
    HEAD +
    '<Relationships xmlns="' +
    PR +
    '">' +
    sheets.map((_: any, i: number) => '<Relationship Id="rId' + (i + 1) + '" Type="' + R + '/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>').join('') +
    '<Relationship Id="rId' +
    (sheets.length + 1) +
    '" Type="' +
    R +
    '/styles" Target="styles.xml"/><Relationship Id="rId' +
    (sheets.length + 2) +
    '" Type="' +
    R +
    '/sharedStrings" Target="sharedStrings.xml"/></Relationships>';
  f['docProps/core.xml'] =
    HEAD +
    '<cp:coreProperties xmlns:cp="' +
    NS +
    'package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>' +
    X(title) +
    '</dc:title><dc:creator>' +
    X(title) +
    '</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">' +
    new Date().toISOString().slice(0, 19) +
    'Z</dcterms:created></cp:coreProperties>';
  f['_rels/.rels'] =
    HEAD +
    '<Relationships xmlns="' +
    PR +
    '"><Relationship Id="rId1" Type="' +
    R +
    '/officeDocument" Target="xl/workbook.xml"/><Relationship Id="rId2" Type="' +
    PR +
    '/metadata/core-properties" Target="docProps/core.xml"/></Relationships>';
  f['[Content_Types].xml'] =
    HEAD +
    '<Types xmlns="' +
    NS +
    'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="' +
    CT +
    'sheet.main+xml"/>' +
    sheets
      .map(
        (_: any, i: number) =>
          '<Override PartName="/xl/worksheets/sheet' +
          (i + 1) +
          '.xml" ContentType="' +
          CT +
          'worksheet+xml"/><Override PartName="/xl/tables/table' +
          (i + 1) +
          '.xml" ContentType="' +
          CT +
          'table+xml"/>',
      )
      .join('') +
    '<Override PartName="/xl/styles.xml" ContentType="' +
    CT +
    'styles+xml"/><Override PartName="/xl/sharedStrings.xml" ContentType="' +
    CT +
    'sharedStrings+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>';
  const z: Record<string, Uint8Array<ArrayBuffer>> = {};
  ['[Content_Types].xml', ...Object.keys(f).filter((k) => k !== '[Content_Types].xml')].forEach((k) => {
    z[k] = strToU8(f[k]);
  });
  return zipSync(z, { level: 6 });
}
