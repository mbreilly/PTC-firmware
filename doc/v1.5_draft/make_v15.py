"""Build the v1.5 draft of the QC procedure from the v1.4 LaTeX source.

    python3 make_v15.py ../PTC_QC_Procedures.tex ../PTC_QC_Procedures_v1.5_draft.tex

Every edit is an exact text replacement on v1.4, so the script fails loudly if v1.4 changes.
The "Data to record" boxes and the summary table come from fields.py.
"""
import sys
from fields import box, summary

src, dst = sys.argv[1:3]
t = open(src).read()
HR = "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%"


def rep(old, new, count=1, first=False):
    """Replace old (which must occur exactly count times); first=True replaces only the first of them."""
    global t
    n = t.count(old)
    assert n == count, f"expected {count}x, found {n}x: {old[:70]!r}"
    t = t.replace(old, new, 1 if first else -1)


def before(anchor, text):
    rep(anchor, text + anchor)


def after(anchor, text):
    rep(anchor, anchor + text)


OPEN = r"\textcolor{red}"

# ---- preamble ------------------------------------------------------------------
rep("pdftitle={Overleaf Example}", "pdftitle={PTC QC Procedures v1.5 (draft)}")
rep(r"\usepackage{url}", r"""\usepackage{url}
\usepackage{float}
\usepackage{longtable}
\usepackage{mdframed}
\usepackage{colortbl}
\usepackage{textcomp}
% "Data to record" box: the values a step produces, their unit and acceptance, and where
% they are kept today (HWDB = written by the automated test suite; Sheet = QC spreadsheet)
\definecolor{recbg}{RGB}{238,244,251}
\definecolor{recline}{RGB}{35,85,150}
\newenvironment{datarec}[1]{\par\begin{mdframed}[backgroundcolor=recbg, linecolor=recline,
  linewidth=0.8pt, innertopmargin=5pt, innerbottommargin=5pt, innerleftmargin=6pt,
  innerrightmargin=6pt, skipabove=8pt, skipbelow=8pt]\footnotesize
  \renewcommand{\arraystretch}{1.15}\noindent\textbf{\textcolor{recline}{Data to record: #1}}\par\smallskip}
  {\end{mdframed}}
% fewer lines running into the margin: looser spacing where needed, smaller verbatim blocks
\setlength{\emergencystretch}{3em}
\makeatletter\renewcommand{\verbatim@font}{\ttfamily\footnotesize}\makeatother
% no figure wider than the text
\usepackage[export]{adjustbox}
\let\origincludegraphics\includegraphics
\renewcommand{\includegraphics}[2][]{\origincludegraphics[#1,max width=\linewidth]{#2}}""")

# ---- version table ----------------------------------------------------------------
after(r"v1.4 & 2026-09-30 & C. Zuschmidt & Integrated procedure for automated tests; testing redundancies not yet removed until further finalization \\",
      "\nv1.5 & 2026-12-01 & Penn PTC production & DRAFT. Data to record added to every step, with a summary table "
      "(Section~\\ref{app:data}); steps corrected from the production test runs of Oct--Nov 2026; retests and "
      "repairs (Section~\\ref{section:repairs}). Open items in " + OPEN + "{red}. Not approved. \\\\")

# ---- introduction -------------------------------------------------------------------
after(r"""    \item Installation of front panels and heatsinks, and storage for shipping
\end{itemize}
""", r"""
The reception checks are recorded once per delivery in a \textbf{shipment record}. Everything after that is recorded per board, in a \textbf{board run}: one complete pass of one PTC through the procedure. A board that is tested again (a retest, or a retest after a repair) gets a new run under the same serial number; earlier runs are never overwritten.
""")
rep(r"""    \item Section~\ref{section:procedure} shows the step by step procedures required to perform the QC tests
""", r"""    \item Section~\ref{section:procedure} shows the step by step procedures required to perform the QC tests. Each step ends with a \emph{Data to record} box listing every value it produces

    \item Section~\ref{app:data} lists every recorded value in one table, with where it is kept today and whether it still has to be added to the HWDB
""")

# ---- equipment ----------------------------------------------------------------------
rep(r"101 & Digital camera capable of 12MP &  For taking high resolution photographs of both sides of assembled boards \\",
    r"101 & Canon EOS Rebel T7 DSLR camera (24\,MP) & For high resolution photographs of both sides of every assembled board, and of front panels and bare PCBs at reception. Mounted on a fixed stand above the ESD mat and connected to the Linux machine by USB, so every photo is taken from the same height with the same lighting \\")
rep(r"102 & Microscope and camera &  For reception checkout of defects in front panels and bare PCBs \\",
    r"102 & AOI Parts Mapper software & Visual inspection from the front and back photos taken with the Canon camera (101): reception checkout of front panels and bare PCBs, and each assembled PCB (Section~\ref{section:software}) \\")
rep(r"for entering assembled PCBs into DUNE HWDB  \\",
    r"for entering assembled PCBs into DUNE HWDB. Must read the 2D codes on the PTC serial labels and the Data Matrix on the Enclustra SoM label \\")
rep(r"""    \end{tabularx}
    \caption{List of visual inspection components and their corresponding codes}
    \label{tab:visual_components}
\end{table}""",
    r"""        \hline
        104 & Label printers and label designer software & Brother QL-810W (29\,mm tape) and Brother PT-D600 (TZe tape), printed from the label designer (Section~\ref{section:software}) \\
        \hline
        105 & Reference board & A known-good assembled PTC. Its front and back photos are the baseline for the component orientation check (4.1.3) \\
        \hline
        106 & QC spreadsheet & Holds the values in the \emph{Data to record} boxes marked \emph{Sheet} until the HWDB record includes them (Sections~\ref{section:recording} and~\ref{app:results}) \\
    \end{tabularx}
    \caption{List of visual inspection components and their corresponding codes}
    \label{tab:visual_components}
\end{table}

\subsubsection{Inspection and Label Software}
\label{section:software}

Both programs run as web pages on the lab server and are opened in a browser on the Penn network or VPN, with the shared lab login.

\textbf{AOI Parts Mapper} (item 102), \url{http://128.91.45.130/aoi/}: automated optical inspection software developed at Penn for the PTC. It uses the front and back photos taken with the Canon camera (101) on the photo stand (Figure~\ref{photo_stand}). It places every part from the PTC final design files (ODB++, design ptc4a\_v1j) onto those photos, lined up on the fiducials, and compares each board with the reference board (105): polarised parts (capacitors, diodes, LEDs, ICs) for orientation, and every checked part for presence (Figure~\ref{aoi_screenshot}). The tester answers each flagged part: good, bad, missing, not stuffed or covered. Answers given on the reference board set the expected state for every later board, and the answers train its models for missing parts and polarity. An inspection gives PASS, FAIL or NEEDS A LOOK for each board, with a report, and every check is kept in its database under the board serial.

\textbf{Label designer} (item 104), \url{http://128.91.45.130/labels/}: makes and prints labels on either printer. Choose the printer, pick a template made for it (for example the 10\,mm PTC serial label: a DataMatrix code with the serial printed beside it), check the preview, and print one label or a chain of serials. The code on the PTC serial label must be readable by the code scanner (103).""")
rep(r"""        \hline
        103 & Code Scanner""", r"""        \hline
        103 & Code Scanner""")

