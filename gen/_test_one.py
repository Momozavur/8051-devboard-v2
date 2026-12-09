import sys, os
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import ksch, importlib
from common import ROOT_DIR
mod = importlib.import_module("sheet_"+sys.argv[1])
lib = ksch.Lib()
sh = mod.build(lib)
p = os.path.join("/tmp/8051v2", sys.argv[1]+".kicad_sch")
os.makedirs("/tmp/8051v2", exist_ok=True)
sh.write(p); print("wrote", p)
