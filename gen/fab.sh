#!/bin/bash
# Deterministic fabrication / assembly outputs for 8051_DevBoard_V2.
# Everything lands under build/fab; nothing here edits the design.
set -u
cd "$(dirname "$0")/.."
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
P=8051_DevBoard_V2
OUT=build/fab
rm -rf "$OUT"; mkdir -p "$OUT/gerbers" "$OUT/assembly" "$OUT/docs"
q() { "$@" 2>&1 | grep -v "Debug:\|image handler\|Fontconfig\|assert"; }

echo "== kicad-cli $("$K" version)"
echo "== gerbers"
q "$K" pcb export gerbers -o "$OUT/gerbers/" \
   --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts,F.Fab,B.Fab \
   --subtract-soldermask --precision 6 --use-drill-file-origin "$P.kicad_pcb"
echo "== drill"
q "$K" pcb export drill -o "$OUT/gerbers/" --format excellon --drill-origin plot \
   --excellon-units mm --excellon-zeros-format decimal --excellon-separate-th \
   --generate-map --map-format gerberx2 "$P.kicad_pcb"
echo "== position"
q "$K" pcb export pos -o "$OUT/assembly/${P}-pos-kicad.csv" --format csv --units mm \
   --side both --exclude-dnp "$P.kicad_pcb"
echo "== BOM"
q "$K" sch export bom -o "$OUT/assembly/${P}-bom-full.csv" \
   --fields "Reference,Value,Footprint,MPN,Manufacturer,DigiKey,LCSC,PartDesc,Datasheet,Order" \
   --labels "Refs,Value,Footprint,MPN,Manufacturer,DigiKey PN,LCSC,Description,Datasheet,Order link" \
   --group-by "Value,MPN" --exclude-dnp "$P.kicad_sch"
q "$K" sch export bom -o "$OUT/assembly/${P}-bom-jlcpcb.csv" \
   --fields "Value,Reference,Footprint,LCSC" --labels "Comment,Designator,Footprint,LCSC Part #" \
   --group-by "Value,LCSC" --exclude-dnp "$P.kicad_sch"
echo "== manufacturing packages"
MFG=build/mfg; rm -rf "$MFG"; mkdir -p "$MFG/jlcpcb" "$MFG/digikey"
q "$K" sch export bom -o "$OUT/assembly/${P}-bom-perref.csv" \
   --fields "Reference,Value,Footprint,MPN,Manufacturer,DigiKey,LCSC,PartDesc,Socket,\${DNP},\${EXCLUDE_FROM_BOM}" \
   --labels "Reference,Value,Footprint,MPN,Manufacturer,DigiKey,LCSC,Description,Socket,DNP,ExcludeFromBOM" \
   --sort-field Reference "$P.kicad_sch"
q "$K" pcb export pos -o "$OUT/assembly/${P}-pos-origin.csv" --format csv --units mm \
   --side both --exclude-dnp --use-drill-file-origin "$P.kicad_pcb"
# Which parts are surface-mount is the board's answer, not a guess from the
# fields: this list is what splits the two JLCPCB assembly packages.
q "$K" pcb export pos -o "$OUT/assembly/${P}-pos-smd.csv" --format csv --units mm \
   --side both --exclude-dnp --use-drill-file-origin --smd-only "$P.kicad_pcb"
# A second set of DigiKey lists is written for this many boards, under
# digikey/<n>-boards/.  Change the number and re-run to order a different
# batch size; 1 turns the extra set off.
BOARDS=${BOARDS:-3}
python3 -I gen/mfgpack.py "$OUT/assembly/${P}-bom-perref.csv" \
   "$OUT/assembly/${P}-pos-origin.csv" "$OUT/assembly/${P}-pos-smd.csv" "$MFG" "$BOARDS"
(cd "$OUT/gerbers" && ls | sort | zip -X -q "../../mfg/jlcpcb/${P}-gerbers.zip" -@)
cat > "$MFG/jlcpcb/ORDER.txt" <<'TXT'
8051_DevBoard_V2 - JLCPCB order
================================
PCB
  8051_DevBoard_V2-gerbers.zip   gerbers (RS-274X), Excellon PTH + NPTH drills, drill maps, job file
  Layers 4   Size 300 x 265 mm   Thickness 1.6 mm   Outer copper 1 oz   Inner copper 0.5 oz
  Surface finish: HASL lead-free or ENIG, either is fine.  Mask green, silk white.
  Stackup: JLC04161H-7628 (or any standard 4-layer).  No impedance control.
  Smallest drill 0.3 mm, smallest track / clearance 0.20 / 0.15 mm.
  Four 2 mm routed isolation slots under the relays are on the Edge.Cuts layer.
  Three 1 mm fiducials in 2 mm mask windows, top side.
  Mask dams between pads under U10 and U22 (0.5 mm pitch) are below 0.2 mm;
  let the fab window those.
