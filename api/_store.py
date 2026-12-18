"""Shared storage & Excel export helper for Vercel Python Serverless Functions.
Zero external dependencies (Python stdlib only).
Uses Upstash / Vercel KV REST API when configured; falls back to /tmp for quick previews.
"""

import io
import json
import os
import urllib.error
import urllib.request
import zipfile
from xml.sax.saxutils import escape

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA_PATH = os.path.join(BASE_DIR, "default_schedule.json")
TMP_DATA_PATH = "/tmp/schedule_data_2027.json"
KV_KEY = "morning_meeting_2027_schedule_v1"

STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="5">
    <font><sz val="10"/><color rgb="FF000000"/><name val="PingFang TC"/></font>
    <font><b/><sz val="12"/><color rgb="FF000000"/><name val="PingFang TC"/></font>
    <font><sz val="11"/><color rgb="FF000000"/><name val="PingFang TC"/></font>
    <font><b/><sz val="10"/><color rgb="FF000000"/><name val="PingFang TC"/></font>
    <font><b/><sz val="10"/><color rgb="FF990000"/><name val="PingFang TC"/></font>
  </fonts>
  <fills count="7">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFFFFF"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFB6D7A8"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFFF00"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF4CCCC"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF9CB9C"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FF000000"/></left>
      <right style="thin"><color rgb="FF000000"/></right>
      <top style="thin"><color rgb="FF000000"/></top>
      <bottom style="thin"><color rgb="FF000000"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="10">
    <xf numFmtId="0" fontId="0" fillId="2" borderId="0" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="1" fillId="3" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="2" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="2" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="4" fillId="5" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="3" fillId="6" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="2" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="3" fillId="2" borderId="1" xfId="0"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
  </cellXfs>
</styleSheet>
"""


def _kv_config():
    url = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    if url and token:
        return url.rstrip("/"), token
    return None, None


def _kv_request(method, path, body=None):
    url, token = _kv_config()
    req = urllib.request.Request(
        f"{url}{path}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _load_default():
    with open(DEFAULT_DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_schedule():
    url, _ = _kv_config()
    if url:
        try:
            res = _kv_request("GET", f"/get/{KV_KEY}")
            raw = res.get("result")
            if raw:
                data = json.loads(raw)
                data["storage"] = "cloud"
                return data
        except Exception:
            pass
        data = _load_default()
        data["storage"] = "cloud"
        return data

    # Fallback: /tmp (works for quick demo before KV is attached)
    if os.path.exists(TMP_DATA_PATH):
        try:
            with open(TMP_DATA_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                data["storage"] = "temp"
                return data
        except Exception:
            pass
    data = _load_default()
    data["storage"] = "temp"
    return data


def save_schedule(data):
    url, _ = _kv_config()
    payload = json.dumps(data, ensure_ascii=False)
    if url:
        body = json.dumps(["SET", KV_KEY, payload]).encode("utf-8")
        _kv_request("POST", "", body=body)
        return "cloud"

    with open(TMP_DATA_PATH, "w", encoding="utf-8") as f:
        f.write(payload)
    return "temp"


def col_letter(idx):
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def build_xlsx_bytes(data):
    ss_map = {}
    ss_list = []

    def get_ss(text):
        if text not in ss_map:
            ss_map[text] = len(ss_list)
            ss_list.append(text)
        return ss_map[text]

    sheets = data["sheets"]
    sheet_xmls = []
    for sh in sheets:
        col_widths = sh.get("colWidths", [13, 21, 13, 21, 13, 21, 13, 21])
        cols_xml = "<cols>" + "".join(
            f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
            for i, w in enumerate(col_widths, start=1)
        ) + "</cols>"

        row_xmls = []
        for r_idx, row in enumerate(sh["rows"], start=1):
            max_lines = 1
            cells_xml = []
            for c_idx, cell in enumerate(row, start=1):
                val_str = "" if cell.get("v") is None else str(cell.get("v"))
                style_id = int(cell.get("s", 4))
                lines = val_str.count("\n") + 1
                if lines > max_lines:
                    max_lines = lines
                ref = f"{col_letter(c_idx)}{r_idx}"
                if val_str != "":
                    idx = get_ss(val_str)
                    cells_xml.append(f'<c r="{ref}" t="s" s="{style_id}"><v>{idx}</v></c>')
                elif style_id != 8:
                    cells_xml.append(f'<c r="{ref}" s="{style_id}"/>')
            ht = 28 if r_idx == 1 else (24 if max_lines == 1 else 16 * max_lines + 8)
            row_xmls.append(f'<row r="{r_idx}" ht="{ht}" customHeight="1">{"".join(cells_xml)}</row>')

        merges = sh.get("merges", [])
        merge_xml = ""
        if merges:
            refs = [
                f"{col_letter(m['c1'] + 1)}{m['r1'] + 1}:{col_letter(m['c2'] + 1)}{m['r2'] + 1}"
                for m in merges
            ]
            merge_xml = f'<mergeCells count="{len(refs)}">' + "".join(
                f'<mergeCell ref="{r}"/>' for r in refs
            ) + "</mergeCells>"

        freeze_row = 2 if sh["name"] == "2027輪值總表" else 3
        xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{freeze_row}" topLeftCell="A{freeze_row + 1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            f"{cols_xml}"
            f'<sheetData>{"".join(row_xmls)}</sheetData>'
            f"{merge_xml}"
            "</worksheet>"
        )
        sheet_xmls.append(xml)

    ss_items = "".join(f'<si><t xml:space="preserve">{escape(s)}</t></si>' for s in ss_list)
    ss_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(ss_list)}" uniqueCount="{len(ss_list)}">'
        f"{ss_items}</sst>"
    )
    sheets_decl = "".join(
        f'<sheet name="{escape(sh["name"])}" sheetId="{i}" r:id="rId{i}"/>'
        for i, sh in enumerate(sheets, start=1)
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheets_decl}</sheets></workbook>"
    )
    wb_rels = "".join(
        f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(sheets) + 1)
    )
    next_id = len(sheets) + 1
    wb_rels += (
        f'<Relationship Id="rId{next_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        f'<Relationship Id="rId{next_id + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{wb_rels}</Relationships>"
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    sheet_overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, len(sheets) + 1)
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        f"{sheet_overrides}"
        "</Types>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/styles.xml", STYLES_XML)
        zf.writestr("xl/sharedStrings.xml", ss_xml)
        for i, xml in enumerate(sheet_xmls, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", xml)
    return buf.getvalue()
