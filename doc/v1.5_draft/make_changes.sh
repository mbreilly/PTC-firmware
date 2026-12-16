#!/bin/bash
# marked-up v1.5 vs v1.4 PDF
set -e
cd "$(dirname "$0")"
latexdiff --graphics-markup=both --math-markup=whole PTC_QC_Procedures_v1.4.tex PTC_QC_Procedures_v1.5_draft.tex > PTC_QC_Procedures_v1.5_changes.tex
python3 fix_diff_tables.py PTC_QC_Procedures_v1.5_changes.tex
python3 - <<'PY'
p='PTC_QC_Procedures_v1.5_changes.tex'; s=open(p).read()
leg=open('legend.tex').read()
i=s.index(r'\tableofcontents'); s=s[:i]+leg+s[i:]
open(p,'w').write(s)
PY
for i in 1 2 3; do nice pdflatex -interaction=nonstopmode PTC_QC_Procedures_v1.5_changes.tex > /dev/null || true; done
ls -la PTC_QC_Procedures_v1.5_changes.pdf
grep -n "LaTeX Error\|Undefined control\|undefined reference\|Emergency stop" PTC_QC_Procedures_v1.5_changes.log | head -20 || true
