"""Extract the page's JS (payload stubbed) so `node --check` can parse it."""
import io
import re
import subprocess
import sys

f = sys.argv[1] if len(sys.argv) > 1 else "corpus.html"
h = io.open(f, encoding="utf-8").read()
i, j = h.index("<script>"), h.rindex("</script>")
js = re.sub(r'const B64 = ".*?";', 'const B64="";', h[i + 8:j], count=1, flags=re.S)

STUB = (
    "const el={addEventListener(){},setAttribute(){},remove(){},"
    "classList:{contains:()=>false,add(){},remove(){},toggle(){}},style:{},"
    "querySelectorAll:()=>[],querySelector:()=>null,scrollIntoView(){}};"
    "const document={getElementById:()=>el,addEventListener:()=>{},"
    "querySelectorAll:()=>[],querySelector:()=>null,"
    "documentElement:{getAttribute:()=>null,setAttribute(){}}};"
    "const matchMedia=()=>({matches:false});const atob=()=>'';"
    "const Blob=function(){};const Response=function(){};"
    "const DecompressionStream=undefined;const performance={now:()=>0};"
)
io.open("_check.js", "w", encoding="utf-8").write(STUB + js.replace("boot();", ""))
r = subprocess.run(["node", "--check", "_check.js"], capture_output=True, text=True)
print("JS OK" if r.returncode == 0 else "JS ERROR\n" + r.stdout + r.stderr)
print("U+FFFD in page:", h.count("�"), "| size", round(len(h.encode()) / 1e6, 2), "MB")
sys.exit(r.returncode)
