"""Mock QC spreadsheet built from fields.py (same fields as the Data to record boxes).

usage: python3 make_sheet.py out.xlsx
"""
import re, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from fields import GROUPS, kind

F = "Arial"
YEL = PatternFill("solid", fgColor="FFF2CC")
GREY = PatternFill("solid", fgColor="EDEDED")
HEAD = PatternFill("solid", fgColor="1F3864")
SEC = PatternFill("solid", fgColor="D9E1F2")
thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
GREEN = PatternFill("solid", fgColor="C6EFCE"); RED = PatternFill("solid", fgColor="FFC7CE"); AMB = PatternFill("solid", fgColor="FFEB9C")


def clean(s):
    s = re.sub(r"\s*\(Section~\\ref\{[^}]*\}\)", "", s)
    s = re.sub(r"\\textcolor\{red\}\{([^{}]*)\}", r"\1", s)
    for a, b in [(r"$\leq 100$", "≤ 100"), (r"$\leq 200$", "≤ 200"), (r"$\leq 2$", "≤ 2"), (r"$> 12.5$", "> 12.5"),
                 (r"$\pm 5$", "± 5"), (r"$\mu$", "µ"), ("\\textdegree ", "°"), ("\\textdegree", "°"), ("\\,", " "),
                 ("\\%", "%"), ("\\_", "_"), ("\\#", "#"), ("\\allowbreak{}", ""), ("--", "–")]:
        s = s.replace(a, b)
    return s


PER_RUN = ["run", "photos", "prep", "power", "dcdc", "som", "load", "sensors", "addr", "mcu", "timing", "wib", "eth"]
NUM = r"(\d+(?:\.\d+)?)"


def expand(key, what, unit, src, gid):
    """-> list of row dicts; splits the rows that hold two readings, expands {n}."""
    k, w, u = clean(key), clean(what), clean(unit)
    if key == "prep_qc_board_power":
        return [dict(key="prep_qc_board_voltage", what="QC board 24 V supply voltage (DVM; the supply has no display)", unit="V, 23.5–24.5 (limit to confirm)", lo=23.5, hi=24.5),
                dict(key="prep_qc_board_current", what="QC board 24 V supply current (DC current meter, item 221)", unit="mA, 350–450 (limit to confirm)", lo=350, hi=450),
                dict(key="prep_amber_led", what="QC board amber LED blinking", unit="Yes/No")]
    if key == "gbe_ping":
        return [dict(key="gbe_ping_loss", what="Ping packet loss", unit="%, 0", lo=0, hi=0),
                dict(key="gbe_ping_time", what="Ping average time", unit="ms")]
    ns = range(8) if "crate_addr" in key else range(6)
    keys = [(k.replace("{n}", str(n)), w.replace(" n ", " %d " % n).replace("_n ", "_%d " % n).replace("switch n+1", "switch %d" % (n + 1)).replace("SWT1 position n+1", "SWT1 position %d" % (n + 1)).replace("ID n", "ID %d" % n).replace("(n = 0–7)", "").replace(" (n = 0–5)", ""))
            for n in ns] if "{n}" in k else [(k, w)]
    out = []
    for kk, ww in keys:
        r = dict(key=kk, what=ww, unit=u)
        m = re.search(NUM + "–" + NUM, u)
        if m and "no limit" not in u and "/" not in u.split(",")[0][-3:]:
            r["lo"], r["hi"] = float(m.group(1)), float(m.group(2))
        elif "≤" in u:
            r["hi"] = float(re.search("≤ " + NUM, u).group(1))
        elif "> " in u:
            r["gt"] = float(re.search("> " + NUM, u).group(1))
        elif re.match(r"count, \d+$", u):
            r["lo"] = r["hi"] = float(u.split(", ")[1])
        out.append(r)
    return out


def rows_for_run():
    out = []
    byid = {g[0]: g for g in GROUPS}
    for gid in PER_RUN:
        _, sec, title, rows = byid[gid]
        out.append(("section", sec, title))
        for key, what, unit, src in rows:
            if (src == "A" and gid != "run") or key == "overall_result":
                continue          # written to the HWDB by the test suite
            for r in expand(key, what, unit, src, gid):
                r["sec"] = sec
                u = r["unit"]
                if "PASS" in u:
                    r["kind"] = "Check"; r["choices"] = "PASS,FAIL"
                elif "Yes/No" in u:
                    r["kind"] = "Check"; r["choices"] = "Yes,No"
                elif any(x in r for x in ("lo", "hi", "gt")):
                    r["kind"] = "Reading"
                elif "hex;" in u:
                    r["kind"] = "Reading"; r["judge"] = True
                elif "no limit" in u:
                    r["kind"] = "Reading"
                else:
                    r["kind"] = "Info"
                out.append(("row", r))
    return out