# ---- overview: order of the steps and how results are recorded -------------------------
after(r"Final assembly involved installing heatsinks and front panels, and preparing the boards for packaging and shipment.",
      r"""

\subsection{Order of the Steps}
\label{section:order}

The order below puts each step where the board is in the right state for it and the data it needs is already known. Section numbers refer to Section~\ref{section:procedure}.

\smallskip
\renewcommand{\arraystretch}{1.15}
\noindent\begin{tabularx}{\linewidth}{@{}rX@{}}
\multicolumn{2}{@{}l}{\textbf{Shipment record (once per delivery)}}\\
1 & Tester, purchase order, batch number and the product in the delivery: front panels, bare PCBs or assembled PCBs. Each delivery holds one kind of product; another product on the same purchase order is a separate record.\\
2 & That product's checks only (4.1.1, 4.1.2 or the per-delivery part of 4.1.3): counts, photos, vendor certificates, samples, notes.\\[3pt]
\multicolumn{2}{@{}l}{\textbf{Board run (once per PTC, and again for every retest)}}\\
0 & Before testing: print serial labels for a batch of new boards and stick one on each board.\\
1 & Tester name and serial scan (moved from the end of 4.2.3). Look the serial up: a new board, a retest (record why), or a retest after a repair (record the repair first, Section~\ref{section:repairs}).\\
2 & 4.1.3 front photo, then the front orientation check; back photo, then the back orientation check. Off the test stand, before the SoM and heatsinks are fitted. Not repeated on a retest unless parts were changed.\\
3 & 4.2.3 test stand checklist, including the QC board supply readings.\\
4 & 4.3.1 power checks without the SoM.\\
5 & Fit the SoM; 4.3.2 SoM and boot tests; record the room temperature.\\
6 & Automated tests (4.5): EEPROM, memory, PTC sensors, QC board sensors at 25\% load, temperatures, sensor alerts and the OVER TEMP LED. Done before the load test so a board with a bad sensor or EEPROM fails before the long load sequence.\\
7 & 4.4.1 DC-DC load test, converter by converter, with the RMS ripple at full load.\\
8 & 4.5.2 crate address switches.\\
9 & 4.5.4 timing: PTC lock, QC board lock, LEDs, round trip.\\
10 & 4.5.5 Ethernet: LINK LED, ping, throughput, AUX LED.\\
11 & 4.5.3 microcontroller and EtherCAT (moved to the end, since it is done from the Windows machine).\\
12 & Notes; overall result: PASS only if every recorded row passed.\\
\end{tabularx}

\subsection{Recording Results}
\label{section:recording}

Every step in Section~\ref{section:procedure} ends with a \emph{Data to record} box. Each row gives a field name, what to record, its unit or limits, its kind, and where the value is kept today. The kind says how the value is judged:

\begin{itemize}
    \item \textbf{Info}: a fact recorded as it is, such as a serial number, a count, a date or a file name. It has no acceptance criterion and no PASS/FAIL.
    \item \textbf{Check}: a step the tester judges, recorded as PASS/FAIL (or Yes/No).
    \item \textbf{Reading}: a measured value, recorded with its unit; it is PASS when it is inside its limits. A few readings have no limit yet (marked in red) and are recorded without a result.
\end{itemize}

Where the value is kept today:

\begin{itemize}
    \item \textbf{HWDB}: produced by the automated test suite (Section~\ref{section:automated_test}) and written to the board's HWDB record with its result.
    \item \textbf{Sheet}: read or judged by the tester. \textbf{For now these values are entered in the QC spreadsheet}, one row per board run (one row per delivery for shipment records, one row per repair for repair records), using the field names as column names. \textbf{All of them should be in the HWDB}: the summary table in Section~\ref{app:data} lists them so the HWDB record can be extended to hold them, after which the spreadsheet is no longer needed.
\end{itemize}

Rules for every record:
\begin{itemize}
    \item Every spreadsheet row starts with the board serial number, the run number, the date and time, and the tester's name, so it can be matched to the HWDB record of the same run.
    \item Record the value read, with its unit, not only PASS/FAIL. A value with limits is PASS when it is inside them (limits are inclusive); the tester does not judge it separately.
    \item Yes/No checks are worded so that Yes is the good answer, and are recorded as PASS (Yes) or FAIL (No).
    \item A step that could not be done (for example the equipment was not available) is recorded as ERROR with a note, not left blank.
    \item Photos are kept as files named with the serial number, the side and the date, and the file name is recorded.
    \item The overall result of a run is PASS only if every recorded row of that run is PASS.
\end{itemize}""")

# ---- 4.1 reception -------------------------------------------------------------------------
rep(r"    \textbf{Note:} For all visual inspections, the \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.",
    r"    \textbf{Note:} Each visual inspection check is judged \textcolor{blue}{\textbf{PASS/FAIL}}. The other values in a shipment record (purchase order, batch, product, tester, date, counts, file names, notes) are information: they are recorded as they are and have no pass/fail. Each \emph{Data to record} box says which is which in its \emph{Kind} column.")
after(r"says which is which in its \emph{Kind} column.",
      r"""

The checks of 4.1.1--4.1.3 that concern a whole delivery are recorded once per delivery in a \textbf{shipment record}, not repeated with every board. Start the record with the purchase order, the batch number and the product the delivery holds; only that product's checks follow. A delivery is recorded once: check that the same purchase order, product and batch has not been recorded before. Keep the shipment records in the spreadsheet for now; each delivery should get its own HWDB entry, in the same database as the boards.

""" + box("shipment"))
rep(r"        \item \textbf{Identification and Counting} – Verify that the correct number of panels has been received as per the purchase order.",
    r"""        \item \textbf{Identification and Counting} – Verify that the correct number of panels has been received as per the purchase order. Record the quantity ordered and the quantity received.
        \item \textbf{Photo} – Photograph one panel from the delivery, outside face up, the same way round every time. Check there is no glare on the printing and the openings are sharp.""")
rep(r"The front panels are not tracked in the DUNE HWDB and not serialized.",
    r"The front panels are not serialized, but each delivery should be recorded in the DUNE HWDB as a shipment record (in the spreadsheet for now).")
before(r"\subsubsection{Visual Inspection of Bare PCBs}", box("front_panels") + "\n\n")
rep(r"""        \item \textbf{Identification and Counting} – Verify that the correct number of PCBs has been received as per the purchase order.
        \item \textbf{Reviewing quality certificates}""",
    r"""        \item \textbf{Identification and Counting} – Verify that the correct number of PCBs has been received as per the purchase order. Record the quantity ordered and the quantity received.
        \item \textbf{Photos} – Photograph a bare PCB from the delivery, front and back. Wear the ESD strap and handle it by the edges; lay it the same way round every time and turn it over top to bottom for the back.
        \item \textbf{Reviewing quality certificates}""", count=2, first=True)
rep(r"""        \item \textbf{Identification and Counting} – Verify that the correct number of PCBs has been received as per the purchase order.
        \item \textbf{Reviewing quality certificates}""",
    r"""        \item \textbf{Identification and Counting} – Verify that the correct number of PCBs has been received as per the purchase order. Record the quantity ordered and the quantity received (shipment record).
        \item \textbf{Reviewing quality certificates}""")
rep(r"                \item Make a copy of QC certificates and test reports and upload them to DUNE HWDB. ",
    r"                \item Make a copy of QC certificates and test reports (PDF, Excel or a scan) and upload them to DUNE HWDB. Keep the files before recording the review result, and record their file names.", count=2)
before(r"\subsubsection{Visual Inspection of Assembled PCBs}", box("bare_pcbs") + "\n\n")
rep(r"At this stage, all PPE should be worn to prevent damage from ESD discharge and contamination.",
    r"At this stage, all PPE should be worn to prevent damage from ESD discharge and contamination. Counting and the certificate review are done once per delivery and go in the shipment record. The photos, the orientation check, the photo inspection and the serial scan are done for each board at the start of its board run (Section~\ref{section:order}).")
rep(r"                \item Take a high resolution photograph of the front and back of the boards, and upload to the DUNE HWDB.",
    r"""                \item Take a high resolution photograph of the front and back of each board, and upload to the DUNE HWDB. Take the photos off the test stand, before the SoM and the heatsinks are fitted, so that no part is hidden:
                \begin{enumerate}
                    \item Lay the board on the ESD mat under the fixed camera, front side up (heatsink side, DC-DC converters), with the D-sub connector and the SFP cages at the top. Line it up with the photo of the reference board so that every photo is framed the same way.
                    \item Check that there is no glare on the chips and that the serial label is readable, then take the front photo.
                    \item Turn the board over top to bottom (the D-sub and SFP cages end up at the bottom) without moving the camera or the lights, and take the back photo.
                    \item Name each file with the serial number, the side and the date, and record the file names.
                \end{enumerate}
                \item \textbf{Orientation check.} After each photo, compare every polarised part on that side with the same part in the reference board photo: tantalum and polymer capacitors ([+] marker or band), diodes (band), LEDs (cathode mark) and ICs (pin 1 dot or marking). Use the board's assembly drawing (or ODB++ design) and BOM to find every polarised part. For each part that is not right, record its reference designator, the kind of part and what is wrong (reversed, missing, wrong part, damaged). A side with any part not right is FAIL. The check can be done by eye or with the AOI Parts Mapper (item 102), which marks every polarised part on the photo, flags the ones that differ from the reference board and keeps the answers with the board serial. The orientation check helps the photo inspection below; it does not replace it.""")
