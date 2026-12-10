"""Shared helpers and the part table for the 8051 Dev Board V2 schematic."""

import os
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ksch                                   # noqa: E402
from sexp import Sym                          # noqa: E402

PROJECT = "8051_DevBoard_V2"
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REV = "B"
COMPANY = ""
DATE = "2026-12-08"

# ---------------------------------------------------------------- colours
# Soft fills for the subcircuit boxes, matched to a light schematic sheet.
BOX = {
    "power":   ((200, 120, 40, 1.0),  (255, 236, 214, 0.35)),
    "usb":     ((60, 130, 190, 1.0),  (219, 236, 250, 0.35)),
    "mcu":     ((90, 90, 90, 1.0),    (236, 236, 236, 0.35)),
    "clock":   ((150, 80, 170, 1.0),  (243, 228, 248, 0.35)),
    "reset":   ((190, 60, 60, 1.0),   (255, 224, 224, 0.35)),
    "display": ((40, 150, 110, 1.0),  (219, 245, 234, 0.35)),
    "io":      ((190, 140, 40, 1.0),  (253, 243, 214, 0.35)),
    "analog":  ((120, 90, 170, 1.0),  (234, 228, 250, 0.35)),
    "keypad":  ((40, 140, 160, 1.0),  (216, 242, 247, 0.35)),
}

GREY = (110, 110, 110, 1.0)

# ------------------------------------------------------------- part table
# Everything here was confirmed on a live DigiKey product page on 2026-12-07.
# Fields land in the schematic so the BOM exports with real part numbers.
P = {}


DK_SEARCH = "https://www.digikey.com/en/products/result?keywords="


def dk_url(term):
    """A DigiKey order link. A keyword search resolves straight to the product
    page for a real DigiKey or manufacturer part number, and unlike a
    /products/detail/ URL it needs no hard-coded DigiKey product id."""
    return DK_SEARCH + quote(str(term).strip(), safe="")


def part(key, mpn, mfr, dkpn, desc="", ds="", order=None, lcsc=""):
    # Order by DigiKey part number when we have a real one, else by MPN.
    term = order or (dkpn if dkpn and " " not in dkpn else mpn)
    P[key] = {"MPN": mpn, "Manufacturer": mfr, "DigiKey": dkpn,
              "PartDesc": desc, "Datasheet": ds, "Order": dk_url(term)}
    # An LCSC code means JLCPCB can fit the part, surface-mount or through-
    # hole; each one is checked against a live stock listing and against their
    # own land drawing (gen/jlcfit.py) - see docs/BOM_NOTES.md.  A part with
    # no code is hand-fitted and is ordered from DigiKey.
    if lcsc:
        P[key]["LCSC"] = lcsc
    return P[key]


part("MCU", "AT89S52-24PU", "Microchip", "AT89S52-24PU-ND",
     "8051 MCU, 8K ISP Flash, 24MHz, PDIP-40",
     "https://ww1.microchip.com/downloads/en/DeviceDoc/doc1919.pdf")
part("SOCKET40", "110-99-640-41-001000", "Mill-Max", "ED3740-ND",
     "Machined DIP-40 socket, 0.600in rows",
     "https://www.digikey.com/en/products/detail/mill-max-manufacturing-corp/110-99-640-41-001000/102877",
     lcsc="C2332")
# LCSC carries no 11.0592 MHz part from ECS, Abracon or CTS in any usable
# quantity (all under ten pieces), so the baud-rate crystal is the one brand
# that is actually stocked deep.  ECS-110.5-20-5PX-TR is the DigiKey-side
# equivalent: same HC-49/US-SMD land, same 20 pF load.
part("XTAL11M", "X49SM110592MSD2SC", "YXC", "",
     "11.0592 MHz, HC-49S-SMD, CL=20pF, +/-20ppm - DigiKey alt ECS-110.5-20-5PX-TR XC1248CT-ND",
     "https://www.yxc-crystal.com/upload/file/X49SM.pdf",
     order="XC1248CT-ND", lcsc="C2245")
part("C33P", "CC0805JRNPO9BN330", "Yageo", "",
     "33pF 50V C0G 0805 - crystal load, matched to a CL=20pF crystal - DigiKey alt CC0805FRNPO9BN330 311-4175-1-ND",
     "https://www.yageo.com/upload/media/product/products/datasheet/mlcc/UPY-GPHC_X7R_6.3V-to-50V_19.pdf",
     order="311-4175-1-ND", lcsc="C107115")
part("BRIDGE", "ATMEGA32U4-AU", "Microchip", "ATMEGA32U4-AU-ND",
     "USB AVR, 32K Flash, TQFP-44 - onboard ISP programmer + USB CDC console",
     "https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7766-8-bit-AVR-ATmega16U4-32U4_Datasheet.pdf",
     lcsc="C44854")
part("USBC", "USB4105-GF-A", "GCT", "2073-USB4105-GF-ACT-ND",
     "USB Type-C receptacle, USB2.0, SMT + THT shield legs - LCSC fits SHOU HAN TYPE-C 16PIN 2MD(073), same recommended land",
     "https://gct.co/files/specs/usb4105-spec.pdf",
     lcsc="C2765186")
part("JACK", "PJ-002AH", "Same Sky", "CP-002AH-ND",
     "Barrel jack 2.1x5.5mm, 5A, THT right angle",
     "https://www.cuidevices.com/product/resource/pj-002ah.pdf")
part("REG5", "R-78E5.0-1.0", "RECOM", "945-2201-ND",
     "5V 1A switching regulator module, SIP-3, Vin 8-28V",
     "https://recom-power.com/pdf/Innoline/R-78E-1.0.pdf")
part("PFET", "DMP3098L-7", "Diodes Inc", "DMP3098LDICT-ND",
     "P-MOSFET -30V -3.8A, SOT-23, reverse-polarity protection",
     "https://www.diodes.com/datasheet/download/DMP3098L.pdf",
     lcsc="C150492")
