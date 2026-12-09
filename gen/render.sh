#!/bin/zsh
# render.sh <name> [zoom]  -- build one sheet, export, and rasterise
set -e
CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PY="$(cd "$(dirname "$0")/.." && pwd)/build/venv/bin/python"
D="$(cd "$(dirname "$0")" && pwd)"
N="$1"; Z="${2:-1.7}"
$PY "$D/_test_one.py" "$N" >/dev/null
$CLI sch export pdf -o /tmp/8051v2/$N.pdf /tmp/8051v2/$N.kicad_sch 2>&1 | grep -v -i fontconfig | tail -1
$PY - "$N" "$Z" <<'PYEOF'
import sys, pymupdf
n, z = sys.argv[1], float(sys.argv[2])
d = pymupdf.open('/tmp/8051v2/%s.pdf' % n)
d[0].get_pixmap(matrix=pymupdf.Matrix(z, z)).save('/tmp/8051v2/%s.png' % n)
print('/tmp/8051v2/%s.png' % n)
PYEOF