rep(r"                        \item Incorrect orientation of ICs and polarized components (check pin 1 marker on ICs, and [+] marker on tantalum and polymer capacitors)",
    r"                        \item Incorrect orientation of ICs and polarized components (check pin 1 marker on ICs, [+] marker on tantalum and polymer capacitors, and the band or cathode mark on diodes and LEDs)")
rep(r"                \item All boards, whether pass or fail, will have their serial codes scanned into the DUNE HWDB, and the result of the pass or fail will be noted.",
    r"                \item All boards, whether pass or fail, will have their serial codes scanned into the DUNE HWDB, and the result of the pass or fail will be noted. The serial is scanned from the board's serial label at the start of the board run (Section~\ref{section:dut_setup}).")
# editorial: v1.4 says "bare" in the assembled PCB section
rep(r"""Any bare PCBs rejected from the visual inspection process and placed in the box labeled "Rejected bare PCBs" shall be reported to a UPenn electronics engineer. The non-conformance issues will be reported to the vendor.""",
    r"""Any assembled PCBs rejected from the visual inspection process and placed in the box labeled "Rejected Assembled PCBs" shall be reported to a UPenn electronics engineer. The non-conformance issues will be reported to the vendor.

""" + box("assembled_pcbs") + "\n\n" + box("photos"))

# ---- 4.2.3 preparing a DUT -----------------------------------------------------------------------
after(r"""\subsubsection{Preparing a DUT for Testing}
\label{section:dut_setup}
""", r"""
\textbf{Serial labels.} Before a batch of new boards is tested, print a serial label for each board (a 2D code with the serial printed beside it) and stick one on each board. Use the next serials that are not yet in the HWDB and have not been printed before, and keep a log of the serials printed. """ + OPEN + r"""{(Open: the serial format, e.g.\ PTC001, is not yet formally confirmed.)}

\textbf{Start of the board run.} Record the tester's name and scan the board's serial label first, so that every later value is filed under it. Then look the serial up in the HWDB and the spreadsheet:
\begin{itemize}
    \item \textbf{New board}: run number 1, run type \emph{First test}.
    \item \textbf{Tested before, no repair since}: a retest. The run number is one more than the last run; record which run it repeats and why it is being retested (for example a loose cable on the QC board, a wrong jumper, the scope set up wrong).
    \item \textbf{Repaired since the last run}: record the repair first (Section~\ref{section:repairs}), then retest with run type \emph{Retest after repair} and the repair number.
    \item If the serial has more than one HWDB entry, stop and tell a UPenn electronics engineer; do not add to either entry.
\end{itemize}
Before the first run of a shift, check that the HWDB can be reached and that the token is valid (Section~\ref{section:automated_test}); if it cannot, the run can go ahead with the results kept for upload later. Then take the front and back photos with the orientation checks (4.1.3).

""")
rep(r"Initial current consumption should be about 400mA.",
    r"Initial current consumption should be about 400mA. Once the amber LED is blinking, record the voltage and current shown on the supply's display. " + OPEN + r"{Proposed limits 23.5--24.5\,V and 350--450\,mA, to be confirmed.}")
rep(r"It should come up as 192.168.200.10 on the network.",
    r"It should come up as 192.168.200.10 on the network. " + OPEN + r"{(Open: Section~\ref{section:automated_test} uses 192.168.20.101 for the QC board and 192.168.20.100 for the PTC; one set of addresses should be chosen.)} Record whether the QC board answers.")
rep(r"        \item Finally, scan the DUT serial number with the scanner.  \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL, with serial number noted in HWDB}}.",
    r"        \item The DUT serial number was scanned at the start of the board run (above). Check that the label on the board on the stand matches it.  \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL, with serial number noted in HWDB}}.")
before("\n\n" + HR + "\n\\newpage\n\\subsection{Manual QC Tests}",
       "\n\nEach numbered step above is one row of the test stand checklist, recorded PASS or FAIL.\n\n" + box("run") + "\n\n" + box("prep"))

# ---- 4.3 manual tests ----------------------------------------------------------------------------------
before(r"\subsubsection{DC-DC Converter Checks}", box("power") + "\n\n")
rep(r"Acceptance criteria are the same in all cases.",
    r"Acceptance criteria are the same in all cases. Record all 18 values: the voltage, the switching period and the LED for each converter.")
before(r"\subsubsection{SoM Tests}", box("dcdc") + "\n\n")
rep(r"                \item Scan the Enclustra module QR code, and enter this to be tracked in the database. ",
    r"                \item Scan the Data Matrix code on the Enclustra module label (v1.4 says QR code). It holds only the 10-digit SoM serial printed beside it, e.g.\ 2503804780; if the scan does not give 10 digits, scan again (a PTC serial label scanned by mistake is the usual cause). Record it as the run's SoM serial. A SoM should only ever be on one PTC: if the serial is already recorded on another board, check whether it was moved on purpose; if so, record the board it came from, otherwise scan again. ")
rep(r"Initially, PTC will consume about 100-200mA. After a few seconds, the amber LED on the Enclustra board will start blinking at a few Hz and remain blinking.",
    r"Initially, PTC will consume about 100-200mA; record the current a few seconds after power on " + OPEN + r"{(no limit set yet)}. After a few seconds, the amber LED on the Enclustra board will start blinking at a few Hz and remain blinking; record whether it does.")
rep(r"Repeat the bootup procedure 5 times. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.",
    r"""Repeat the bootup procedure 5 times and record the number of good boots. \textcolor{blue}{\textbf{Acceptance criteria: 5 of 5}}.
        \item \textbf{Room temperature} Record the room (ambient) temperature from the bench thermometer. It is the reference for the temperature sensor check in Section~\ref{section:i2c_tests}.""")
before("\n" + HR + "\n\\newpage\n\\subsection{Semi-automated QC Tests}", box("som") + "\n\n")

# ---- 4.4.1 load test -------------------------------------------------------------------------------------
rep(r"\textcolor{blue}{\textbf{Acceptance criteria: $1.5A\pm100mA$}}.",
    r"Record the load current. \textcolor{blue}{\textbf{Acceptance criteria: $1.5A\pm100mA$}}.", count=2)
rep(r"Confirm the coresponding current draws are 3A, 4.5A, and 6A.",
    r"Confirm the corresponding current draws are 3A, 4.5A, and 6A, and record each.")
rep(r"and note the AC ripple with an RMS measurement. \textcolor{blue}{\textbf{Acceptance criteria: $\pm200mV$}}.",
    r"and record the AC ripple with an RMS measurement. Measure promptly, as loads over 50\% should not run for more than a few minutes. \textcolor{blue}{\textbf{Acceptance criteria: $\leq 200mV$ RMS}}.")
rep(r"correspond to converters 1 through 5. Repeat the test for all converters. Acceptance criteria are same as above.",
    r"""correspond to converters 1 through 5 (the registers run backwards: converter $n$ is at \texttt{0x8002004c} $- 4n$). Repeat the test for all converters, one at a time, turning each converter's load back down before moving on to the next. Acceptance criteria are same as above. """ + OPEN + r"""{To confirm: which QC board sensor mux (0x70--0x75) belongs to which converter and whether it is reversed like these registers, and the value that turns a load off (0x0 assumed).}""")
before("\\subsection{Automated Test Setup}", box("load") + "\n\n")

# ---- 4.5 automated test setup --------------------------------------------------------------------------------
rep(r"""                \item Manual tests include ethercat, GbE, [TBD] """,
    r"""                \item Manual tests include the test stand checklist (4.2.3), the readings without the SoM (4.3.1), the SoM and boot checks (4.3.2), the room temperature, the load currents and ripple (4.4.1), the OVER TEMP LED, the 8 crate address switches, MCU and EtherCAT, the timing LEDs and round trip, and the Ethernet LEDs, ping and throughput. Until the suite prompts for all of them, record them in the QC spreadsheet (Section~\ref{section:recording}). """)
rep(r"then capture a webcam image of the board and post it.",
    r"then post the front and back photos taken at the start of the run (4.1.3). The overall result is PASS only if every row passed. Each board has one HWDB entry; each run is added to it with its tester, date and run number, so retests and repairs are kept under the same serial.")
rep(r"Confirm the log reports each upload succeeded.",
    r"Confirm the log reports each upload succeeded. If an upload fails, keep the record and the photos and upload them later; do not test the board again just to upload.")