part("LCD", "NHD-0216K1Z-FSW-FBW-L", "Newhaven", "NHD-0216K1Z-FSW-FBW-L-ND",
     "16x2 character LCD, HD44780-compatible, 5V, FSTN white backlight",
     "https://newhavendisplay.com/content/specs/NHD-0216K1Z-FSW-FBW-L.pdf")
part("SEG4", "CA56-12GWA", "Kingbright", "754-CA56-12GWA-ND",
     "4-digit 0.56in COMMON-ANODE 7-segment, 12-pin THT",
     "https://www.kingbrightusa.com/images/catalog/SPEC/CA56-12GWA.pdf")
part("SEGDRV", "TBD62083AFWG,EL", "Toshiba", "TBD62083AFWGELCT-ND",
     "8-ch DMOS sink driver, SOIC-18 300mil (ULN2803A pinout, lower Vdrop)",
     "https://toshiba.semicon-storage.com/info/docget.jsp?did=29893",
     lcsc="C165895")
part("PNP", "BC807-40,215", "Nexperia", "1727-2917-1-ND",
     "PNP 45V 500mA, SOT-23 - digit driver / reset inverter - LCSC fits Changjiang SS8550 25V 1.5A (JLCPCB Basic)",
     "https://assets.nexperia.com/documents/data-sheet/BC807_BC807W_BC327.pdf",
     lcsc="C8542")
part("NPN", "BC817-40,215", "Nexperia", "1727-2919-1-ND",
     "NPN 45V 500mA, SOT-23 - buzzer driver - LCSC fits Changjiang SS8050 25V 1.5A (JLCPCB Basic)",
     "https://assets.nexperia.com/documents/data-sheet/BC817_BC817W_BC337.pdf",
     lcsc="C2150")
part("ADC", "MCP3208-CI/SL", "Microchip", "MCP3208-CI/SL-ND",
     "12-bit 8-ch SPI ADC, SOIC-16, 2.7-5.5V",
     "https://ww1.microchip.com/downloads/en/DeviceDoc/21298e.pdf",
     lcsc="C16939")
# Both adjusters on the board are the same sealed square trimmer: the LCD
# contrast (RV1) and the ADC demo input (RV2).  A 9 mm panel knob used to sit
# at RV2, but one part number, one footprint and one screwdriver for both is
# worth more than the knob - and a 25-turn trimmer is far easier to park on a
# precise voltage when the point of the exercise is reading a precise count.
part("TRIM10K", "3296W-1-103LF", "Bourns", "3296W-103LF-ND",
     "10k cermet trimmer, 25-turn, 3/8in square vertical, THT",
     "https://www.bourns.com/docs/Product-Datasheets/3296.pdf",
     lcsc="C118954")
part("TACT", "TL1105F160Q", "E-Switch", "EG1827-ND",
     "6x6mm tactile switch, THT, 160gf",
     "https://configured-product-images.s3.amazonaws.com/Datasheets/TL1105.pdf")
part("DIP8", "208-8", "CTS", "CT2088-ND",
     "8-position DIP switch, THT, 0.1in",
     "https://www.ctscorp.com/Files/DataSheets/Switches/DIP-Switches/CTS-Switches-DIP-208-Series-Datasheet.pdf")
part("BUZZ", "PS1240P02BT", "TDK", "445-2525-1-ND",
     "Piezo transducer, EXTERNALLY DRIVEN (needs a square wave), 4kHz, THT",
     "https://product.tdk.com/en/search/sw_piezo/sw_piezo/piezo-buzzer/info?part_no=PS1240P02BT")
part("LEDR", "WP7113ID", "Kingbright", "754-1264-ND", "5mm red LED, diffused",
     "https://www.kingbrightusa.com/images/catalog/SPEC/WP7113ID.pdf",
     lcsc="C6926004")
part("LEDG", "WP7113GD", "Kingbright", "754-1263-ND", "5mm green LED, diffused",
     "https://www.kingbrightusa.com/images/catalog/SPEC/WP7113GD.pdf",
     lcsc="C7117617")

# JLCPCB does not supply 0.1 in headers for assembly.  Their order page
# reported zero stock for three different makers' codes in a row - hanxia
# C32713268 (1x02), BOOMELE C49257 (1x03), SHOU HAN C54876673 (1x08), then
# the replacements picked for those same sizes - while the parts API showed
# tens of thousands of each, because that figure is LCSC's shelf and not
# JLCPCB's assembly stock.  Three rejections across three manufacturers is
# the part category, not the part, so the headers are bought from DigiKey as
# breakaway strips and fitted by hand.  The table below is kept as the
# record of what was checked and as a fallback: set HDR_ON_JLC to True to
# put them back into the JLCPCB through-hole package, and re-run
# gen/thtfix.py, gen/paritypatch.py and gen/fab.sh.
HDR_ON_JLC = False

# JLCPCB sells 0.1 in headers cut to length, so the breakaway strips
# (HDR1X40 / HDR2X20 / HDR1X3 / ISPHDR) take their order code from the
# footprint rather than from the part: one part entry covers every size.
# Each is a plain square-pin header on the same land as ours, checked with
# gen/jlcfit.py against JLCPCB's own drawing.  JLCPCB's order page showed
# zero assembly stock for the first picks of 1x02, 1x03 and 1x08 (hanxia
# C32713268, BOOMELE C49257, SHOU HAN C54876673) although their parts API
# reported tens of thousands - that figure is LCSC's shelf, not JLCPCB's -
# so those three are now other makers' parts, and ORDER.txt carries a ranked
# fallback for every size.
HDR_LCSC = {
    "PinHeader_1x02_P2.54mm_Vertical": "C27985187",
    "PinHeader_1x03_P2.54mm_Vertical": "C27985188",
    "PinHeader_1x04_P2.54mm_Vertical": "C32713270",
    "PinHeader_1x06_P2.54mm_Vertical": "C32713272",
    "PinHeader_1x08_P2.54mm_Vertical": "C32713274",
    "PinHeader_2x02_P2.54mm_Vertical": "C66690",
    "PinHeader_2x03_P2.54mm_Vertical": "C65114",
    "PinHeader_2x04_P2.54mm_Vertical": "C225519",
    "PinHeader_2x07_P2.54mm_Vertical": "C71397",
    "PinHeader_2x08_P2.54mm_Vertical": "C68234",
    "PinHeader_2x10_P2.54mm_Vertical": "C5383109",
    "PinHeader_2x16_P2.54mm_Vertical": "C25503139",
}