# ---- mock values -------------------------------------------------------------------------
INFO = {"serial_number": "PTC011", "tester_name": "A. Tester", "test_location": "Penn HEP lab", "test_date / test_time": "2026-12-01 09:30",
        "run_number": 1, "run_type": "First test", "som_serial": "2412345678", "eeprom_serial": str(0x0004A3B2C1D0), "ambient_temperature": 21.5,
        "tester_notes": "", "photo_front": "PTC011_front_2026-12-01.jpg", "photo_back": "PTC011_back_2026-12-01.jpg",
        "not_correct": "none", "defects": "none", "boot_current": 150, "timing_rtt": 101, "timing": "0x8 (locked)", "prep_qc_firmware_id": "0x51430003",
        "gbe_ping_time": 0.4, "gbe_throughput": 38.2, "bare_power": 62}
MID = {"prep_qc_board_voltage": 24.02, "prep_qc_board_current": 402, "vp12_local": 12.18, "load_25pct": 1.51, "load_50pct": 3.01,
       "load_75pct": 4.49, "load_100pct": 6.02, "ripple_full_load": 118, "ripple_switch_period": 1.05, "ripple": 12.17, "repeat_boots": 5, "ecat_lost_frames": 0,
       "gbe_ping_loss": 0}


def mock(r, serial):
    k = r["key"]
    if k in INFO:
        v = INFO[k]
        return v.replace("PTC011", serial) if isinstance(v, str) else v
    if r["kind"] == "Check":
        return r["choices"].split(",")[0]
    m = re.match(r"(load|ripple)\d(_\w+)?$", k)
    if m:
        return MID.get(m.group(1) + "_" + (m.group(2) or "")[1:], MID.get(m.group(2)[1:] if m.group(2) else m.group(1)))
    if k in MID:
        return MID[k]
    if k.startswith("qc_timing_lock_"):
        return "0x18000000"
    return ""


FAILS = {"PTC012": {"ripple3": 11.62, "wib3_led": "No", "load3_25pct": "", "load3_50pct": "", "load3_75pct": "", "load3_100pct": "",
                    "ripple3_full_load": "", "ripple3_switch_period": "", "serial_number": "PTC012", "som_serial": "2412345702",
                    "eeprom_serial": str(0x0004A3B2C1E7), "tester_notes": "WIB 3 converter output low; stopped load test on converter 3, sent to repair."}}


def style_head(c):
    c.font = Font(name=F, bold=True, color="FFFFFF"); c.fill = HEAD; c.alignment = Alignment(wrap_text=True, vertical="center"); c.border = BOX