rep(r"The full set of values to be written into the HWDB will be parsed by a Python scope (to be written) and assigned PASS/FAIL values based on the acceptance criteria.",
    r"The full set of values to be written into the HWDB is read on the DUT, checked against the acceptance criteria below and saved with each result: every sensor's voltage and current, and every temperature, not only PASS/FAIL.")
rep(r"All 8 temperature sensors should read close to ambient temperature.",
    r"All 8 temperature sensors should read close to ambient temperature (the room temperature recorded in Section~\ref{section:som_tests}). " + OPEN + r"{Only 4 sensor addresses are known (0x48--0x4B); the other 4 are still to be found.}")
rep(r"and readback the ALERT register over I2C. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.",
    r"and readback the ALERT register over I2C, and check that the FPGA flags it too in register \texttt{0x80020108} (the v1.4 script read \texttt{0x80020104}, which is the timing status register). Afterwards restore each sensor's defaults. " + OPEN + r"{To confirm: the defaults (max VIN 0xFFF0, alerts disabled).} \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.")
rep(r"the OVER TEMP LED should illuminate in RED on the front panel.",
    r"the OVER TEMP LED should illuminate in RED on the front panel; watch it while the ALARM test runs.")
before(r"\subsubsection{Addressing}", box("sensors") + "\n\n")
rep(r"This will read the globally unique serial ID from the EEROM.",
    r"This will read the globally unique serial ID from the EEPROM. Record it as the run's EEPROM ID. Each PTC has its own: if the same ID is already recorded on another serial, record that and tell a UPenn electronics engineer, as the serial label may be on the wrong board.")
before(r"\subsubsection{Microcontroller Tests}", box("addr") + "\n\n")
after(r"""\subsubsection{Microcontroller Tests}
\label{section:mcu_tests}
""", r"""
These steps are done from the Windows machine, so they are done last in the board run (Section~\ref{section:order}).
""")
rep(r"PHY\_KED2=BLINK GREEN.", r"PHY LED2=BLINK GREEN. Record the number of lost frames.")
before(r"\subsubsection{Timing}", box("mcu") + "\n\n")
rep(r"The RTT in milliseconds should be displayed.",
    r"The RTT in clock ticks (v1.4 says milliseconds) should be displayed; record it " + OPEN + r"{(no limit set yet)}.")
rep(r"0x18073f00 # endpoint out of reset, and showing 0x8 status (good)",
    r"0x18073f00 # endpoint out of reset, and showing 0x8 status (good)")
before(r"\subsubsection{Ethernet Tests}", box("timing") + "\n\n")
rep(r"Issue the \texttt{ping} commands from the Linux test machine and ensure the DUT responds.",
    r"Issue the \texttt{ping} commands from the Linux test machine and ensure the DUT responds. Record the packet loss and the average time.")
rep(r"\textcolor{blue}{\textbf{Acceptance criteria: $>12.5MB/s$}}.",
    r"Record the rate. \textcolor{blue}{\textbf{Acceptance criteria: $>12.5MB/s$}}.")
rep(r"Illuminate the LED by writing the register address \texttt{\textcolor{red}{TBD}}.",
    r"Illuminate the LED by writing the register address \texttt{\textcolor{red}{TBD}}. " + OPEN + r"{Until the register is known, record whether the LED is on.}")
before("\n" + HR + "\n\\newpage\n\\subsection{Mechanical Installations}", "\n" + box("eth") + "\n")

# the file in doc/images is WEIC.png; weic.png only works on case-insensitive file systems
rep(r"{images/weic.png}", r"{images/WEIC.png}")


# ---- equipment as set up at Penn (photos of 2026-12-01) ---------------------------------
rep(r"Mounted on a fixed stand above the ESD mat and connected to the Linux machine by USB, so every photo is taken from the same height with the same lighting \\",
    r"Mounted on a copy stand above the ESD mat, lit by two magnifier lamps (Figure~\ref{photo_stand}), and connected to the Linux machine by USB, so every photo is taken from the same height with the same lighting \\")
after(r"""        \label{scanner}
    \end{figure}""", r"""

    \begin{figure}[h!]
        \centering
        \includegraphics[width=\textwidth]{images/aoi_parts_mapper.jpg}
        \caption{AOI Parts Mapper (item 102) on a PTC board: the front photo from the Canon camera with every part from the ODB++ design placed on it. The selected part (UT30) is shown with its reference photo and the GOOD / BAD / MISSING / NS answers; the list on the right shows the parts in the check.}
        \label{aoi_screenshot}
    \end{figure}""")
rep(r"202 & 24V @ 3A laboratory power supply and cable  &  24V for QC board, 12V for cooling fans \\",
    r"202 & 24V power supply and cable (at Penn: Mean Well SE-450-24, 24V 18.8A) & 24V for QC board. The 12V for the cooling fans comes from a second supply (at Penn: TDK-Lambda SWS150-12, 12V 12.5A) \\")
rep(r"203 & 48V @ 12.5A power supply  &  For PTC device under test (DUT) \\",
    r"203 & 48V @ 12.5A power supply  &  For PTC device under test (DUT). At Penn: Mean Well RSP-750-48 (48V, 15.7A) \\")
rep(r"204 & Oscilloscope, at least 2 channels and probes, at least 100MHz bandwidth  &",
    r"204 & Oscilloscope, at least 2 channels and probes, at least 100MHz bandwidth (at Penn: Tektronix MSO4104) &")
rep(r"205 & Digital volt meter (DVM)  &  For probing test points\\",
    r"205 & Digital volt meter (DVM) (at Penn: Fluke handheld) &  For probing test points\\")
rep(r"209 & GbE network switch & For connecting PTC and QC board to Linux machine  \\",
    r"209 & GbE network switch & For connecting PTC and QC board to Linux machine (at Penn: Netgear switch on the instrument shelf, TP-Link Omada switch on the bench) \\")
rep(r"215 & Microcontroller programming pod & Infineon XMD Link, for XMC-4300 \\",
    r"""215 & Microcontroller programming pod & Infineon XMC Link, for XMC-4300 \\
        \hline
        216 & Xilinx JTAG cable & For programming the timing master FPGA (4.2.2). At Penn: Digilent JTAG-HS3 \\
        \hline
        217 & Network power switch & Digital Loggers Web Power Switch Pro: switches the supplies from the Linux machine or a browser. Outlets at Penn: 24V QC board \#5, 12V fans \#8, 48V PTC \#4 \\
        \hline
        218 & Spectrum analyzer (optional) & Agilent N9320B, for debugging noise and ripple; not needed for the procedure \\
        \hline
        219 & EtherCAT embedded PC & Beckhoff CX8110, for the EtherCAT tests (5.5.3). On a DIN rail next to the 10/100 media converter (211) \\
        \hline
        220 & 24V DIN-rail supply for item 219 & Siemens SITOP PSU8200 (6EP3334-8SB00-0AY0, 24V 10A), fed through an Eaton FAZ-C5/1 circuit breaker \\""")
after(r"""        \label{qc_test_stand_close}
    \end{figure}""", r"""

    \begin{figure}[h!]
        \centering
        \includegraphics[width=0.85\textwidth]{images/setup_bench.jpg}
        \caption{Test bench at Penn: QC board with a PTC seated, cooling fan, DVM, network switch, and the Linux machine's screen and keyboard.}
        \label{setup_bench}
    \end{figure}

    \begin{figure}[h!]
        \centering
        \includegraphics[width=0.85\textwidth]{images/setup_instruments.jpg}
        \caption{Instrument shelf at Penn: Tektronix MSO4104 oscilloscope, Agilent N9320B spectrum analyzer, Mean Well 24V supply and network switch. The tag on the shelf lists the power switch outlets for the 24V QC board, 12V fan and 48V PTC supplies.}
        \label{setup_instruments}
    \end{figure}

    \begin{figure}[h!]
        \centering
        \includegraphics[width=0.7\textwidth]{images/setup_power_switch.jpg}
        \caption{Network power switch (Digital Loggers Web Power Switch Pro) and the JTAG-HS3 cable on the bench.}
        \label{setup_power_switch}
    \end{figure}""")
rep(r"and illustrated in Figures~\ref{qc_test_stand} -- Figures~\ref{qc_test_stand_close}.",
    r"and illustrated in Figures~\ref{qc_test_stand} -- \ref{setup_power_switch}. Figures~\ref{setup_bench}--\ref{setup_power_switch} show the bench as set up at Penn.")