FP = {
    # Rev B is SMD by default.  res() and cap() with no explicit footprint
    # therefore place 0805 parts, which is what every discrete on the board
    # uses unless it is carrying real current or has to be grabbed by hand.
    "R": "Resistor_SMD:R_0805_2012Metric",
    "C": "Capacitor_SMD:C_0805_2012Metric",
    # Electrolytics stay through-hole: they are the parts most likely to be
    # swapped for a different value on the bench, and a radial can.
    # 25YXJ100M5X11 is a 5 x 11 mm can on 2.0 mm leads, so it gets the
    # 5 mm land, not the 6.3 mm one it used to sit on.
    "CP": "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm",
    "LED": "LED_THT:LED_D5.0mm",
    "D": "Diode_SMD:D_SMA",
    "XTAL": "Crystal:Crystal_SMD_HC49-SD",
    "SOT23": "Package_TO_SOT_SMD:SOT-23",
    "SOT235": "Package_TO_SOT_SMD:SOT-23-5",
    "TO92": "Package_TO_SOT_THT:TO-92_Inline",
    # DIP-40 socket stays: a student-replaceable MCU is the whole point.
    "DIP40": "Package_DIP:DIP-40_W15.24mm_Socket",
    "TQFP44": "Package_QFP:TQFP-44_10x10mm_P0.8mm",
    # A bussed SIP-9 has no SMD equivalent that is stocked in volume, so
    # a byte of pull-ups is two isolated quads and the common end is copper.
    "RN4": "Resistor_SMD:R_Array_Convex_4x0603",
    # The LCD is a module, not a connector: its footprint carries the whole
    # 80 x 36 mm body and the four M2.5 holes, so placement has to respect it.
    "LCD": "8051_DevBoard_V2:NHD-0216K1Z",
    # 60R110XU is a 13.0 x 3.1 mm disc on a 5.1 mm pitch; KiCad's largest
    # 5 mm-pitch disc is 9 mm, so this one is generated by gen/mkfp_ptc.py.
    "PTC": "8051_DevBoard_V2:PTC_Radial_D13.0mm_W3.1mm_P5.08mm",
}


def hdr_fp(n):
    return "Connector_PinHeader_2.54mm:PinHeader_1x%02d_P2.54mm_Vertical" % n


def hdr2_fp(n):
    return "Connector_PinHeader_2.54mm:PinHeader_2x%02d_P2.54mm_Vertical" % n


# -------------------------------------------------------------- utilities

def new_sheet(lib, name, title, paper="A3"):
    s = ksch.Sheet(lib, name, paper=paper, title=title, rev=REV,
                   company=COMPANY, date=DATE,
                   comments={1: "8051 Development Board V2"})
    s._project = PROJECT
    s._path = "/" + ksch.uid("rootsheet") + "/" + ksch.uid("sheetsym:%s.kicad_sch" % name)
    return s


def box(sh, p1, p2, kind, label=None, label_at=None, size=2.2):
    col, fill = BOX[kind]
    sh.rect(p1, p2, stroke=0.25, color=col, fill=fill)
    if label:
        at = label_at or (p1[0] + 2.0, p1[1] + 1.8)
        sh.text(label, at, size=size, bold=True, color=col, justify="left top")


def note(sh, txt, at, size=1.5, color=GREY, justify="left top"):
    sh.text(txt, at, size=size, color=color, justify=justify)


def stub(sh, pin, d, text, length=6.35, label="global", size=1.27):
    """Short wire off a pin ending in a label. d in 'L','R','U','D'."""
    x, y = pin
    if d == "L":
        end, rot = (x - length, y), 180
    elif d == "R":
        end, rot = (x + length, y), 0
    elif d == "U":
        end, rot = (x, y - length), 90
    else:
        end, rot = (x, y + length), 270
    sh.wire(pin, end)
    if text:
        if label == "global":
            sh.glabel(text, end, rot, size=size)
        elif label == "hier":
            sh.hlabel(text, end, rot, size=size)
        else:
            sh.label(text, end, rot, size=size)
    return end


def pwr(sh, kind, pin, d="U", length=5.08, wire=True):
    """Attach a power symbol to a pin with a short stub.

    Positive rails always sit above their pin, GND always below.
    """
    x, y = pin
    if d == "U":
        at = (x, y - length)
        rot = 0
    else:
        at = (x, y + length)
        rot = 0
    if wire and length:
        sh.wire(pin, at)
    sh.symbol(kind, _pwr_ref(sh), at=at, rot=rot, hide_ref=True,
              ref_at=(at[0], at[1] + 3.81),
              val_at=(at[0], at[1] - 3.81) if d == "U" else (at[0], at[1] + 3.81))
    return at


_pwr_n = {}


_PWR_PREFIX = {"power": "PW", "usbprog": "UB", "mcu": "MC", "display": "DS",
               "userio": "UI", "keypad": "KP", "analog": "AN",
               "rails": "RL", "sensors": "SN", "actuators": "AC",
               "extio": "EX", "bus": "BS", "patch": "PT", "dac": "DA"}


def _pwr_ref(sh):
    _pwr_n[sh.name] = _pwr_n.get(sh.name, 0) + 1
    return "#PWR%s%02d" % (_PWR_PREFIX[sh.name], _pwr_n[sh.name])


def gnd(sh, pin, length=5.08):
    return pwr(sh, "power:GND", pin, "D", length)


def v5(sh, pin, length=5.08):
    return pwr(sh, "power:+5V", pin, "U", length)


def v33(sh, pin, length=5.08):
    return pwr(sh, "power:+3V3", pin, "U", length)


