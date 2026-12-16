"""Every value to record during PTC QC, one list for the per-step boxes and the summary table.

Each group becomes one "Data to record" box in the procedure (placed where make_v15.py puts
the marker <<DATA:group>>) and its rows are repeated in the summary table at the end.

Row: (key, what, unit / acceptance, source)
  key    -- column name in the QC spreadsheet and field name in the HWDB record
  source -- "A": produced by the automated test suite and written to the HWDB with its
               result today;
            "M": entered by the tester; kept in the QC spreadsheet for now, to be added to
               the HWDB record.
"""

GROUPS = [
    # (group id, section shown in the summary, title, rows)
    ("shipment", "4.1", "Shipment record (once per delivery)", [
        ("purchase_order", "Purchase order number", "text", "M"),
        ("batch_number", "Production batch number, if the vendor gives one", "text", "M"),
        ("product_type", "What the delivery holds", "Front panels / Bare PCBs / Assembled PCBs", "M"),
        ("tester_name", "Who did the reception checks", "text", "M"),
        ("test_date", "Date of the reception checks", "YYYY-MM-DD", "M"),
        ("count_ordered", "Quantity on the purchase order", "count", "M"),
        ("count_received", "Quantity received", "count", "M"),
        ("count_vs_po", "Received matches the purchase order", "PASS if equal", "M"),
        ("tester_notes", "Anything unusual about the delivery", "text", "M"),
    ]),
    ("front_panels", "4.1.1", "Front panels", [
        ("front_panel_photo", "Photo of one panel from the delivery (file name)", "image", "M"),
        ("fp_visual_sample", "10\\% sample, from the Canon photos: clean, undamaged, thumb screws included", "PASS/FAIL + defects", "M"),
        ("fp_mechanical_fit_sample", "10\\% sample: dimensions, holes and openings match the drawings", "PASS/FAIL", "M"),
    ]),
    ("bare_pcbs", "4.1.2", "Bare PCBs", [
        ("bare_pcb_photo_front", "Front photo of a bare PCB from the delivery (file name)", "image", "M"),
        ("bare_pcb_photo_back", "Back photo of the same PCB (file name)", "image", "M"),
        ("bare_pcbs_certificate_file", "Vendor certificate and test reports (file names)", "PDF / Excel / image", "M"),
        ("bare_pcb_certificate_review", "Certificate and test reports reviewed, no problems", "PASS/FAIL", "M"),
        ("bare_sample_checklist", "Sample board checklist, items (a)--(e), one result each", "PASS/FAIL each", "M"),
        ("bare_sample_sticker", "Sample board sticker: PCB serial, batch, date, inspector", "text", "M"),
    ]),
    ("assembled_pcbs", "4.1.3", "Assembled PCBs, per delivery", [
        ("assembled_pcbs_certificate_file", "Vendor certificate and test reports (file names)", "PDF / Excel / image", "M"),
        ("assembled_pcb_certificate_review", "Certificate and test reports reviewed, no problems", "PASS/FAIL", "M"),
    ]),
    ("photos", "5.1", "Photo inspection (start of the board run)", [
        ("photo_front", "Front photo (file name: serial, side, date)", "image", "M"),
        ("orientation_front", "Polarised parts on the front the right way round", "PASS/FAIL", "M"),
        ("photo_back", "Back photo (file name)", "image", "M"),
        ("orientation_back", "Polarised parts on the back the right way round", "PASS/FAIL", "M"),
        ("not_correct", "For each part that is wrong: reference designator, kind of part, "
                        "what is wrong (reversed, missing, wrong part, ...)", "list", "M"),
        ("visual_checklist", "Photo inspection checklist items (a)--(f), one result each", "PASS/FAIL each", "M"),
        ("aoi_inspection", "AOI Parts Mapper inspection of the board: result and report (file name)", "PASS/FAIL", "M"),
        ("defects", "Each defect: written description and close-up photo (file name)", "text + image", "M"),
    ]),
    ("run", "5.2.3", "Board run header (one row per test run of a board)", [
        ("serial_number", "PTC serial, scanned from the board's serial label", "PTC\\#\\#\\#", "A"),
        ("tester_name", "Tester", "text", "A"),
        ("test_location", "Where the test was done", "text", "A"),
        ("test_date / test_time", "When the run started", "date, time", "A"),
        ("run_number", "1 for the first test of this serial, +1 for every later run", "integer", "M"),
        ("run_type", "First test / Retest / Retest after repair", "choice", "M"),
        ("follows_run", "For a retest: the run it repeats", "integer", "M"),
        ("after_repair", "For a retest after repair: the repair number (Section~\\ref{section:repairs})", "integer", "M"),
        ("retest_reason", "For a retest without a repair: why (loose cable, wrong jumper, ...)", "text", "M"),
        ("som_serial", "Enclustra SoM serial (Section~\\ref{section:som_tests})", "10 digits", "M"),
        ("som_moved_from", "Serial of the board this SoM was recorded on before, if any", "PTC\\#\\#\\#", "M"),
        ("eeprom_serial", "Unique ID read from the PTC EEPROM (Section~\\ref{section:addr_tests})", "decimal, as printed by eeprom.py (the sheet shows the 12 hex digits)", "A"),
        ("eeprom_also_on", "Other serials with the same EEPROM ID, if any", "list", "M"),
        ("ambient_temperature", "Room temperature (Section~\\ref{section:som_tests})", "\\textdegree C", "M"),
        ("tester_notes", "Notes on the run", "text", "A"),
        ("overall_result", "PASS only if every row of the run passed", "PASS/FAIL", "A"),
    ]),
    ("prep", "5.2.3", "Test stand checklist", [
        ("prep_cables_connected", "Cables plugged in with power off, strain relief holding them", "PASS/FAIL", "M"),
        ("prep_ptc_seated", "PTC seated in the guardrails, Samtec connectors flush", "PASS/FAIL", "M"),
        ("prep_qc_board_power", "QC board 24\\,V supply: voltage on the DVM, current on the DC current meter "
                                "(221; the supply has no display); amber LED blinking", "V and mA; \\textcolor{red}{23.5--24.5\\,V, 350--450\\,mA}", "M"),
        ("prep_qc_board_network", "QC board answers on the network (ssh)", "PASS/FAIL", "M"),
        ("prep_qc_firmware_id", "QC board firmware ID (peek 0x800201f4)",
         "hex; 0x5143xxxx \\textcolor{red}{(pending the WIB emulation boot image and bench test)}", "M"),
        ("prep_fans_on", "12\\,V fan supply on", "PASS/FAIL", "M"),
        ("prep_sd_card", "SD card clicked into the PTC", "PASS/FAIL", "M"),
        ("prep_ptc_image", "PTC QC image on the SD card (ptc-image-qc), its version or build date", "text", "M"),
        ("prep_jumpers", "JT9, JT10, JT11 at 2--3, no other jumpers", "PASS/FAIL", "M"),
        ("prep_dip_film_removed", "Film removed from SWT1 and SWT2", "PASS/FAIL", "M"),
    ]),
    ("power", "5.3", "Power up without the SoM", [
        ("bare_power", "48\\,V current, no SoM, on the DC current meter (221)", "mA, $\\leq 100$", "M"),
        ("vp12_local", "VP12\\_LOCAL test point on the DVM", "V, 12.00--12.35", "M"),
        ("local_led_12v", "12V\\_LOCAL front panel LED on", "Yes/No", "M"),
    ]),
    ("dcdc", "5.3.1", "DC-DC converter checks (n = 0--5, 18 values)", [
        ("ripple{n}", "RIPPLE\\_n voltage on the DVM, SWT1 position n+1 only", "V, 12.00--12.35", "M"),
        ("ripple{n}\\_switch\\_period", "RIPPLE\\_n switching period on the scope", "$\\mu$s, 1.0--1.1", "M"),
        ("wib{n}\\_led", "WIB\\_n front panel LED on", "Yes/No", "M"),
    ]),
    ("som", "5.3.2", "SoM and boot", [
        ("som_serial", "SoM serial from its Data Matrix label", "10 digits", "M"),
        ("som_insertion", "SoM inserted without excess force, keying correct", "Yes/No", "M"),
        ("boot_current", "48\\,V current on the meter (221) a few seconds after power on", "mA, about 100--200 "
                         "\\textcolor{red}{(no limit yet)}", "M"),
        ("amber_led_blinking", "Amber LED on the SoM blinking", "Yes/No", "M"),
        ("12v_local_led_boot", "12V\\_LOCAL LED on", "Yes/No", "M"),
        ("pg_led_boot", "PG LED on", "Yes/No", "M"),
        ("fpga_done_led_boot", "FPGA DONE LED on", "Yes/No", "M"),
        ("serial_connection", "Root login on the PTC serial port", "Yes/No", "M"),
        ("repeat_boots", "Good boots out of 5", "count, 5", "M"),
        ("ambient_temperature", "Room temperature", "\\textdegree C", "M"),
    ]),
    ("load", "5.4.1", "DC-DC load test (n = 0--5, 30 values)", [
        ("load{n}\\_25pct", "Load current at 25\\% (0x216), PTC sensor 0x67+n", "A, 1.4--1.6", "M"),
        ("load{n}\\_50pct", "Load current at 50\\% (0x226), PTC sensor 0x67+n", "A, 2.9--3.1", "M"),
        ("load{n}\\_75pct", "Load current at 75\\% (0x236), PTC sensor 0x67+n", "A, 4.4--4.6", "M"),
        ("load{n}\\_100pct", "Load current at about 100\\% (0x23e), PTC sensor 0x67+n", "A, 5.9--6.1", "M"),
        ("ripple{n}\\_full\\_load", "AC ripple at full load, RMS on the scope", "mV RMS, $\\leq 200$", "M"),
    ]),
    ("sensors", "5.5.1", "I2C sensor tests (each reading saved with its result)", [
        ("iv_sensors", "PTC sensors 0x67--0x6c (WIB 0--5) at 25\\% load: voltage and current each",
         "12.00--12.35\\,V; 1.4--1.6\\,A", "A"),
        ("iv_sensors", "PTC SoM sensor 0x6d: voltage and current", "12.00--12.35\\,V; $\\leq 2$\\,A", "A"),
        ("iv_sensors", "PTC 2.5\\,V (0x6e) and 3.3\\,V (0x6f): voltage and current",
         "2.4--2.6 / 3.2--3.4\\,V; $\\leq 2$\\,A", "A"),
        ("qc_iv_sensors_25pct", "QC board sensors, all converters at 25\\% load: voltage and current each",
         "12.00--12.35\\,V; 1.4--1.6\\,A", "A"),
        ("temperature", "Each PTC temperature sensor (0x48--0x4B ...)", "\\textdegree C, room $\\pm 5$", "A"),
        ("memory", "Memory test (fillmem)", "PASS/FAIL", "A"),
        ("alert", "Each sensor's ALERT asserted and seen by the FPGA", "PASS/FAIL", "M"),
        ("over_temp_led", "OVER TEMP LED lit red during the alert test", "Yes/No", "M"),
    ]),
    ("addr", "5.5.2", "Addressing", [
        ("crate_addr_{n}", "SWT2 switch n+1 ON alone lights crate address ID n (n = 0--7)", "Yes/No", "M"),
        ("crate_addr_ptc_readback", "PTC reads its own switches (read\\_dip\\_switches), each switch", "PASS/FAIL", "M"),
        ("crate_addr_qc_readback", "QC board reads back the crate address the PTC drives (0x8002010c low byte = SWT2), "
                                   "each switch", "PASS/FAIL \\textcolor{red}{(pending the WIB emulation boot image and bench test)}", "M"),
        ("eeprom", "EEPROM read; the ID goes in eeprom\\_serial", "PASS/FAIL", "A"),
    ]),
    ("mcu", "5.5.3", "Microcontroller and EtherCAT", [
        ("mcu_program_jtag", "MCU programmed over the XMC Link (J14)", "PASS/FAIL", "M"),
        ("mcu_program_insitu", "MCU programmed in situ with openocd", "PASS/FAIL", "M"),
        ("ecat_link_led", "EtherCAT LINK LED on after Toggle Free-Run", "Yes/No", "M"),
        ("ecat_lost_frames", "Lost frames in Op mode", "count, 0", "M"),
        ("ecat_debug_leds", "Debug LEDs ERR green, LINKB green, PHY LED2 blinking green", "Yes/No", "M"),
        ("ecat_run_led", "ECAT RUN LED on", "Yes/No", "M"),
    ]),
    ("timing", "5.5.4", "Timing", [
        ("timing", "PTC timing status register after the endpoint reset", "hex; status 0x8, locked", "M"),
        ("timing_link_led", "Timing LINK LED on", "Yes/No", "M"),
        ("timing_rx_led", "RX LED on", "Yes/No", "M"),
        ("qc_timing_lock_{n}", "QC board timing status, emulated WIB slot n (n = 0--5)",
         "hex; 0x18000000 \\textcolor{red}{(slots 1 to 5 need QC firmware with the slot select)}", "M"),
        ("timing_rtt", "Round trip time, through the slot selected on the QC board", "clock ticks, about 100 \\textcolor{red}{(no limit yet)}", "M"),
        ("timing_tx_led", "TX LED lit during the round trip test", "Yes/No", "M"),
    ]),
    ("wib", "5.5.4", "WIB emulation checks (pending the WIB emulation boot image)", [
        ("priority_line_{n}", "Priority line n alone low: PTC timing status register as in the table (n = 0--5)",
         "PASS/FAIL", "M"),
        ("priority_highest_wins", "Two lines low at once: the higher slot is selected", "PASS/FAIL", "M"),
        ("wib_i2c", "PTC finds the six emulated WIBs at 0x38--0x3D on I2C bus 2; register 6 reads 0xBE",
         "PASS/FAIL", "M"),
        ("wib_i2c_crate_slot", "Register 4 of each emulated WIB gives the crate address and its slot", "PASS/FAIL", "M"),
    ]),
    ("eth", "5.5.5", "Ethernet", [
        ("gbe_link_led", "GbE LINK LED on", "Yes/No", "M"),
        ("gbe_ping", "PTC answers ping: packet loss and average time", "\\%, ms; 0\\% loss", "M"),
        ("gbe_throughput", "Transfer rate to the PTC", "MB/s, $> 12.5$", "M"),
        ("aux_led", "AUX LED on after writing its register", "Yes/No", "M"),
    ]),
    ("repair", "5.8", "Repair record (one row per repair)", [
        ("serial_number", "PTC serial", "PTC\\#\\#\\#", "M"),
        ("repair_number", "1 for the first repair of this serial, +1 for each later one", "integer", "M"),
        ("date", "When the repair was made", "date, time", "M"),
        ("repaired_by", "Who made the repair", "text", "M"),
        ("after_run", "The run whose failures it repairs", "integer", "M"),
        ("for_steps", "Failed rows it addresses (field names)", "list", "M"),
        ("fault_found", "What was wrong", "text", "M"),
        ("action_taken", "What was done", "text", "M"),
        ("parts_replaced", "Reference designators replaced", "list", "M"),
        ("notes", "Anything else", "text", "M"),
        ("repair_photos", "Close-ups of the defect or the repair, up to 6 (file names)", "images", "M"),
    ]),
]