# long monospace strings from v1.4 that ran into the right margin
rep(r"\texttt{0x80020048, 0x80020044, 0x80020040, 0x8002003c, 0x80020038}",
    r"\texttt{0x80020048}, \texttt{0x80020044}, \texttt{0x80020040}, \texttt{0x8002003c}, \texttt{0x80020038}")
rep(r"\item \texttt{pip install -r ptctestclient/requirements.txt -r ptctestsuite/requirements.txt}",
    r"\item \texttt{pip install -r ptctestclient/requirements.txt} \\ \texttt{\phantom{pip install}-r ptctestsuite/requirements.txt}")
rep(r"""run the command \newline \verb|openocd -f ptc-flash.cfg -c "set FIRMWARE { /home/root/xmc4300_firm.elf }|.""",
    r"""run the command
\begin{verbatim}
openocd -f ptc-flash.cfg -c "set FIRMWARE { /home/root/xmc4300_firm.elf }"
\end{verbatim}""")

rep(r"\verb|ethercat/xmc4300_proj/xmc4300_proj/SSC/XMC_ESC.xml|", r"\path{ethercat/xmc4300_proj/xmc4300_proj/SSC/XMC_ESC.xml}")

# keep the equipment tables where they are written (v1.4's [h] lets the longer table 1 float to the end)
rep(r"\begin{table}[h]" + "\n", r"\begin{table}[H]" + "\n", count=3)

# ---- packing, repairs, summary --------------------------------------------------------------------------------
rep(r"Ensure that the overall test result for the DUT is entered in the HWDB.",
    r"Ensure that the overall test result for the DUT is entered in the HWDB: PASS only if every recorded row of the run passed.")
after(r"Temperature as measured on top of heatsinks \textcolor{blue}{\textbf{Acceptance criteria: $<60C$}} for all heatsinks.",
      r"""

""" + HR + r"""
\newpage
\subsection{Retests and Repairs}
\label{section:repairs}

A board keeps its serial number and its single HWDB entry for life. Every test of it is a new run with the next run number; nothing from an earlier run is changed or deleted.

\begin{itemize}
    \item \textbf{Retest without a repair}: for a failure caused by the setup rather than the board (loose cable, wrong jumper, instrument set up wrong). Record why in the run header (\texttt{retest\_reason}) and which run it repeats.
    \item \textbf{Repair}: when a board fails and is repaired, record the repair before it is retested, with close-up photos of the defect or the repair. Then retest it as \emph{Retest after repair}, giving the repair number.
    \item A board that has been repaired but not yet retested should be kept on a list of boards waiting for a retest.
    \item The photos and orientation checks (4.1.3) need not be repeated on a retest, unless parts were changed.
\end{itemize}

""" + box("repair"))
rep(r"""\textbf{Notes:}\\
""", r"""\textbf{Notes:}\\

""" + HR + r"""
\newpage
\section{Summary of Recorded Data}
\label{app:data}

Every value in the \emph{Data to record} boxes, in the order of the procedure. \textbf{Now in}: \emph{HWDB (automated)} values are written to the board's HWDB record by the automated test suite today; \emph{Spreadsheet} values are entered by the tester in the QC spreadsheet for now (Section~\ref{section:recording}). \textbf{HWDB}: every value should be in the HWDB; \emph{To add} marks the ones the HWDB record does not hold yet. Fields written with \textit{n} repeat for each converter (0--5) or switch (0--7).

{\footnotesize
\renewcommand{\arraystretch}{1.1}
""" + summary() + r"""
}
""")

# Figure 1: the Canon on its photo stand replaces the v1.4 microscope picture
rep(r"""        \includegraphics[scale=1.25]{images/microscope.png} 
        \caption{Visual inspection components (microscope and camera)}""",
    r"""        \includegraphics[width=0.55\textwidth]{images/setup_photo_stand.jpg}
        \caption{Photo stand at Penn: the Canon EOS Rebel T7 on a copy stand over the ESD mat, with two magnifier lamps for even lighting. Boards are photographed here off the test stand.}
        \label{photo_stand}""")

# Section 5: the QC spreadsheet replaces the end of shift checklist (text in sec5.tex)
import os as _os
_a = t.index(r"\section{End of Shift Checklist}")
_b = t.index("%%%%", _a)
t = t[:_a] + open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "sec5.tex")).read() + "\n" + t[_b:]

# visual inspection is done on the Canon photos, not under a microscope (user, 2026-12-01)
for _old, _new in [
    (r"should be examined under the microscope for cleanliness",
     r"should be photographed with the Canon camera (101) and the photos examined for cleanliness"),
    (r"\item Inspect the Sample Boards under the microscope according to",
     r"\item Photograph the front and back of the Sample Boards with the Canon camera (101) and inspect the photos, zoomed in on screen or in the AOI Parts Mapper (102), according to"),
    (r"\item Inspect each assembled PCB under the microscope according to",
     r"\item Inspect the front and back photos of each assembled PCB, zoomed in on screen or in the AOI Parts Mapper (102), according to"),
]:
    assert t.count(_old) == 1, _old
    t = t.replace(_old, _new)
t = t.replace("        \\label{microscope}\n", "")
assert "microscop" not in t.lower(), [l for l in t.splitlines() if "microscop" in l.lower()]

# ---- split: Section 4 = shipment checks (once per delivery), Section 5 = test of an assembled PTC (user, 2026-12-01)
import re as _re
def _cut(a, b):
    global t
    i = t.index(a); j = t.index(b, i) + len(b)
    piece = t[i:j]; t = t[:i] + t[j:]
    return piece
_s413 = t.index(r"\subsubsection{Visual Inspection of Assembled PCBs}")
_i3 = t.index(r"        \item \textbf{Visual Inspection of Sample PCBs}", _s413)
_end = t.index("\n    \\end{enumerate}\n\nAny assembled PCBs rejected", _s413)
_item3 = t[_i3:_end]
t = t[:_i3] + t[_end + 1:]
_inner = _item3[_item3.index(r"\begin{enumerate}"):].rstrip()
_inner = "\n".join(l[12:] if l.startswith(" " * 12) else l.lstrip() for l in _inner.splitlines())
_rej = _cut("Any assembled PCBs rejected from the visual inspection", "reported to the vendor.\n")
_box = _cut(r"\begin{datarec}{Photo inspection (start of the board run)}", "\\end{datarec}\n")
t = t.replace(r"""\section{Itemized QC Procedure}
\label{section:procedure}
""", r"""\section{Shipment Checks}
\label{section:procedure}

Done once for each delivery, before any board of the delivery is tested. Nothing in this section is repeated for each board: the test of each assembled PTC starts in Section~\ref{section:board_test}.
""", 1)
t = t.replace(r"The photos, the orientation check, the photo inspection and the serial scan are done for each board at the start of its board run (Section~\ref{section:order}).",
              r"The photos, the orientation check and the photo inspection of each board are the first steps of its test (Section~\ref{section:photo_inspection}).")
_new = r"""%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\newpage
\section{Testing an Assembled PTC}
\label{section:board_test}

Done for each assembled PTC, as one board run (Section~\ref{section:order}), and again for every retest (Section~\ref{section:repairs}). The delivery the board came in must already have its shipment record (Section~\ref{section:procedure}).

\subsection{Photo Inspection}
\label{section:photo_inspection}

The first step of a board run. Wear all PPE. Take the photos off the test stand, before the SoM and the heatsinks are fitted, so that no part is hidden.

""" + _inner + "\n\n" + _rej + "\n" + _box + "\n"
_k = t.index("%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%\n\\newpage\n\\subsection{QC Test Stand Preparation}")
t = t[:_k] + _new + "\n" + t[_k:].replace("%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%\n\\newpage\n", "\\newpage\n", 1)
t = t.replace(r"\item Take a high resolution photograph of the front and back of each board, and upload to the DUNE HWDB. Take the photos off the test stand, before the SoM and the heatsinks are fitted, so that no part is hidden:",
              r"\item Take a high resolution photograph of the front and back of the board with the Canon camera (101), and upload both to the DUNE HWDB:")
# intro / overview references
t = t.replace(r"\item Section~\ref{section:procedure} shows the step by step procedures required to perform the QC tests.",
              r"\item Section~\ref{section:procedure} gives the checks done once for each shipment, and Section~\ref{section:board_test} the step by step test of each assembled PTC.")