def rail(sh, name, pin, d="U", length=5.08):
    """A named rail that is not in power: — reuse +5V graphics, rename value."""
    x, y = pin
    at = (x, y - length) if d == "U" else (x, y + length)
    if length:
        sh.wire(pin, at)
    sym = "power:+5V" if d == "U" else "power:GND"
    sh.symbol(sym, _pwr_ref(sh), value=name, at=at, rot=0, hide_ref=True,
              val_at=(x, y - length - 3.81) if d == "U" else (x, y + length + 3.81))
    return at


def _rcode(value):
    """Yageo MFR-25 value code: 5.1k -> 5K1, 10k -> 10K, 150R -> 150R."""
    v = str(value).strip()
    for suf, ch in (("k", "K"), ("M", "M"), ("R", "R")):
        if v.endswith(suf):
            num = v[:-1]
            if "." in num:
                a, b = num.split(".", 1)
                return a + ch + b
            return num + ch
    return v


# LCSC order code per Yageo value code.  Every one of these was read off a
# live LCSC stock listing; anything that was not stocked in the thousands was
# moved to the nearest E24/E96 value that is - see docs/BOM_NOTES.md.
# JLCPCB Basic-library resistors (UNI-ROYAL 0805W8F, 1 %, 125 mW): no
# per-line loading fee.  Values JLCPCB has no Basic 0805 for stay on the
# Yageo RC0805 code in _RES_LCSC and are fitted as Extended parts.
_RES_BASIC = {
    "0R": ("C17477", "0805W8F0000T5E"), "100R": ("C17408", "0805W8F1000T5E"),
    "150R": ("C17471", "0805W8F1500T5E"), "330R": ("C17630", "0805W8F3300T5E"),
    "680R": ("C17798", "0805W8F6800T5E"), "1K": ("C17513", "0805W8F1001T5E"),
    "2K2": ("C17520", "0805W8F2201T5E"), "2K4": ("C17526", "0805W8F2401T5E"),
    "4K7": ("C17673", "0805W8F4701T5E"), "5K1": ("C27834", "0805W8F5101T5E"),
    "8K2": ("C17828", "0805W8F8201T5E"), "10K": ("C17414", "0805W8F1002T5E"),
    "51K": ("C17737", "0805W8F5102T5E"), "100K": ("C149504", "0805W8F1003T5E"),
}
_RES_LCSC = {
    "49K9": "C114540", "52K3": "C273887", "57K6": "C163405",
    "240K": "C137564", "294K": "C483087",
}


def _dk_rcode(code):
    """The value as DigiKey writes it inside a Yageo RC number: three
    significant digits, so 10K -> 10.0K, 2K2 -> 2.20K, 150R -> 150,
    0R -> 0.0 (311-10.0KCRCT-ND, 311-0.0CRCT-ND)."""
    i = 0
    while i < len(code) and code[i].isdigit():
        i += 1
    whole, suf, frac = code[:i], code[i:i + 1], code[i + 1:]
    if suf == "R" and whole == "0":
        return "0.0"
    v = float(whole + "." + frac) if frac else float(whole)
    s = "%d" % v if v >= 100 else ("%.1f" % v if v >= 10 else "%.2f" % v)
    return s + ("" if suf == "R" else suf)


def res_fields(value):
    """Fields for the board's default resistor: Yageo RC0805 1%."""
    f = dict(P["RES0805"])
    code = _rcode(value)
    f["MPN"] = "RC0805FR-07%sL" % code
    f["DigiKey"] = "311-%sCRCT-ND" % _dk_rcode(code)
    f["Order"] = dk_url(f["MPN"])
    basic = _RES_BASIC.get(code)
    lcsc = basic[0] if basic else _RES_LCSC.get(code)
    if basic:
        f["LCSC"] = lcsc
        f["PartDesc"] += " - LCSC fits UNI-ROYAL %s (JLCPCB Basic)" % basic[1]
    elif lcsc:
        f["LCSC"] = lcsc
    else:                                    # a value nobody has ordered yet
        raise KeyError("no LCSC code for resistor value %r (code %s)"
                       % (value, code))
    return f


def cap_fields(value, polarized):
    """Fields for the board's default capacitor: Samsung 0805 ceramic, or a
    through-hole radial electrolytic when polarized."""
    if polarized:
        return dict(P["C470U" if "470" in str(value) else "C100U"])
    return cap_s_fields(value)


# Each electrolytic gets the land its own can actually needs: the 470 uF is
# an 8 x 11.5 mm part on 3.5 mm leads, the 100 uF 50 V a 10 x 12.5 on 5 mm.
_CAP_P_FP = {"470uF": "CP_S", "470uF 25V": "CP_S",
             "100uF 50V": "CP470", "100uF 25V": "CP", "100uF": "CP"}


def cap(sh, ref, value, at, footprint=None, polarized=False, rot=0, fields=None,
        side="R", field_size=None):
    lib = "Device:C_Polarized_Small" if polarized else "Device:C_Small"
    fp = footprint or (FP["CP"] if polarized else FP["C"])
    if fields is None:
        fields = cap_fields(value, polarized)
    if rot in (0, 180) and side in ("R", "L"):
        # Smaller lettering is set closer in, so a dense row of capacitors
        # keeps its fields clear of the next part's pin lead.
        gap = 3.0 if not field_size else max(2.0, 3.0 * field_size / 1.27)
        dx = gap if side == "R" else -gap
        ra, va = (at[0] + dx, at[1] - 1.3), (at[0] + dx, at[1] + 1.3)
        just = "left" if side == "R" else "right"
    else:
        # Sideways, or side="V": a side field would be reversed onto the
        # body, or would not fit beside a close-pitched neighbour.
        ra, va = (at[0], at[1] - 3.3), (at[0], at[1] + 3.3)
        just = None
    return sh.symbol(lib, ref, value, at=at, rot=rot, footprint=fp,
                     ref_at=ra, ref_justify=just,
                     val_at=va, val_justify=just,
                     fields=fields, field_size=field_size)


