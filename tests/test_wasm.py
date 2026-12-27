"""Does the engine in the browser play exactly like the one on this PC? Compares whole matches bit by bit.   python tests/test_wasm.py"""
import base64, os, subprocess
from browser import Browser
from eng import *
L.e_golden.restype = C.c_ulonglong; L.e_golden.argtypes = [C.c_int, C.c_ulonglong]; L.e_rules.restype = C.c_ulonglong
wasm = base64.b64encode(open(os.path.join(ROOT, "web", "engine.wasm"), "rb").read()).decode()
JS = """(async () => { const b = Uint8Array.from(atob("%s"), c => c.charCodeAt(0)); const e = (await WebAssembly.instantiate(b, {})).instance.exports; e.init();
 const out = [e.rules().toString(16)]; for (let s = 0; s < 8; s++) for (let k = 0; k < 6; k++) { e.golden(0, s, 5000 + k); out.push((BigInt(e.hash_hi(0) >>> 0) << 32n | BigInt(e.hash_lo(0) >>> 0)).toString()); }
 window.result = out.join(" "); })().catch(x => { window.result = "error " + x; }); 0""" % wasm
with Browser(400, 300) as b:
    b.goto("about:blank"); b.eval(JS); b.wait("window.result !== undefined"); r = b.eval("window.result").split()
here = [f"{L.e_rules():x}"] + [str(L.e_golden(s, 5000 + k)) for s in range(8) for k in range(6)]
same = sum(a == c for a, c in zip(r, here)); print(f"rules {r[0]} in the browser, {here[0]} here; {same} of {len(here)} equal"); raise SystemExit(r != here)