t = t.replace(r"Section numbers refer to Section~\ref{section:procedure}.", r"Section numbers refer to Sections~\ref{section:procedure} and~\ref{section:board_test}.")
t = t.replace(r"Every step in Section~\ref{section:procedure} ends", r"Every step in Sections~\ref{section:procedure} and~\ref{section:board_test} ends")
# section numbers written in the text: 4.1.3 (per board) -> 5.1, 4.2-4.8 -> 5.2-5.8
for _o, _n in [("or the per-delivery part of 4.1.3)", "or 4.1.3)"), ("orientation check (4.1.3)", "orientation check (5.1)"),
               ("2 & 4.1.3 front photo", "2 & 5.1 front photo"), ("orientation checks (4.1.3) need not", "orientation checks (5.1) need not"),
               ("at the start of the run (4.1.3)", "at the start of the run (5.1)"),
               ("with the orientation checks (4.1.3).", "with the orientation checks (5.1)."),
               (r"\subsubsection{Visual Inspection of Assembled PCBs}", r"\subsubsection{Assembled PCBs}")]:
    assert t.count(_o) == 1, _o
    t = t.replace(_o, _n)
_pat = _re.compile(r"(?<![\d.\w\-])4\.([2-8])((?:\.\d)?)(?![\d\-])")
t = "\n".join(l if l.startswith("v1.") or "datarec" in l or r"\texttt{" in l and "& Reading &" in l else _pat.sub(r"5.\1\2", l)
              for l in t.split("\n"))
assert "4.1.3 front" not in t

# ---- review of 2026-12-03 (Mike approved all 13 changes) ----------------------------------------------
# what we learned since 2026-12-01: bench supplies have no meters, WIB emulation QC firmware (PR #4),
# alert_assert.py runs on the PTC, serial format confirmed, production ODB++/BOM still missing,
# EtherCAT master may be the CX8110, no Fermilab account yet.
R = r"\textcolor{red}"
rep(r"v1.5 & 2026-12-01 & Penn PTC production & DRAFT.", r"v1.5 & 2026-12-03 & Penn PTC production & DRAFT.")
rep(r"Open items in \textcolor{red}{red}. Not approved. \\",
    r"Updated 2026-12-03: current meter for the 48\,V and 24\,V supplies, WIB emulation checks (pending the new QC firmware), alert test on the PTC, open items for the production design files, the EtherCAT master and the HWDB account. Open items in \textcolor{red}{red}. Not approved. \\")
# 1-2: neither Mean Well supply has a display -> DC current meter
rep(r"24V for QC board. The 12V for the cooling fans",
    r"24V for QC board. The supply has no display: read its voltage with the DVM (205) and its current with the DC current meter (221). The 12V for the cooling fans")
rep(r"For PTC device under test (DUT). At Penn: Mean Well RSP-750-48 (48V, 15.7A) \\",
    r"For PTC device under test (DUT). At Penn: Mean Well RSP-750-48 (48V, 15.7A). It has no display: the PTC current is read on the DC current meter (221) \\")
rep(r"""        220 & 24V DIN-rail supply for item 219 & Siemens SITOP PSU8200 (6EP3334-8SB00-0AY0, 24V 10A), fed through an Eaton FAZ-C5/1 circuit breaker \\
        \hline
""", r"""        220 & 24V DIN-rail supply for item 219 & Siemens SITOP PSU8200 (6EP3334-8SB00-0AY0, 24V 10A), fed through an Eaton FAZ-C5/1 circuit breaker \\
        \hline
        221 & DC current meter & Inline DC ammeter, or DC clamp meter with mA resolution, on the 48V line to the PTC (5.3, 5.3.2) and the 24V line to the QC board (5.2.3), because neither supply (202, 203) has a display. """ + R + r"""{Open: model to be chosen; needs to resolve 10\,mA up to 16\,A.} \\
        \hline
""")
rep(r"record the voltage and current shown on the supply's display.",
    r"record the voltage (DVM, 205, at the QC board supply input) and the current (DC current meter, 221).")
rep(r"The PTC without SoM installed should consume less than 100mA.",
    r"The PTC without SoM installed should consume less than 100mA, read on the DC current meter (221).")
rep(r"record the current a few seconds after power on \textcolor{red}{(no limit set yet)}",
    r"record the current on the DC current meter (221) a few seconds after power on \textcolor{red}{(no limit set yet)}")
# 3: fans have their own supply
rep(r"Turn on the 12V to the QC board heatsink fans (this is CH2 on the lab supply).",
    r"Turn on the 12V to the QC board heatsink fans. They have their own supply (202; at Penn the TDK-Lambda SWS150-12 on outlet \#8 of the network power switch).")
# 1 (load test): read the 12 V load current from the PTC sensor, 48 V meter only as a cross-check
rep(r"""\item \textbf{Measure current draw} The DUT should be drawing approximately 1.5A. Confirm on the 48V power supply that the current consumption has increased by 500mA (Note that the current consumption of 2A at 12V is equivalent to 500mA at 48V. There is some inefficiency in the converter -- the load side current will be measured more accurately with I2C sensors in the next section.) Record the load current.""",
    r"""\item \textbf{Measure current draw} Read the 12V load current of the converter from its PTC current sensor (0x67 for converter 0, 0x67+n for converter n; for example in the output of \texttt{ecat\_test1b.py}, Section~\ref{section:i2c_tests}) and record it. It should be about 1.5A. As a cross-check, the 48V current on the DC current meter (221) rises by roughly 0.4--0.5A (1.5A at 12V is 0.375A at 48V, plus the converter losses).""")
rep(r"Confirm the corresponding current draws are 3A, 5.5A, and 6A, and record each.",
    r"Confirm the corresponding current draws are 3A, 4.5A, and 6A, and record each.")
rep(r"\textcolor{blue}{\textbf{Acceptance criteria: $3A\pm100mA$, $5.5A\pm100mA$, $6A\pm100mA$}}.",
    r"\textcolor{blue}{\textbf{Acceptance criteria: $3A\pm100mA$, $4.5A\pm100mA$, $6A\pm100mA$}}." + "\n" + r"        " + R + r"{To confirm: v1.4 gives 5.5A at 75\% load; 4.5A is in proportion to 1.5A at 25\%.}")
# 7: turning a load off is known now
rep(R + r"{To confirm: which QC board sensor mux (0x70--0x75) belongs to which converter and whether it is reversed like these registers, and the value that turns a load off (0x0 assumed).}",
    r"Writing \texttt{0x0} to a converter's register turns its load off. With the WIB emulation QC firmware, LOAD\_EN is a second off switch for all six loads: the gate drivers are enabled by a pull-up, so the loads are on by default; \texttt{poke 0x80020034 0x100} turns all six off and \texttt{poke 0x80020034 0x0} gives them back to the pull-up. " + R + r"{To confirm: which QC board sensor mux (0x70--0x75) belongs to which converter, and whether it is reversed like these registers.}")
# 4: alert test runs on the PTC, ptc_board_tests version
rep(r"""                \item ALARM. From the QC\_DEV branch of the github repository, run the \\ 
                \verb|qc_firmware\scripts\test_scripts\qc_board_tests\alert_assert.py| script. This will go through each sensor,""",
    r"""                \item ALARM. On the PTC (logged in as root; not on the Linux machine), run \\ 
                \verb|qc_firmware/scripts/test_scripts/ptc_board_tests/alert_assert.py| from the QC\_DEV branch of the github repository (the \verb|qc_board_tests| copy is for the QC board's own sensors). It reads the IV sensors on the PTC's I2C bus 0 (see the bus table in Section~\ref{section:i2c_tests}). The QC image's root file system is read only and held in memory, so copy the script to the PTC (for example to \texttt{/tmp} with \texttt{scp}) after every boot. It will go through each sensor,""")
rep(r"\textcolor{red}{To confirm: the defaults (max VIN 0xFFF0, alerts disabled).}",
    r"\textcolor{red}{To confirm: the defaults (max VIN 0xFFF0, alerts disabled). To fix in the script: its sensor list skips 0x6c (WIB 5) and 0x6f (3.3V), so those two alerts are not tested yet; until it is fixed, record them as not tested.}")
rep(r"""        \item \textbf{EEPROM R/W Test}. From the QC\_DEV branch of the github repository, run the \\ 
        \verb|qc_firmware\scripts\test_scripts\eeprom.py| script.""",
    r"""        \item \textbf{EEPROM R/W Test}. On the PTC, run \\ 
        \verb|qc_firmware/scripts/test_scripts/ptc_board_tests/eeprom.py| from the QC\_DEV branch of the github repository.""")