def res(sh, ref, value, at, rot=0, footprint=None, fields=None, side="R"):
    fp = footprint or FP["R"]
    if rot in (0, 180):
        ra = (at[0] + 3.0, at[1] - 1.3)
        va = (at[0] + 3.0, at[1] + 1.3)
        just = "left"
        if side == "L":
            ra = (at[0] - 3.0, at[1] - 1.3)
            va = (at[0] - 3.0, at[1] + 1.3)
            just = "right"
    else:
        ra = (at[0], at[1] - 3.3)
        va = (at[0], at[1] + 3.3)
        just = None
    return sh.symbol("Device:R_Small_US", ref, value, at=at, rot=rot, footprint=fp,
                     ref_at=ra, val_at=va, ref_justify=just, val_justify=just,
                     fields=res_fields(value))


# --- parts confirmed in the second research pass -------------------------
# Same story at 16 MHz: ECS-160-20-5PX-TR had four pieces at LCSC.  Keeping
# both crystals in one YXC family also means one reflow profile.
part("XTAL16M", "X49SM16MSD2SC", "YXC", "",
     "16.000 MHz, HC-49S-SMD, CL=20pF, +/-20ppm (ATmega32U4 clock) - DigiKey alt ECS-160-20-5PX-TR XC1282CT-ND",
     "https://www.yxc-crystal.com/upload/file/X49SM.pdf",
     order="XC1282CT-ND", lcsc="C12676")
part("PTC", "60R110XU", "Littelfuse", "F2010-ND",
     "PPTC resettable fuse, Ihold 1.1A, radial THT",
     "https://www.farnell.com/datasheets/578265.pdf")
part("RNET", "CAY16-103J4LF", "Bourns", "CAY16-103J4LFCT-ND",
     "10k x4 ISOLATED resistor array, 1206 (3216) convex SMD - two per byte - LCSC fits UNI-ROYAL 4D03WGJ0103T5E 5% (JLCPCB Basic)",
     "https://bourns.com/docs/Product-Datasheets/catcay.pdf",
     lcsc="C29718")
part("HDR1X40", "PRPC040SAAN-RC", "Sullins", "S1011EC-40-ND",
     "1x40 0.1in breakaway pin header",
     "https://www.digikey.com/en/products/result?keywords=S1011EC-40-ND")
part("HDR2X20", "PRPC020DAAN-RC", "Sullins", "S2011EC-20-ND",
     "2x20 0.1in breakaway pin header",
     "https://www.digikey.com/en/products/result?keywords=S2011EC-20-ND")
part("SHUNT", "QPC02SXGN-RC", "Sullins", "S9337-ND", "0.1in jumper shunt, gold",
     "https://www.digikey.com/en/products/result?keywords=S9337-ND")
part("ISPHDR", "PRPC003DAAN-RC", "Sullins", "S2011EC-03-ND",
     "2x3 0.1in header, AVR-ISP pinout",
     "https://www.digikey.com/en/products/result?keywords=S2011EC-03-ND")
part("C100U", "25YXJ100M5X11", "Rubycon", "1189-2237-ND",
     "100uF 25V radial electrolytic, 5x11mm",
     "https://www.rubycon.co.jp/en/catalog/e_pdfs/aluminum/e_yxj.pdf",
     lcsc="C19270657")
part("C100N", "C320C104K5R5TA", "KEMET", "399-4264-ND",
     "100nF 50V X7R radial, 2.54mm lead spacing",
     "https://search.kemet.com/component-edge/download/datasheet/C315C104K5R5TA.pdf")
part("RES", "MFR-25FBF52-<value>", "Yageo", "see value",
     "1/4W 1% metal film axial resistor series",
     "https://yageogroup.com/content/Resource%20Library/Datasheet/YAGEO-MFR_DATASHEET.pdf")


def place_at_pin(sh, lib_id, pin, target, rot=0, mirror=None, unit=1):
    """Origin that puts `pin` of `lib_id` exactly on `target`."""
    sym = sh.lib.get(lib_id)
    for num, name, px, py, pang, et in ksch._pins_of(sym, unit):
        if num == str(pin):
            dx, dy = ksch.transform(px, -py, rot, mirror)
            return (round(target[0] - dx, 4), round(target[1] - dy, 4))
    raise KeyError("pin %r not on %s" % (pin, lib_id))


def header(sh, ref, n, pin1, face="L", value=None, rot=0, ref_at=None,
           val_at=None, hide_val=True, lib_id=None, footprint=None, fields=None):
    """A 1xN pin header whose pin 1 sits exactly on `pin1`.

    face='L' -> pins point left  (body sits to the right of the pins)
    face='R' -> pins point right (body sits to the left of the pins)
    """
    lid = lib_id or "Connector_Generic:Conn_01x%02d" % n
    mirror = "y" if face == "R" else None
    at = place_at_pin(sh, lid, "1", pin1, rot=rot, mirror=mirror)
    span = 2.54 * (n - 1)
    if ref_at is None:
        ref_at = (at[0], pin1[1] + span + 6.35)
    inst = sh.symbol(lid, ref, value if value is not None else "Conn_01x%02d" % n,
                     at=at, rot=rot, mirror=mirror,
                     footprint=footprint or hdr_fp(n),
                     ref_at=ref_at, val_at=val_at or (at[0], pin1[1] - 6.35),
                     hide_val=hide_val, fields=fields)
    return inst


# =========================================================================
# Rev B parts
# =========================================================================
# Verified against live DigiKey product pages on 2026-12-08.  Stock on the
# three parts flagged in docs/BOM_NOTES.md moves fast; the Order link in every
# BOM row goes straight to the DigiKey search so it can be re-checked at
# order time.

# --- power train ---------------------------------------------------------
part("PDSINK", "CYPD3177-24LQXQ", "Infineon", "448-CYPD3177-24LQXQ-ND",
     "EZ-PD BCR standalone USB-C PD sink, resistor-configured, QFN-24 4x4",
     "https://www.infineon.com/dgdl/Infineon-EZ-PD_BCR_Barrel_Connector_Replacement-DataSheet-v12_00-EN.pdf",
     lcsc="C2959321")