def run_sheet(wb, name, serial=None, blank=False):
    ws = wb.create_sheet(name)
    ws["A1"] = "PTC QC board run" + ("" if blank else "  (MOCK DATA, example only)")
    ws["A1"].font = Font(name=F, bold=True, size=14)
    ws["A2"] = "Fill the yellow cells. Result is worked out from the value; grey cells need nothing. Copy this tab for each run and name it SERIAL-RUN (for example PTC013-1)."
    ws["A2"].font = Font(name=F, italic=True, size=9)
    ws["A3"] = "Overall result"; ws["A3"].font = Font(name=F, bold=True)
    ws["A4"] = "Failed rows"; ws["A4"].font = Font(name=F, bold=True)
    hdr = ["Sect.", "Field", "What", "Unit or limits", "Min", "Max", "Value", "Result", "Notes", "Kind"]
    for i, h in enumerate(hdr, 1):
        style_head(ws.cell(6, i, h))
    widths = [6, 24, 52, 24, 7, 7, 18, 9, 30, 8]
    for i, w in enumerate(widths):
        ws.column_dimensions["ABCDEFGHIJ"[i]].width = w
    ws.column_dimensions["K"].hidden = True
    dvs = {}
    row = 7
    for item in rows_for_run():
        if item[0] == "section":
            ws.cell(row, 1, item[1]); ws.cell(row, 2, clean(item[2]))
            for c in range(1, 11):
                ws.cell(row, c).fill = SEC; ws.cell(row, c).font = Font(name=F, bold=True)
            row += 1
            continue
        r = item[1]
        vals = [r["sec"], r["key"], r["what"], r["unit"], r.get("lo", r.get("gt")), r.get("hi")]
        for i, v in enumerate(vals, 1):
            c = ws.cell(row, i, v); c.font = Font(name=F, size=9); c.alignment = Alignment(wrap_text=True, vertical="top"); c.border = BOX
        v = None if blank else FAILS.get(serial, {}).get(r["key"], mock(r, serial))
        vc = ws.cell(row, 7, v if v != "" else None)
        vc.fill = YEL; vc.border = BOX; vc.font = Font(name=F, size=9, color="0000FF"); vc.alignment = Alignment(vertical="top")
        G, res = "G%d" % row, ws.cell(row, 8)
        judged = "Y"
        if r["kind"] == "Check":
            ok = r["choices"].split(",")[0]
            res.value = '=IF(%s="","",IF(%s="%s","PASS","FAIL"))' % (G, G, ok)
            dvs.setdefault(r["choices"], []).append(G)
        elif "judge" in r:
            res.fill = YEL; dvs.setdefault("PASS,FAIL", []).append("H%d" % row)
            if not blank:
                res.value = "PASS"
        elif "gt" in r:
            res.value = '=IF(%s="","",IF(%s>E%d,"PASS","FAIL"))' % (G, G, row)
        elif "lo" in r:
            res.value = '=IF(%s="","",IF(AND(%s>=E%d,%s<=F%d),"PASS","FAIL"))' % (G, G, row, G, row)
        elif "hi" in r:
            res.value = '=IF(%s="","",IF(%s<=F%d,"PASS","FAIL"))' % (G, G, row)
        elif r["key"] == "eeprom_serial":
            # eeprom.py prints the 48-bit ID in decimal (15 digits); keep it as text and show
            # the 12 hex digits here. DEC2HEX alone stops at 10 hex digits, so split at 2^24.
            vc.number_format = "@"
            res.value = ('=IF({g}="","–",IFERROR(IF(ISNUMBER(--{g}),DEC2HEX(INT(--{g}/2^24),6)'
                         '&DEC2HEX(--{g}-INT(--{g}/2^24)*2^24,6),UPPER({g})),"check value"))').format(g=G)
            res.fill = GREY; judged = "N"
        else:
            res.value = "no limit" if r["kind"] == "Reading" else "–"
            res.fill = GREY; judged = "N"
        res.font = Font(name=F, size=9, bold=True); res.border = BOX; res.alignment = Alignment(horizontal="center", vertical="top")
        nc = ws.cell(row, 9); nc.fill = YEL; nc.border = BOX
        if r["key"] == "eeprom_serial":
            nc.value = "Type the number exactly as eeprom.py prints it. Hex typed with letters A-F is kept as is."
            nc.font = Font(name=F, size=8)
        ws.cell(row, 10, r["kind"]).font = Font(name=F, size=9); ws.cell(row, 10).border = BOX
        ws.cell(row, 11, judged)
        row += 1
    last = row - 1
    ws["C3"] = '=IF(COUNTIF(H7:H%d,"FAIL")>0,"FAIL",IF(SUMPRODUCT((K7:K%d="Y")*(H7:H%d=""))>0,"INCOMPLETE","PASS"))' % (last, last, last)
    ws["C4"] = '=COUNTIF(H7:H%d,"FAIL")' % last
    ws["C3"].font = ws["C4"].font = Font(name=F, bold=True, size=12)
    for choices, cells in dvs.items():
        dv = DataValidation(type="list", formula1='"%s"' % choices, allow_blank=True)
        ws.add_data_validation(dv)
        for c in cells:
            dv.add(c)
    rng = "H7:H%d" % last
    for rg in (rng, "C3"):
        ws.conditional_formatting.add(rg, CellIsRule(operator="equal", formula=['"PASS"'], fill=GREEN))
        ws.conditional_formatting.add(rg, CellIsRule(operator="equal", formula=['"FAIL"'], fill=RED))
    ws.conditional_formatting.add("C3", CellIsRule(operator="equal", formula=['"INCOMPLETE"'], fill=AMB))
    ws.freeze_panes = "C7"
    ws.page_setup.orientation = "landscape"; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True; ws.print_title_rows = "6:6"
    ws.sheet_view.zoomScale = 110
    return ws