# 5: script name
rep(r"\texttt{python3 ecat\_test\_1b.py [filename].txt}", r"\texttt{python3 ecat\_test1b.py [filename].txt}")
# 6: serial format confirmed
rep(r" \textcolor{red}{(Open: the serial format, e.g.\ PTC001, is not yet formally confirmed.)}",
    r" The serial format is PTC followed by three digits, for example PTC001.")
# 8: AOI design files are not the production ones yet
rep(r"It places every part from the PTC final design files (ODB++, design ptc4a\_v1j) onto those photos,",
    r"It places every part from the PTC design files (ODB++ and BOM) onto those photos,")
rep(r"and every check is kept in its database under the board serial.",
    r"and every check is kept in its database under the board serial. " + R + r"{Open: the production ODB++ and BOM have not been received. Until they are, the checks use design ptc4a\_v1j with the preproduction BOM, so parts that differ in production may be flagged or missed; load the production files and check the reference board again when they arrive.}")
rep(r"Use the board's assembly drawing (or ODB++ design) and BOM to find every polarised part.",
    r"Use the board's assembly drawing (or ODB++ design) and the production BOM to find every polarised part (" + R + r"{until the production files arrive, ptc4a\_v1j and the preproduction BOM}).")
# 11: QC firmware ID
rep(r"\item Confirm that the latest version of QC board firmware (not PTC firmware) is loaded on the SD card plugged into the QC board.",
    r"\item Confirm that the latest version of QC board firmware (not PTC firmware) is loaded on the SD card plugged into the QC board. Once the QC board is up, \texttt{peek 0x800201f4} on it reads the firmware ID: \texttt{0x5143xxxx} for the WIB emulation firmware (\texttt{0x51430003} for its first version); record it. " + R + r"{Pending: the WIB emulation firmware builds cleanly in Vivado 2022.2 (bitstream and XSA, December 2026), but its QC board boot image (BOOT.BIN) has not been made and it has not been tested on the bench; the current QC firmware has no ID register.}")
# 9: timing lock on all six emulated WIB slots
rep(r"\item Timing lock on QC board (\texttt{\textcolor{red}{NOTE:}} Only for ch0; add steps for ch1-5.)",
    r"\item Timing lock on QC board, for each emulated WIB slot n = 0--5. Select the slot with \texttt{poke 0x8002002c n} (it picks the PTC timing output n), then reset the endpoint and read its status as below. \texttt{python3 wib\_emulation.py lock all} on the QC board does all six slots and prints PASS or FAIL for each. A slot that stays at \texttt{0x0n000000} has no timing on that backplane pair. " + R + r"{The slot select (register 11) is in the QC firmware on the master branch since 4 December 2026 and in the WIB emulation firmware; with older QC firmware only slot 0 can be checked. The \texttt{wib\_emulation.py} script needs the WIB emulation firmware.}")
rep(r"""                \item To measure round trip time, run the following sequence of commands:""",
    r"""                \item Select the slot the timing returns through on the QC board (\texttt{poke 0x8002002c 0x2}, or \texttt{python3 wib\_emulation.py select 2}). Only that slot transmits back, and its priority line is low while it does. To measure round trip time, run the following sequence of commands:""")
# 10: priority encoder and WIB I2C, new checks with the WIB emulation firmware
rep(r"""                \item Front panel TX LED. The LED will temporarily illuminate when the RTT test is conducted. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.
            \end{enumerate}
    \end{enumerate}    
""", r"""                \item Front panel TX LED. The LED will temporarily illuminate when the RTT test is conducted. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.
            \end{enumerate}
        \item \textbf{Priority Encoder} (no timing master needed). """ + R + r"""{Pending the WIB emulation QC firmware.} The PTC takes the timing back from the highest slot whose priority line is low. On the QC board, turn on its priority line driver and crate address buffer with \texttt{poke 0x80020000 0x00810000}. Then pull one line low at a time and read the PTC timing status register:
\begin{verbatim}
root@qc:~# poke 0x80020030 0x00000001     # line 0 low
root@ptc:~# peek 0x80020104               # expect 0x18073e00
   line 1 (0x02): 0x18063d00    line 2 (0x04): 0x18053b00
   line 3 (0x08): 0x18043700    line 4 (0x10): 0x18032f00
   line 5 (0x20): 0x18021f00
root@qc:~# poke 0x80020030 0x00000012     # lines 1 and 4 low
root@ptc:~# peek 0x80020104               # expect 0x18032d00 (slot 4 wins)
root@qc:~# poke 0x80020030 0x00000021     # lines 0 and 5 low
root@ptc:~# peek 0x80020104               # expect 0x18021e00 (slot 5 wins)
root@qc:~# poke 0x80020030 0x00000000     # all lines released
\end{verbatim}
        The top byte (0x18) assumes the PTC is locked (RX test above). A line stuck or swapped with its neighbour shows as a wrong value. \texttt{python3 wib\_emulation.py priority 2} on the QC board runs the case where another slot wins. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL for each line and for the highest slot winning}}.
        \item \textbf{WIB I2C} """ + R + r"""{Pending the WIB emulation QC firmware.} The QC board answers as the six WIBs at I2C addresses 0x38--0x3D, with the WIB register map:
\begin{verbatim}
root@ptc:~# poke 0x80020000 0x201     # turn on the PTC's WIB I2C buffer
root@qc:~#  poke 0x80020054 0x1       # turn on the emulated WIBs
root@ptc:~# i2cdetect -y -r 2         # 38 39 3a 3b 3c 3d must appear
root@ptc:~# i2cget -y 2 0x3a 0x06     # expect 0xbe
root@ptc:~# i2cget -y 2 0x38 0x04     # {crate address bits 4-0, slot}
\end{verbatim}
        Register 4 of the WIB at 0x38+n holds the low five bits of the crate address and slot n (with crate address 0xA5: 0x28 to 0x2d for slots 0 to 5). \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.
    \end{enumerate}    
""")
rep(box("timing") + "\n", box("timing") + "\n\n" + box("wib") + "\n")
# crate address read back on the QC board
rep(r"""                \item Ensure the corresponding crate address ID is illuminated. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.""",
    r"""                \item Ensure the corresponding crate address ID is illuminated. \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.
                \item With the WIB emulation QC firmware, also read \texttt{peek 0x8002010c} on the QC board after each switch: bit 8 shows its crate address buffer is on, and the low byte is the crate address the PTC drives, which must match SWT2. """ + R + r"""{Pending the WIB emulation QC firmware.} \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.""")
# 12: EtherCAT master
rep(r"210 & Windows machine  & For running Beckhoff TwinCAT (EtherCAT software) \\",
    r"210 & Windows machine  & For running Beckhoff TwinCAT (EtherCAT software). " + R + r"{Open: the Beckhoff CX8110 (219) may be the TwinCAT master instead; to decide, with its IP / AMS Net ID, port and TwinCAT project.} \\")
rep(r"11 & 5.5.3 microcontroller and EtherCAT (moved to the end, since it is done from the Windows machine).\\",
    r"11 & 5.5.3 microcontroller and EtherCAT (moved to the end, since it is done from the Windows machine or the CX8110).\\")
rep(r"These steps are done from the Windows machine, so they are done last in the board run (Section~\ref{section:order}).",
    r"These steps are done from the Windows machine, so they are done last in the board run (Section~\ref{section:order}). " + R + r"{Open: if the Beckhoff CX8110 (219) becomes the EtherCAT master, these steps and the ESI file location change; the newer TwinCAT project, the CX8110's IP / AMS Net ID and the port it uses are still to be given.}")
# 13: no Fermilab account yet
rep(r"Follow the printed instructions to log in with your Fermilab Services account.",
    r"Follow the printed instructions to log in with your Fermilab Services account. " + R + r"{Open: nobody at Penn has a Fermilab Services account yet. Until one is set up the suite cannot upload; keep every record and the photos and upload them later (Section~\ref{section:dut_setup}).}")