part("BUCK", "TPS54340DDAR", "Texas Instruments", "296-35072-1-ND",
     "4.5-42V 3.5A step-down converter, 200kHz-2.5MHz, SO PowerPAD-8",
     "https://www.ti.com/lit/ds/symlink/tps54340.pdf",
     lcsc="C45886")
# 10 uH: see docs/BUCK_DESIGN.md.  TPS54340 datasheet eq.28 with Vin(max)
# 24 V, Iout 3 A, Kind 0.3, fsw 400 kHz gives L(min) = 11.0 uH; 10 uH runs
# Kind = 0.33 and gives a faster answer to a motor-start step.
# XAL7030-103MEC is out of stock at LCSC; XAL6060-103MEC is the same family,
# same 10 uH, lower DCR (27 vs 34 mohm) in a smaller 6.6 x 6.4 mm body, and
# still clears the 5.5 A switch current limit with Isat 7.6 A.
part("IND10", "XAL6060-103MEC", "Coilcraft", "2457-XAL6060-103MEC-ND",
     "10uH shielded power inductor, Isat 7.6A, Irms 5A, 27mohm, 6.6x6.4x6.1mm",
     "https://www.coilcraft.com/getmedia/68d1c67c-3d0c-4b3a-94ab-15e9d0d02b5a/xal60xx.pdf",
     lcsc="C5329540")
# B560C is the catch diode the TPS54340 datasheet itself picks for this
# design point (5 A, 60 V, Vf 0.70 V at 5 A).
part("SCHOTTKY5A", "B560C-13-F", "Diodes Inc", "B560C-FDICT-ND",
     "Schottky 60V 5A, SMC - buck catch diode",
     "https://www.diodes.com/datasheet/download/B520C.pdf",
     lcsc="C85100")
part("SCHOTTKY3A", "B340A-13-F", "Diodes Inc", "B340A-FDICT-ND",
     "Schottky 40V 3A, SMA - rail ORing",
     "https://www.diodes.com/datasheet/download/B320A.pdf",
     lcsc="C85098")
part("SCHOTTKY1A", "B5819WS", "SMC Diode Solutions", "1655-B5819WSTR-ND",
     "Schottky 40V 1A, SOD-323 - USB VBUS ORing (LCSC stocks the generic B5819WS)",
     "https://www.diodes.com/datasheet/download/B5819WS.pdf",
     lcsc="C22624")
part("LDO33", "AP2112K-3.3TRG1", "Diodes Inc", "AP2112K-3.3TRG1DICT-ND",
     "3.3V 600mA LDO, 2.5-6V in, SOT-23-5",
     "https://www.diodes.com/datasheet/download/AP2112.pdf",
     lcsc="C51118")
part("PTC110", "1812L110/33MR", "Littelfuse", "F3486CT-ND",
     "PPTC resettable fuse, Ihold 1.1A, 33V, 1812 SMD",
     "https://www.littelfuse.com/assetdocs/littelfuse-ptc-1812l-datasheet",
     lcsc="C142747")
# Littelfuse does not list a 2 A 1812L at LCSC in any voltage.  LUTE second-
# sources the series pin-for-pin and to the same trip table; the Littelfuse
# 1812L200 is obsolete at Littelfuse; the 1.1 A 1812L110/33MR is the
# nearest DigiKey-stocked part (JLC fits the LUTE 2 A part).
part("PTC200", "1812L200/33GR", "LUTE", "",
     "PPTC resettable fuse, Ihold 2.0A, 33V, 1812 SMD - DigiKey alt 1812L110/33MR F3486CT-ND (1.1A hold; no 2A 33V 1812 PPTC is stocked at DigiKey)",
     "https://www.littelfuse.com/assetdocs/littelfuse-ptc-1812l-datasheet",
     order="F3486CT-ND", lcsc="C18198343")
part("TVS5", "SMAJ5.0A", "Littelfuse", "SMAJ5.0ALFCT-ND",
     "TVS diode 5V standoff, 400W, SMA - input clamp",
     "https://www.littelfuse.com/assetdocs/littelfuse-tvs-diode-smaj-datasheet?assetguid=6e8a0cdd-d2b7-4e25-a6f4-7a4d1dd2a5b3",
     lcsc="C83329")

# --- SMD passive series --------------------------------------------------
part("RES0805", "RC0805FR-07<value>L", "Yageo", "see value",
     "1/8W 1% thick film 0805 resistor series",
     "https://www.yageo.com/upload/media/product/products/datasheet/rchip/PYu-RC_Group_51_RoHS_L_12.pdf")
part("C100N_S", "CL21B104KBCNNNC", "Samsung", "1276-1003-1-ND",
     "100nF 50V X7R 0805 - LCSC fits Yageo CC0805KRX7R9BB104 (JLCPCB Basic)",
     "https://product.samsungsem.com/mlcc/CL21B104KBCNNN.do",
     lcsc="C49678")
part("C1U_S", "CL21B105KBFNNNE", "Samsung", "1276-1029-1-ND",
     "1uF 50V X7R 0805",
     "https://product.samsungsem.com/mlcc/CL21B105KBFNNN.do",
     lcsc="C28323")
part("C10U_S", "CL21A106KAYNNNE", "Samsung", "1276-2891-1-ND",
     "10uF 25V X5R 0805",
     "https://product.samsungsem.com/mlcc/CL21A106KAYNNN.do",
     lcsc="C15850")
part("C22U_S", "CL31A226KAHNNNE", "Samsung", "1276-3047-1-ND",
     "22uF 25V X5R 1206 - buck input/output bulk",
     "https://product.samsungsem.com/mlcc/CL31A226KAHNNN.do",
     lcsc="C12891")
part("C22P_S", "CL21C220JBANNNC", "Samsung", "1276-1047-1-ND",
     "22pF 50V C0G 0805 - crystal load",
     "https://product.samsungsem.com/mlcc/CL21C220JBANNN.do",
     lcsc="C1804")