import re

NOW = {"A": "HWDB", "M": "Sheet"}


def tt(key: str) -> str:
    k = key if "\\_" in key else key.replace("_", "\\_")
    k = k.replace("\\_", "\\_\\allowbreak{}")   # long field names may break after an underscore
    return "\\texttt{" + k.replace("{n}", "\\textit{n}") + "}"


def kind(unit: str) -> str:
    """Info: a fact recorded as it is (no acceptance). Check: judged PASS/FAIL or Yes/No.
    Reading: a measured value, PASS when inside its limits (some limits still open)."""
    if "PASS" in unit or "Yes/No" in unit:
        return "Check"
    if re.search(r"--|\$|hex;|count, |\\textdegree|clock|MB/s|\\%", unit):
        return "Reading"
    return "Info"


def box(gid: str) -> str:
    for g, sec, title, rows in GROUPS:
        if g == gid:
            out = ["\\begin{datarec}{%s}" % title,
                   "\\noindent\\begin{tabularx}{\\linewidth}{@{}>{\\raggedright\\arraybackslash}p{0.25\\linewidth}"
                   ">{\\raggedright\\arraybackslash}X>{\\raggedright\\arraybackslash}p{0.21\\linewidth}"
                   ">{\\raggedright\\arraybackslash}p{0.075\\linewidth}>{\\raggedright\\arraybackslash}p{0.065\\linewidth}@{}}",
                   "\\textbf{Field} & \\textbf{What} & \\textbf{Unit or limits} & \\textbf{Kind} & \\textbf{Now in}\\\\ \\hline"]
            for key, what, unit, src in rows:
                out.append("%s & %s & %s & %s & %s\\\\" % (tt(key), what, unit, kind(unit), NOW[src]))
            out += ["\\end{tabularx}", "\\end{datarec}"]
            return "\n".join(out)
    raise KeyError(gid)


def summary() -> str:
    out = ["\\begin{longtable}{@{}p{0.06\\linewidth}>{\\raggedright\\arraybackslash}p{0.26\\linewidth}"
           ">{\\raggedright\\arraybackslash}p{0.36\\linewidth}>{\\raggedright\\arraybackslash}p{0.13\\linewidth}"
           "p{0.07\\linewidth}@{}}",
           "\\textbf{Sect.} & \\textbf{Field} & \\textbf{What} & \\textbf{Now in} & \\textbf{HWDB}\\\\ \\hline\\endhead"]
    for g, sec, title, rows in GROUPS:
        out.append("\\multicolumn{5}{@{}l}{\\rule{0pt}{2.6ex}\\textbf{%s}}\\\\" % title)
        for key, what, unit, src in rows:
            now = "HWDB (automated)" if src == "A" else "Spreadsheet"
            out.append("%s & %s & %s & %s & %s\\\\" % (sec, tt(key), what, now, "Yes" if src == "A" else "To add"))
    out.append("\\end{longtable}")
    return "\n".join(out)
