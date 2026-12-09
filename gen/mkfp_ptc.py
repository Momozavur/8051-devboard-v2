"""Generate the project-specific PPTC fuse footprint + VRML model.

Littelfuse 60R110XU, dimensions from the 60R series datasheet
(www.farnell.com/datasheets/578265.pdf, rev. Jan 2010, page 4):

    A  body width          13.0 mm max
    B  overall height      18.2 mm max
    C  lead spacing         5.1 mm typ
    D  lead length          7.6 mm min
    E  body thickness       3.1 mm max
       lead diameter        0.81 mm max

Body height is therefore B - D ~= 10.6 mm; modelled at 10.0 mm.
KiCad has no 13 mm disc on a 5 mm pitch, hence this footprint.
"""
import os, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
NAME = "PTC_Radial_D13.0mm_W3.1mm_P5.08mm"

P     = 5.08    # lead pitch (datasheet 5.1 typ, snapped to the 0.1in grid)
BW    = 13.0    # body width  (A max)
BT    = 3.1     # body thickness (E max)
BH    = 10.0    # body height (B max - D min)
LEAD  = 0.81    # lead diameter
DRILL = 1.1     # lead 0.81 + 0.3 clearance, rounded to a stock drill
PAD   = 1.9     # annular ring >= 0.4 mm all round

CX    = P / 2.0                       # body centre, X
X0, X1 = CX - BW / 2.0, CX + BW / 2.0  # fab outline, X
Y0, Y1 = -BT / 2.0, BT / 2.0           # fab outline, Y
SILK  = 0.11                           # silk offset outside fab
CRTYD = 0.25                           # courtyard offset outside fab


def u(tag):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "8051v2/fp/%s/%s" % (NAME, tag)))


def rect(layer, width, x0, y0, x1, y1, tag):
    pts = [(x0, y0, x0, y1), (x0, y0, x1, y0),
           (x0, y1, x1, y1), (x1, y0, x1, y1)]
    out = []
    for i, (ax, ay, bx, by) in enumerate(pts):
        out.append(
            '\t(fp_line\n\t\t(start %.4g %.4g)\n\t\t(end %.4g %.4g)\n'
            '\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n'
            '\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)'
            % (ax, ay, bx, by, width, layer, u("%s%d" % (tag, i))))
    return "\n".join(out)


def prop(name, value, x, y, layer, hide=False, size=1.0):
    h = "\n\t\t(hide yes)" if hide else ""
    return ('\t(property "%s" "%s"\n\t\t(at %.4g %.4g 0)\n\t\t(layer "%s")%s\n'
            '\t\t(uuid "%s")\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n'
            '\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)'
            % (name, value, x, y, layer, h, u("prop" + name), size, size))