def table_sheet(wb, name, gids, example, note):
    ws = wb.create_sheet(name)
    ws["A1"] = name + "  (one row each; row 4 is MOCK DATA, example only)"; ws["A1"].font = Font(name=F, bold=True, size=14)
    ws["A2"] = note; ws["A2"].font = Font(name=F, italic=True, size=9)
    col = 1
    for gid, sec, title, rows in GROUPS:
        if gid not in gids:
            continue
        for key, what, unit, src in rows:
            k = clean(key)
            style_head(ws.cell(3, col, k))
            ws.cell(3, col).comment = None
            c = ws.cell(4, col, example.get(k, "")); c.font = Font(name=F, size=9, color="0000FF"); c.border = BOX
            for rr in range(4, 30):
                ws.cell(rr, col).fill = YEL; ws.cell(rr, col).border = BOX
            ws.cell(30, col, "%s: %s [%s]" % (sec, clean(what), clean(unit))).font = Font(name=F, size=8, italic=True)
            ws.column_dimensions[ws.cell(3, col).column_letter].width = max(14, min(30, len(k) + 4))
            col += 1
    ws["A29"] = "What each column holds:"; ws["A29"].font = Font(name=F, bold=True, size=9)
    ws.row_dimensions[3].height = 30
    ws.freeze_panes = "A4"
    return ws


wb = Workbook()
rd = wb.active; rd.title = "Read me"
lines = [("PTC QC spreadsheet (mock)", True),
         ("Holds the values the tester records by hand until the HWDB record includes them. Values the automated test suite writes to the HWDB are not repeated here.", False),
         ("", False),
         ("Yellow cells: fill in.  Blue text: the mock example values.  Green/red: PASS/FAIL worked out from the value and its limits.  Grey: nothing to fill.", False),
         ("", False), ("Tabs", True),
         ("Shift log: one row per board run in the shift; replaces the End of Shift Checklist. Result is read from the run's tab.", False),
         ("Run template: copy for each board run, name the copy SERIAL-RUN (PTC013-1).", False),
         ("PTC011-1, PTC012-1: example runs (one PASS, one FAIL).", False),
         ("Shipments: one row per delivery (Section 4.1).", False),
         ("Repairs: one row per repair (Section 4.8).", False),
         ("Fields: every field in the procedure, where it is kept today and whether the HWDB holds it.", False),
         ("", False), ("Kinds", True),
         ("Info: a fact recorded as it is (no PASS/FAIL).  Check: PASS/FAIL or Yes/No.  Reading: a measured value, PASS when inside Min–Max.", False),
         ("Hex register readings are judged by the tester (Result cell is yellow). Readings with no limit yet are recorded without a result.", False),
         ("A run is PASS only when no row fails and every judged row has a result; it shows INCOMPLETE until then.", False)]
for i, (t, b) in enumerate(lines, 1):
    rd.cell(i, 1, t).font = Font(name=F, bold=b, size=14 if i == 1 else 10)
rd.column_dimensions["A"].width = 150

# shift log
sl = wb.create_sheet("Shift log")
sl["A1"] = "Shift log  (replaces the End of Shift Checklist; rows 7-8 are MOCK DATA)"; sl["A1"].font = Font(name=F, bold=True, size=14)
for i, (lab, val) in enumerate([("Date", "2026-12-01"), ("Tester", "A. Tester"), ("Location", "Penn HEP lab")], 2):
    sl.cell(i, 1, lab).font = Font(name=F, bold=True)
    c = sl.cell(i, 2, val); c.fill = YEL; c.font = Font(name=F, color="0000FF")
H = ["PTC serial", "Run #", "Run type", "Start time", "Run tab", "Result", "Failed rows", "Comments (what failed, where the board went)"]
for i, h in enumerate(H, 1):
    style_head(sl.cell(6, i, h))
for i, w in enumerate([12, 7, 20, 10, 12, 12, 10, 60]):
    sl.column_dimensions["ABCDEFGH"[i]].width = w
ex = [["PTC011", 1, "First test", "09:30", "PTC011-1", "", "", "All steps passed; labelled and boxed for shipping."],
      ["PTC012", 1, "First test", "11:05", "PTC012-1", "", "", "WIB 3 converter low (11.62 V), WIB_3 LED off. Sent to repair (Repairs tab)."]]