part("C10U50", "CL32B106KBJNNNE", "Samsung", "1276-3387-1-ND",
     "10uF 50V X7R 1210 - buck input, rated above the 24V jack",
     "https://product.samsungsem.com/mlcc/CL32B106KBJNNN.do",
     lcsc="C138687")
part("C8N2", "CC0805JRX7R9BB822", "Yageo", "311-4284-1-ND",
     "8.2nF 50V X7R 0805 - buck compensation zero",
     "https://www.yageo.com/upload/media/product/products/datasheet/mlcc/UPY-GPHC_X7R_6.3V-to-50V_19.pdf",
     lcsc="C309490")
part("C100P", "CL21C101JBANNNC", "Samsung", "",
     "100pF 50V C0G 0805 - buck compensation pole - DigiKey alt CL21C101JCANNNC 1276-1261-1-ND",
     "https://product.samsungsem.com/mlcc/CL21C101JBANNN.do",
     order="1276-1261-1-ND", lcsc="C1790")
part("C100U50", "MAL214651101E3", "Vishay", "4498PHBK-ND",
     "100uF 50V radial electrolytic, 10x12.5mm 5mm pitch, 125C - buck input bulk",
     "https://www.vishay.com/en/search/?q=MAL214651101E3")
part("C2U2", "CL21A225KAFNNNE", "Samsung", "1276-1763-1-ND",
     "2.2uF 25V X5R 0805 - DRV8833 VINT bypass, datasheet-specified - LCSC fits Samsung CL21A225KBQNNNE 50V (JLCPCB Basic)",
     "https://product.samsungsem.com/mlcc/CL21A225KAFNNN.do",
     lcsc="C377773")
part("C10N", "CL21B103KBCNNNC", "Samsung", "1276-1078-1-ND",
     "10nF 50V X7R 0805 - DRV8833 charge-pump capacitor - LCSC fits Samsung CL21B103KBANNNC (JLCPCB Basic)",
     "https://product.samsungsem.com/mlcc/CL21B103KBCNNN.do",
     lcsc="C1710")
part("C470U", "25PX470MEFC8X11.5", "Rubycon", "1189-25PX470MEFC8X11.5-ND",
     "470uF 25V radial electrolytic, 8x11.5mm - servo/motor rail bulk",
     "https://www.rubycon.co.jp/en/catalog/e_pdfs/aluminum/e_px.pdf")

# --- analogue out --------------------------------------------------------
part("DAC", "MCP4922-E/SL", "Microchip", "MCP4922-E/SL-ND",
     "Dual 12-bit SPI DAC, external Vref, SOIC-14, 2.7-5.5V",
     "https://ww1.microchip.com/downloads/en/DeviceDoc/22250A.pdf",
     lcsc="C39851")
part("OPAMP", "MCP6002T-I/SN", "Microchip", "MCP6002T-I/SNCT-ND",
     "Dual rail-to-rail op-amp, 1MHz, SOIC-8 - DAC output buffer",
     "https://ww1.microchip.com/downloads/en/DeviceDoc/21733j.pdf",
     lcsc="C7377")

# --- sensing -------------------------------------------------------------
part("TEMPD", "LM75BD,118", "NXP", "568-4688-1-ND",
     "Digital temperature sensor + thermal watchdog, I2C, SO-8, 2.8-5.5V",
     "https://www.nxp.com/docs/en/data-sheet/LM75B.pdf",
     lcsc="C34565")
# FHT, not FMT: same 10 k / B25/85 = 3984 K curve, tighter B tolerance, and
# LCSC stocks thousands of it against twenty of the FMT.
part("NTC10K", "NTCS0805E3103FHT", "Vishay", "BC3395CT-ND",
     "10k NTC thermistor, B25/85 = 3984K, 1%, 0805",
     "https://www.vishay.com/docs/29049/ntcs0805e3.pdf",
     lcsc="C3195213")
part("PHOTO", "PT334-6C", "Everlight", "1080-1159-ND",
     "NPN phototransistor, 3mm clear THT, peak 940nm but broad visible response",
     "https://everlighteurope.com/custom/files/datasheets/DMO-0000079.pdf",
     lcsc="C264296")
part("RTC", "DS3231MZ+TRL", "Analog Devices", "175-DS3231MZ+TRLCT-ND",
     "I2C RTC with integrated MEMS resonator, +/-5ppm, SOIC-8, battery backup",
     "https://www.analog.com/media/en/technical-documentation/data-sheets/DS3231M.pdf",
     lcsc="C107410")
part("COIN", "106", "Keystone", "36-106-ND",
     "20 mm coin cell retainer (CR2032), THT, 2 PC pins",
     "https://www.keyelco.com/userAssets/drawing/106_dwg.pdf")
part("CR2032", "CR2032", "Panasonic", "P189-ND", "CR2032 3V lithium coin cell",
     "https://industrial.panasonic.com/cdbs/www-data/pdf2/AAA4000/AAA4000C321.pdf")
# The whole LSM6D* family shares this land, this pinout and this symbol
# (ST AN5192), so U22 takes whichever one is in stock.  The LSM6DSO was
# backordered at DigiKey into 2027, hence the LSM6DSL.
part("IMU", "LSM6DSLTR", "STMicroelectronics", "497-16705-1-ND",
     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V - hand-fit: every LGA IMU at JLCPCB is a Standard-only part, so it is left off the Economic assembly (fit LCSC C126672 if you order Standard). Same land and pinout, swap for whichever is stocked: LSM6DSM 497-16696-1-ND, LSM6DSOTR 497-18181-1-ND, LSM6DS3TR-C - only WHO_AM_I changes",
     "https://www.st.com/resource/en/datasheet/lsm6dsl.pdf")
part("NFET", "BSS138", "onsemi", "BSS138CT-ND",
     "N-MOSFET 50V 220mA logic-level, SOT-23 - I2C level shift / low-side switch - LCSC fits Changjiang 2N7002 (JLCPCB Basic)",
     "https://www.onsemi.com/pdf/datasheet/bss138-d.pdf",
     lcsc="C8545")