fp = """(footprint "{name}"
\t(version 20260206)
\t(generator "8051_DevBoard_V2/gen/mkfp_ptc.py")
\t(generator_version "10.0")
\t(layer "F.Cu")
\t(descr "Radial leaded PPTC resettable fuse, body {bw}mm wide x {bt}mm thick, lead pitch {p}mm (Littelfuse 60R110XU)")
\t(tags "PPTC polyfuse resettable fuse radial THT")
{props}
\t(attr through_hole)
\t(duplicate_pad_numbers_are_jumpers no)
{silk}
{crtyd}
{fab}
\t(fp_text user "${{REFERENCE}}"
\t\t(at {cx:.4g} 0 0)
\t\t(layer "F.Fab")
\t\t(uuid "{utext}")
\t\t(effects
\t\t\t(font
\t\t\t\t(size 1 1)
\t\t\t\t(thickness 0.15)
\t\t\t)
\t\t)
\t)
\t(pad "1" thru_hole circle
\t\t(at 0 0)
\t\t(size {pad} {pad})
\t\t(drill {drill})
\t\t(layers "*.Cu" "*.Mask")
\t\t(remove_unused_layers no)
\t\t(uuid "{upad1}")
\t)
\t(pad "2" thru_hole circle
\t\t(at {p} 0)
\t\t(size {pad} {pad})
\t\t(drill {drill})
\t\t(layers "*.Cu" "*.Mask")
\t\t(remove_unused_layers no)
\t\t(uuid "{upad2}")
\t)
\t(embedded_fonts no)
\t(model "${{KIPRJMOD}}/libs/8051_DevBoard_V2.3dshapes/{name}.wrl"
\t\t(offset
\t\t\t(xyz 0 0 0)
\t\t)
\t\t(scale
\t\t\t(xyz 1 1 1)
\t\t)
\t\t(rotate
\t\t\t(xyz 0 0 0)
\t\t)
\t)
)
""".format(
    name=NAME, bw=BW, bt=BT, p=P, cx=CX, pad=PAD, drill=DRILL,
    props="\n".join([
        prop("Reference", "REF**", CX, Y1 + SILK + 1.2, "F.SilkS"),
        prop("Value", NAME, CX, Y0 - SILK - 1.2, "F.Fab"),
        prop("Datasheet", "https://www.farnell.com/datasheets/578265.pdf",
             0, 0, "F.Fab", hide=True, size=1.27),
        prop("Description", "Radial leaded PPTC resettable fuse",
             0, 0, "F.Fab", hide=True, size=1.27),
    ]),
    silk=rect("F.SilkS", "0.12", X0 - SILK, Y0 - SILK, X1 + SILK, Y1 + SILK, "s"),
    crtyd=rect("F.CrtYd", "0.05", X0 - CRTYD, Y0 - CRTYD, X1 + CRTYD, Y1 + CRTYD, "c"),
    fab=rect("F.Fab", "0.1", X0, Y0, X1, Y1, "f"),
    utext=u("reftext"), upad1=u("pad1"), upad2=u("pad2"))

fp_path = os.path.join(PROJ, "libs", "8051_DevBoard_V2.pretty", NAME + ".kicad_mod")
open(fp_path, "w").write(fp)

# ---------------------------------------------------------------- 3D model
# KiCad VRML models are authored in 0.1 inch units (1 unit = 2.54 mm) with
# Z up, so every millimetre figure below is divided by 2.54.
MM = 1.0 / 2.54
BASE = 3.0        # body sits this far above the board
LEAD_BOT = -1.8   # lead protrudes below the board


def v(x):
    return x * MM


wrl = """#VRML V2.0 utf8
# {name}
# Littelfuse 60R110XU radial leaded PPTC resettable fuse.
# Authored by 8051_DevBoard_V2/gen/mkfp_ptc.py. Units: 0.1 inch, Z up.

Transform {{
  translation {bx:.5f} 0 {bz:.5f}
  rotation 1 0 0 1.5707963
  children [
    Shape {{
      appearance Appearance {{ material Material {{
        diffuseColor 0.09 0.32 0.45
        specularColor 0.2 0.2 0.2
        ambientIntensity 0.3
        shininess 0.25
      }} }}
      geometry Box {{ size {bw:.5f} {bh:.5f} {bt:.5f} }}
    }}
  ]
}}
""".format(name=NAME, bx=v(CX), bz=v(BASE + BH / 2.0),
           bw=v(BW), bh=v(BH), bt=v(BT))

for i, lx in enumerate((0.0, P)):
    wrl += """
Transform {{
  translation {x:.5f} 0 {z:.5f}
  rotation 1 0 0 1.5707963
  children [
    Shape {{
      appearance Appearance {{ material Material {{
        diffuseColor 0.78 0.78 0.80
        specularColor 0.6 0.6 0.6
        ambientIntensity 0.3
        shininess 0.6
      }} }}
      geometry Cylinder {{ radius {r:.5f} height {h:.5f} }}
    }}
  ]
}}
""".format(x=v(lx), z=v((BASE + LEAD_BOT) / 2.0),
           r=v(LEAD / 2.0), h=v(BASE - LEAD_BOT))

wrl_path = os.path.join(PROJ, "libs", "8051_DevBoard_V2.3dshapes", NAME + ".wrl")
open(wrl_path, "w").write(wrl)

print("wrote", fp_path)
print("wrote", wrl_path)
print("body %.2f x %.2f mm, pitch %.2f, pads %.2f drill %.2f"
      % (BW, BT, P, PAD, DRILL))
print("courtyard %.3f .. %.3f  x  %.3f .. %.3f"
      % (X0 - CRTYD, X1 + CRTYD, Y0 - CRTYD, Y1 + CRTYD))