dv = DataValidation(type="list", formula1='"First test,Retest,Retest after repair"', allow_blank=True); sl.add_data_validation(dv)
for r in range(7, 27):
    vals = ex[r - 7] if r - 7 < len(ex) else [None] * 8
    for c in range(1, 9):
        cell = sl.cell(r, c, vals[c - 1] if c not in (6, 7) else None); cell.border = BOX; cell.font = Font(name=F, size=10, color="0000FF")
        cell.fill = YEL if c not in (6, 7) else PatternFill()
    sl.cell(r, 6, '=IF(E%d="","",IFERROR(INDIRECT("\'"&E%d&"\'!C3"),"no such tab"))' % (r, r)).font = Font(name=F, bold=True)
    sl.cell(r, 7, '=IF(E%d="","",IFERROR(INDIRECT("\'"&E%d&"\'!C4"),""))' % (r, r)).font = Font(name=F)
    dv.add("C%d" % r)
sl.conditional_formatting.add("F7:F26", CellIsRule(operator="equal", formula=['"PASS"'], fill=GREEN))
sl.conditional_formatting.add("F7:F26", CellIsRule(operator="equal", formula=['"FAIL"'], fill=RED))
sl.conditional_formatting.add("F7:F26", CellIsRule(operator="equal", formula=['"INCOMPLETE"'], fill=AMB))
sl["A28"] = "Boards passed this shift"; sl["D28"] = '=COUNTIF(F7:F26,"PASS")'
sl["A29"] = "Boards failed this shift"; sl["D29"] = '=COUNTIF(F7:F26,"FAIL")'
sl["A30"] = "Notes"; sl["B30"].fill = YEL
for c in ("A28", "A29", "A30", "D28", "D29"):
    sl[c].font = Font(name=F, bold=True)
sl.freeze_panes = "A7"
sl.page_setup.orientation = "landscape"; sl.page_setup.fitToWidth = 1; sl.page_setup.fitToHeight = 0; sl.sheet_properties.pageSetUpPr.fitToPage = True

run_sheet(wb, "Run template", blank=True)
run_sheet(wb, "PTC011-1", "PTC011")
run_sheet(wb, "PTC012-1", "PTC012")

table_sheet(wb, "Shipments", ["shipment", "front_panels", "bare_pcbs", "assembled_pcbs"],
            {"purchase_order": "PO-123456", "batch_number": "B2", "product_type": "Assembled PCBs", "tester_name": "A. Tester",
             "test_date": "2026-11-28", "count_ordered": 50, "count_received": 50, "count_vs_po": "PASS",
             "assembled_pcbs_certificate_file": "CoC_B2.pdf; test_report_B2.xlsx", "assembled_pcb_certificate_review": "PASS",
             "tester_notes": "Front panels and bare PCBs not in this delivery."},
            "Fill the columns that apply to what was delivered. Count and certificate review are done once per delivery.")
table_sheet(wb, "Repairs", ["repair"],
            {"serial_number": "PTC012", "repair_number": 1, "date": "2026-12-01 14:00", "repaired_by": "B. Tech", "after_run": 1,
             "for_steps": "ripple3, wib3_led", "fault_found": "(example) converter 3 output low", "action_taken": "(example) part reworked",
             "parts_replaced": "(example)", "notes": "Retest as run 2, type Retest after repair, after_repair = 1.", "repair_photos": "PTC012_repair1_1.jpg"},
            "After a repair the board gets a new run (Run type: Retest after repair) that names this repair number.")

fl = wb.create_sheet("Fields")
fl["A1"] = "Every recorded field (same list as Section 6 of the procedure)"; fl["A1"].font = Font(name=F, bold=True, size=14)
for i, h in enumerate(["Sect.", "Group", "Field", "What", "Unit or limits", "Kind", "Now in", "In HWDB"], 1):
    style_head(fl.cell(3, i, h))
r = 4
for gid, sec, title, rows in GROUPS:
    for key, what, unit, src in rows:
        for i, v in enumerate([sec, title, clean(key), clean(what), clean(unit), kind(unit), "HWDB (automated)" if src == "A" else "Spreadsheet", "Yes" if src == "A" else "To add"], 1):
            c = fl.cell(r, i, v); c.font = Font(name=F, size=9); c.border = BOX; c.alignment = Alignment(wrap_text=True, vertical="top")
        r += 1
for i, w in enumerate([6, 26, 26, 55, 26, 8, 16, 9]):
    fl.column_dimensions["ABCDEFGH"[i]].width = w
fl.freeze_panes = "A4"
fl.auto_filter.ref = "A3:H%d" % (r - 1)

wb.save(sys.argv[1])
print("saved", sys.argv[1])