# --- actuators -----------------------------------------------------------
part("RELAY", "G5LE-14 DC5", "Omron", "Z1011-ND",
     "SPDT power relay, 5VDC 80mA coil, contacts rated 10A 250VAC / 10A 30VDC",
     "https://components.omron.com/us-en/datasheet_pdf/X103-E1.pdf")
part("SEGDRV_SMD", "TBD62083AFWG,EL", "Toshiba", "TBD62083AFWGELCT-ND",
     "8-ch DMOS sink driver, 500mA/ch, clamp diodes, SOIC-18 300mil",
     "https://toshiba.semicon-storage.com/info/docget.jsp?did=29893",
     lcsc="C165895")
part("HBRIDGE", "DRV8833PWPR", "Texas Instruments", "296-29434-1-ND",
     "Dual H-bridge motor driver, 2.7-10.8V, 1.5A rms/ch, HTSSOP-16 PowerPAD",
     "https://www.ti.com/lit/ds/symlink/drv8833.pdf",
     lcsc="C50506")
part("TERM2", "OSTTC022162", "On Shore Technology", "ED2609-ND",
     "2-position screw terminal, 5.08mm pitch, 300V 16A",
     "https://www.on-shore.com/wp-content/uploads/2019/01/osttc.pdf",
     lcsc="C8465")
part("TERM3", "OSTTC032162", "On Shore Technology", "ED2610-ND",
     "3-position screw terminal, 5.08mm pitch, 300V 16A",
     "https://www.on-shore.com/wp-content/uploads/2019/01/osttc.pdf",
     lcsc="C557666")

# --- external I/O --------------------------------------------------------
part("IRRX", "TSOP38238", "Vishay", "751-1227-ND",
     "38kHz IR receiver module, 2.5-5.5V, AGC4, 45m range, 3-pin THT",
     "https://www.vishay.com/docs/82491/tsop382.pdf",
     lcsc="C141632")
part("HDR1X3", "PRPC003SAAN-RC", "Sullins", "S1011EC-03-ND",
     "1x3 0.1in pin header - servo / 3-wire sensor port",
     "https://www.digikey.com/en/products/result?keywords=S1011EC-40-ND")
part("USBC2", "USB4105-GF-A", "GCT", "2073-USB4105-GF-ACT-ND",
     "USB Type-C receptacle, second position: PD power inlet - LCSC fits SHOU HAN TYPE-C 16PIN 2MD(073), same recommended land",
     "https://gct.co/files/specs/usb4105-spec.pdf",
     lcsc="C2765186")


# ---------------------------------------------------------------- Rev B FP
FP.update({
    # SMD passive series.  0805 throughout: big enough to hand-rework in a
    # teaching lab, small enough that the board does not grow another inch.
    "R_S":    "Resistor_SMD:R_0805_2012Metric",
    "C_S":    "Capacitor_SMD:C_0805_2012Metric",
    "C1206":  "Capacitor_SMD:C_1206_3216Metric",
    "C1210":  "Capacitor_SMD:C_1210_3225Metric",
    "CP_S":   "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",
    "CP470":  "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm",
    "L_S":    "Inductor_SMD:L_Coilcraft_XAL6060-XXX",
    "D_SMA":  "Diode_SMD:D_SMA",
    "D_SMC":  "Diode_SMD:D_SMC",
    "D_SOD323": "Diode_SMD:D_SOD-323",
    "FUSE_S": "Fuse:Fuse_1812_4532Metric",
    # Active SMD packages.
    "QFN24":  "Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm",
    "SO8EP":  "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.81mm_ThermalVias",
    "SO8":    "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    "SO14":   "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    "SO16":   "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
    "SO18W":  "Package_SO:SOIC-18W_7.5x11.6mm_P1.27mm",
    "HTSSOP16": "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.66x2.46mm_ThermalVias",
    "LGA14":  "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
    # Through-hole, deliberately (see docs/ARCHITECTURE.md section 5).
    "RELAY":  "Relay_THT:Relay_SPDT_Omron-G5LE-1",
    "TERM2":  "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
    "TERM3":  "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal",
    "IRRX":   "OptoDevice:Vishay_MINICAST-3Pin",
    "PHOTO":  "LED_THT:LED_D3.0mm",
    "COIN":   "Battery:BatteryHolder_Keystone_106_1x20mm",
})


def res_s_fields(value):
    """Kept for callers written before 0805 became the default."""
    return res_fields(value)


_CAP_S_PART = {"100nF": "C100N_S", "1uF": "C1U_S", "10uF": "C10U_S",
               "22uF": "C22U_S", "22pF": "C22P_S", "33pF": "C33P",
               "470uF": "C470U", "10uF 50V": "C10U50", "8.2nF": "C8N2",
               "100pF": "C100P", "100uF 50V": "C100U50",
               "2.2uF": "C2U2", "10nF": "C10N",
               "100uF 25V": "C100U", "470uF 25V": "C470U"}


def cap_s_fields(value):
    key = _CAP_S_PART.get(str(value).strip())
    return dict(P[key]) if key else None


def res_s(sh, ref, value, at, rot=0, side="R"):
    """An 0805 resistor.  Same as res() now that 0805 is the default; kept
    so the Rev B sheets read explicitly."""
    return res(sh, ref, value, at, rot=rot, footprint=FP["R_S"], side=side)


# Which land pattern each ceramic value actually needs.  Anything not listed
# is an 0805.
_CAP_S_FP = {"22uF": "C1206", "10uF 50V": "C1210"}


def cap_s(sh, ref, value, at, rot=0, side="R", footprint=None, polarized=False,
          field_size=None):
    """An 0805 (or 1206 / 1210 / radial) capacitor - the Rev B default."""
    v = str(value).strip()
    fp = footprint or (FP[_CAP_P_FP[v]] if polarized else
                       FP[_CAP_S_FP.get(v, "C_S")])
    return cap(sh, ref, value, at, footprint=fp, polarized=polarized, rot=rot,
               fields=cap_s_fields(value), side=side, field_size=field_size)
