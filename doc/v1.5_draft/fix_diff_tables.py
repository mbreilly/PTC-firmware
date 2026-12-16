"""Remove latexdiff's empty begin/end markers inside tables (they break \\hline), keep the coloured text."""
import re, sys
p = sys.argv[1]; s = open(p).read()
pre, body = s.split(r"\begin{document}", 1)
env = re.compile(r"\\begin\{(tabularx|tabular|longtable)\}.*?\\end\{\1\}", re.S)
mark = re.compile(r"\\DIF(add|del)(begin|end)(FL)?(?![a-zA-Z])\s*")
n = [0]
aux = re.compile(r"(?:\\textbf\{)?\\DIFdel\{[^{}]*\}\}?[ \t]*%DIFAUXCMD")
def clean(m):
    t, k = mark.subn("", m.group(0)); n[0] += k
    t, k = aux.subn("", t); n[0] += k
    return t
body = env.sub(clean, body)
open(p, "w").write(pre + r"\begin{document}" + body)
print("markers removed in tables:", n[0])