ASSEMBLY (top side only, SMD only)
  8051_DevBoard_V2-bom-jlcpcb.csv   Comment / Designator / Footprint / LCSC Part #
  8051_DevBoard_V2-cpl-jlcpcb.csv   Designator / Mid X / Mid Y / Layer / Rotation
  Gerbers, drills and the placement file all use one origin: the board's
  bottom-left corner.  If the placement preview puts the parts off the board,
  the gerbers and the CPL were made with different origins - regenerate with
  gen/fab.sh rather than nudging the CPL.
  Every line is Economic-eligible, so this order can go as Economic.
  25 of the 53 lines are Basic (no loading fee); the rest are Extended
  because JLCPCB has no Basic part in that value/package (crystals, fuses,
  33 pF, 8.2 nF, 10 uF/50 V 1210, the buck divider resistors) or because it
  is an IC.
  U22 (LSM6DSOTR) is deliberately NOT in this BOM.  Every LGA IMU at JLCPCB
  is a "Standard only" part, so leaving it in would force the whole order to
  Standard assembly.  It is in the DigiKey hand-fit list instead.  To have
  JLCPCB fit it, switch the order to Standard and add one BOM line:
  U22, C2655100.
  J4/J7 are SHOU HAN TYPE-C 16PIN 2MD(073) (C2765186).  JLCPCB has rejected
  three earlier listings for these two as unavailable, and nothing in their
  parts API predicts it, so if it happens again just put the next code into
  the BOM's LCSC column.  Each of these publishes the same recommended land
  as the footprint on the board - 12 pads from 4.17 to 5.32 mm, 2.10x1.70
  front slots, 1.80x1.40 rear slots, 0.65 mm posts - checked datasheet by
  datasheet:
      C2765186  SHOU HAN  TYPE-C 16PIN 2MD(073)  ~1,090,000 in stock
      C393939   SHOU HAN  TYPE-C16PIN            ~411,000
      C709357   Kinghelm  KH-TYPE-C-16P          ~232,000  (land not checked)
  Already rejected: C3020560 (GCT USB4105-GF-A, oversold), C2894897 (HCTL),
  C319148 (XKB).  If none of them can be placed, delete the J4/J7 line from
  the BOM and the CPL and hand-solder the two connectors - DigiKey stocks the
  GCT part, which is what the footprint was drawn for.
  Rotations and centres in the CPL are already converted to JLCPCB's own
  library convention, part by part (gen/jlc_rotations.csv, derived from
  JLCPCB's library drawings): the SOIC, HTSSOP, TQFP, SOT-23-5 and resistor
  array parts turn a quarter, the SOT-23s a half, and the USB-C centre moves
  toward its pins.  Still look at the placement preview before confirming -
  it is the only check that uses JLCPCB's live library.

BOTH SIDES IN ONE ORDER (full/ folder)
  full/8051_DevBoard_V2-bom-jlcpcb-full.csv   62 lines, 231 parts
  full/8051_DevBoard_V2-cpl-jlcpcb-full.csv
  The surface-mount files and the through-hole files merged, for an order
  where JLCPCB fits everything it can: upload this pair instead of the two
  above.  Expect the quote to add the hand-soldering fee and the per-joint
  fee for the 28 through-hole placements.  What it leaves - 97 parts on 16
  lines - is in digikey/8051_DevBoard_V2-digikey-remainder.csv; that list
  and the reasons are under THROUGH-HOLE ASSEMBLY below.

THROUGH-HOLE ASSEMBLY (optional, tht/ folder)
  tht/8051_DevBoard_V2-bom-jlcpcb-tht.csv   21 lines, 91 parts
  tht/8051_DevBoard_V2-cpl-jlcpcb-tht.csv
  Order this ONLY if you want JLCPCB to solder the through-hole side as
  well.  It is priced separately: a hand-soldering fee per order plus a fee
  per joint, and it adds about a day.  Upload these two files together with
  the surface-mount pair - do not merge them into the SMD BOM, or the whole
  order gets re-quoted.  Leaving this folder out changes nothing about the
  rest of the order; the same parts are in the DigiKey hand-fit list.
  NO 0.1 in HEADERS.  JLCPCB's order page reported zero stock for three
  different makers' header codes in a row, across three sizes, while their
  parts API showed tens of thousands of each - that API figure is LCSC's
  shelf, not JLCPCB assembly stock, and no field in it predicts the order
  page.  Three rejections across three manufacturers is the part category
  rather than the part, so every pin header is now bought from DigiKey as
  breakaway strip and fitted by hand.  gen/jlc_tht.csv keeps the codes and
  the land checks on record; common.HDR_ON_JLC puts them back if JLCPCB
  ever stocks them.
  What is in it: the two screw terminal pairs, the 10 k trimmers, all
  sixteen 5 mm LEDs, the phototransistor, the IR receiver, the three
  100 uF 25 V electrolytics, and U1's DIP-40 socket.  28 placements.
  The U1 line IS the socket, not the MCU - the AT89S52 pushes into it by
  hand afterwards.  Every one of these was checked against JLCPCB's own
  land drawing with gen/jlcfit.py before it went in.
  What is NOT in it, and why - these stay hand-soldered:
      SW1-SW21 (20 tactile switches)  JLCPCB has no 6x6 mm through-hole
                                      tactile switch in stock at all
      SW3 (8-way DIP switch)          none in their library
      BT1 (CR2032 holder)             none on this land
      DS1 (4-digit 7-segment)         none in their library
      LCD1 (16x2 character LCD)       both listings show zero stock
      K1, K2 (G5LE-14 DC5 relays)     4 in stock, and their land is 0.44 mm
                                      off ours
      C107, C110 (100 uF 50 V)        no 10 mm can on 5.0 mm leads
      C120, C145 (470 uF 25 V)        only an 8x15 mm part, 2 in stock
      J8 (barrel jack)                their DC-005 has 5 pads, ours has 3
      BZ1 (buzzer)                    see the note below
      U1 (AT89S52), U22 (IMU)         socketed / Standard-only
      every 0.1 in pin header          no JLCPCB assembly stock, see above
  BZ1 does not fit its own footprint.  The board's land is a 7.60 mm lead
  pitch, but the specified TDK PS1240P02BT is a 5 mm pitch part (PS series
  datasheet, "Terminal pitch 5").  This is a board error, not a sourcing
  one: no supplier can fix it, and the part will not drop into those holes
  by hand either.  Bridge it with wire on this revision.
TXT
cat > "$MFG/digikey/ORDER.txt" <<'TXT'
8051_DevBoard_V2 - DigiKey order
================================
  8051_DevBoard_V2-digikey-handfit.csv
      everything the surface-mount order leaves: every through-hole part,
      U1's DIP-40 socket and U22.  If you also buy JLCPCB's optional
      through-hole assembly (jlcpcb/tht/), drop the parts listed there.
      Quantities are for ONE board - multiply by the number of boards.
  8051_DevBoard_V2-digikey-remainder.csv
      what is left when JLCPCB fits both sides (jlcpcb/full/): every 0.1 in
      pin header, the 20 tactile switches, the DIP switch, the CR2032
      holder, the 7-segment display, the LCD, the two relays, four
      electrolytics, the barrel jack, the buzzer, the AT89S52 for its
      socket, and U22.  16 lines, 97 parts.
  8051_DevBoard_V2-digikey-full.csv
      the whole board, for building one without JLCPCB assembly.  Four lines
      (Y1, Y2, F12, F13) are LCSC-only parts; their DigiKey equivalents are
      given as manufacturer part numbers with an empty DigiKey column.
  3-boards/ holds the same three lists multiplied up for three boards.  Most
  quantities simply treble; the breakaway header strips do not, because a
  strip is cut across boards - three boards need 17 of the 40-position strip
  and 18 of the 20-position one, against 7 of each for a single board.
  Change BOARDS at the top of gen/fab.sh for a different batch size.
  Shorting jumpers for the patch and selector headers are not schematic
  parts: order a bag of 2.54 mm shunts, Sullins QPC02SXGN-RC (DigiKey
  S9337-ND), about 100 per board.
  The schematic PDF is alongside for reference.
  Upload either file at digikey.com > myLists > Upload a file.  The columns
  Quantity / DigiKey Part Number / Manufacturer Part Number / Customer Reference
  map straight onto the list importer.
TXT
echo "== documentation"
q "$K" sch export pdf -o "$OUT/docs/${P}-schematic.pdf" "$P.kicad_sch"
q "$K" pcb export pdf -o "$OUT/docs/${P}-layers.pdf" \
   --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.SilkS,F.Mask,B.Mask,Edge.Cuts,F.Fab \
   --black-and-white --include-border-title --drill-shape-opt 2 --mode-multipage "$P.kicad_pcb"
cp "$OUT/docs/${P}-schematic.pdf" "$MFG/digikey/"
echo "== STEP"
q "$K" pcb export step -o "$OUT/docs/${P}.step" --force --subst-models --no-dnp "$P.kicad_pcb"
echo "== outputs"
find "$OUT" "$MFG" -type f | sort | while read f; do printf "  %9d  %s\n" "$(stat -f %z "$f")" "$f"; done