# ---- update of 2026-12-07: upstream changes since 2026-12-04 and our recent work ----------------------
# upstream anikolica/PTC-firmware master 898ff79 (David, 2026-12-04): PTC firmware reads the crate address
# DIP switches into RO reg 3 [31:24] (0x8002010c), WIB_PE_SEL now driven, Vivado project script; QC firmware
# gets the slot select (reg 11) and BP_IO override (reg 12). qc_soft 129147b: board_qc I2C buses for the Yocto
# image (temperature 5, EEPROM 6). ddrobner/meta-ptc: QC image ptc-image-qc (read-only root in image.ub,
# scripts without .py, read_dip_switches). Our side: WIB emulation firmware builds in Vivado 2022.2.
rep(r"v1.5 & 2026-12-03 & Penn PTC production & DRAFT.", r"v1.5 & 2026-12-07 & Penn PTC production & DRAFT.")
rep(r"the EtherCAT master and the HWDB account. Open items in",
    r"the EtherCAT master and the HWDB account. Updated 2026-12-07: PTC QC image (Yocto) on the SD card with its commands and I2C bus numbers, crate address read by the PTC, AOI inspection result, label printers. Open items in")
# PTC SD card: David's Yocto QC image
rep(r"""                \item There will be a standard reference image for the firmware. The image consists of 4 files, explained below.
                \item Ensure that the networking-stack package is enabled for later ethernet testing
                \item Format the SD card by using \texttt{sudo gparted} to create two partitions on an SDHC micro-SD card: a 256MB FAT32 partition named BOOT, and the remainder of the disk should be an EXT4 partition called ROOT.
                \item Copy the following files to the BOOT partition: BOOT.bin, image.ub, boot.scr. These files load the FPGA image, and start the initial Linux boos.
                \item Copy the file rootfs.tar.gz to the ROOT partition. Then \texttt{gunzip} and \texttt{tar -xvf} the file to uncompress the entire contents. This is the root filesystem.""",
    r"""                \item Use the PTC QC image (Yocto image \texttt{ptc-image-qc}, from the meta-ptc layer). It holds the PTC firmware, Linux, the test client used by the automated suite, \texttt{peek}/\texttt{poke}, \texttt{i2c-tools} and the PTC commands \texttt{power\_on\_wib}, \texttt{setup\_timing}, \texttt{ecat\_test1b}, \texttt{start\_i2c} and \texttt{read\_dip\_switches}. The automated tests expect this image: its I2C bus numbers differ from the older PetaLinux image (Section~\ref{section:i2c_tests}).
                \item Format an SDHC micro-SD card with a FAT32 partition named BOOT (\texttt{sudo gparted}) and copy to it: BOOT.bin, image.ub and boot\_sd.scr. image.ub holds the kernel and the whole root file system, which is read only and kept in memory, so nothing written on the PTC survives a reboot and no ROOT partition is needed. \textcolor{red}{To confirm with D. Drobner: the exact SD card layout and where the released image files are kept; record the image version used.}
                \item At power on the PTC shows a boot menu for 10 seconds; the default (network boot) falls back to the SD card when no boot server answers, so the first boot takes a little longer.""")
rep(r"\texttt{python3 power\_on\_wib.py 0 on} for the first DC-DC converter.",
    r"\texttt{power\_on\_wib 0 on} for the first DC-DC converter (on the older PetaLinux image: \texttt{python3 power\_on\_wib.py 0 on}).")
rep(r"in the output of \texttt{ecat\_test1b.py},", r"in the output of \texttt{ecat\_test1b},")
rep(r"\texttt{python3 power\_on\_wib.py [x] on} where the command is repeated 6 times with [x] being 0--5.",
    r"\texttt{power\_on\_wib [x] on} where the command is repeated 6 times with [x] being 0--5.")
rep(r"\texttt{python3 ecat\_test1b.py [filename].txt} where filename is the logfile;",
    r"\texttt{ecat\_test1b [filename].txt} where filename is the logfile (write it to \texttt{/tmp} and copy it off the PTC, as the file system is in memory);")
rep(r"root@ptc:~# python3 setup_timing.py", r"root@ptc:~# setup_timing")
# I2C bus table for the QC image
rep(r"""                \item A sample output is shown in Figure~\ref{i2c_output}.""",
    r"""                \item I2C buses on the PTC with the QC image: bus 0 = PTC IV sensors 0x67--0x6f behind the I2C switch at 0x70 (\texttt{start\_i2c} takes the switches out of reset and selects it); bus 2 = WIB bus (0x38--0x3D on the backplane); bus 5 = temperature sensors 0x48--0x4B; bus 6 = EEPROM 0x50. The older PetaLinux image had the temperature sensors and the EEPROM on bus 0, so scripts written for it read the wrong bus. \textcolor{red}{To confirm: \texttt{ecat\_test1b} on the QC image still reads the temperatures on bus 0.}
                \item A sample output is shown in Figure~\ref{i2c_output}.""")
# EEPROM: bus 6 on the QC image
rep(r"""        \item \textbf{EEPROM R/W Test}. On the PTC, run \\ 
        \verb|qc_firmware/scripts/test_scripts/ptc_board_tests/eeprom.py| from the QC\_DEV branch of the github repository.""",
    r"""        \item \textbf{EEPROM R/W Test}. The automated suite reads the EEPROM (Section~\ref{section:automated_test}). To read it by hand on the PTC with the QC image: \texttt{i2cget -y 6 0x50 0xfa i 6} (bus 6; the older \verb|ptc_board_tests/eeprom.py| script reads bus 0 and only works on the older PetaLinux image).""")
# crate address read by the PTC itself (upstream PTC firmware, reg 3 [31:24])
rep(r"""                \item With the WIB emulation QC firmware, also read \texttt{peek 0x8002010c} on the QC board after each switch:""",
    r"""                \item On the PTC, run \texttt{read\_dip\_switches} after each switch. It prints the 8 switches, switch 1 first, as 1 (ON) or 0 (OFF): with only switch n+1 ON, character n+1 is 1 and the rest are 0. It reads the PTC register \texttt{0x8002010c} bits 31--24 (inverted). \textcolor{red}{To confirm: the PTC firmware in the QC image has this register (added to the PTC firmware on the master branch on 4 December 2026).} \textcolor{blue}{\textbf{Acceptance criteria: PASS/FAIL}}.
                \item With the WIB emulation QC firmware, also read \texttt{peek 0x8002010c} on the QC board after each switch:""")
# priority encoder: PTC firmware change to WIB_PE_SEL
rep(r"""        The top byte (0x18) assumes the PTC is locked (RX test above).""",
    r"""        The top byte (0x18) assumes the PTC is locked (RX test above). \textcolor{red}{To confirm: the PTC firmware on the master branch (4 December 2026) now drives WIB\_PE\_SEL from register 1 bit 3 instead of leaving it floating; check which value of that bit lets the PTC's priority encoder (not the SoC) pick the timing return before running this step.}""")
# test stand PC runs the inspection and label software too
rep(r"206 & Linux machine  &  For test scripts, timing server, HWDB \\",
    r"206 & Linux machine  &  For test scripts, timing server, HWDB, and the AOI Parts Mapper and label designer (item 102, 104; today on the lab server, to be installed on this machine as well). The Canon camera (101), code scanner (103) and label printers (104) connect to it \\")
# Fermilab accounts: one per tester
rep(r"Open: nobody at Penn has a Fermilab Services account yet. Until one is set up the suite cannot upload;",
    r"Open: the project has HWDB access, but each tester needs a Fermilab Services account to log in, and the Penn testers do not have one yet. Until they do, the suite cannot upload;")
# serial labels: which printer and template
rep(r"and keep a log of the serials printed. The serial format is PTC followed by three digits, for example PTC001.",
    r"and keep a log of the serials printed. The serial format is PTC followed by three digits, for example PTC001. Print them from the label designer (item 104): the 10\,mm serial template on the QL-810W, or the serial template on the PT-D600 (TZe tape, printed as a chain). Scan the first label of each batch with the code scanner (103) before sticking them on; the small rectangular code on 6\,mm tape is read by the scanner but not by most phones.")
# AOI: inspection result per board
rep(r"The orientation check helps the photo inspection below; it does not replace it.",
    r"The orientation check helps the photo inspection below; it does not replace it. With the AOI Parts Mapper, run an inspection of the board (its serial and both photos): the result is PASS, FAIL or NEEDS A LOOK. Answer every flagged part until it is PASS or FAIL, and keep its report. Parts hidden under tape or a label are answered \emph{covered}: they are not a fault, but the part is still checked on the other boards. LEDs stay in the orientation check like every other polarised part.")

open(dst, "w").write(t)
print("ok", dst, len(t))
