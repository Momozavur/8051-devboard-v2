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
python3 -I gen/mfgpack.py "$OUT/assembly/${P}-bom-perref.csv" \
   "$OUT/assembly/${P}-pos-origin.csv" "$OUT/assembly/${P}-pos-smd.csv" "$MFG"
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
  full/8051_DevBoard_V2-bom-jlcpcb-full.csv   74 lines, 294 parts
  full/8051_DevBoard_V2-cpl-jlcpcb-full.csv
  The surface-mount files and the through-hole files merged, for an order
  where JLCPCB fits everything it can: upload this pair instead of the two
  above.  Expect the quote to add the hand-soldering fee and the per-joint
  fee for the 91 through-hole placements.  What it leaves - 34 parts on 12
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
  The headers.  JLCPCB's order page showed zero stock for the first picks
  for 1x02, 1x03 and 1x08 while their parts API reported tens of thousands:
  that API figure is LCSC's shelf, not JLCPCB's assembly stock, and nothing
  in the API predicts the order page.  Those three are now other makers'
  parts.  If any header shows 0 again, put the next code from this list
  into the LCSC column of the BOM - they are all plain square-pin 2.54 mm
  headers on the same land, checked drawing by drawing with gen/jlcfit.py.
      size  in the BOM  maker          part                        fallbacks, in order
      1x02  C27985187   Hong Cheng     HC-PZ254-11.5L-1x2PZ        then C2905434, C42431798, C56434579
      1x03  C27985188   Hong Cheng     HC-PZ254-11.5L-1x3PZ        then C32713269, C2932698, C42431836
      1x04  C32713270   hanxia         HX PZ2.54-1x4P ZZ           then C53055674, C27985189, C42431808
      1x06  C32713272   hanxia         HX PZ2.54-1x6P ZZ           then C37208, C27985191, C56434583
      1x08  C32713274   hanxia         HX PZ2.54-1x8P ZZ           then C27985192, C2905487, C55629815
      2x02  C66690      BOOMELE(Boom P 2.54-2*2PPin                then C56434768, C32713275, C225517
      2x03  C65114      BOOMELE(Boom P 2.54-2*3PPin                then C42431837, C32713276, C41375945
      2x04  C225519     CJT(Changjiang A2541WV-2x4P                then C32713277, C27985200, C53055679
      2x07  C71397      BOOMELE(Boom P 2.54-2*7PPin                then C32713280, C42431823, C5298387
      2x08  C68234      BOOMELE(Boom P 2.54-2*8PPin                then C42431811, C32713281, C779499
      2x10  C5383109    HanElectricity 2541WV-2x10P                then C42372518, C41375951, C53055677
      2x16  C25503139   HanElectricity 2541WV-2x16P                then C56131778, C5157639, C20615532
  Already rejected by the order page: C32713268 (1x02), C49257 (1x03),
  C54876673 (1x08).
  What is in it: every 0.1 in pin header, the two screw terminal pairs, the
  10 k trimmers, all sixteen 5 mm LEDs, the phototransistor, the IR
  receiver, the three 100 uF 25 V electrolytics, and U1's DIP-40 socket.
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
      what is left when JLCPCB fits both sides (jlcpcb/full/): the 20
      tactile switches, the DIP switch, the CR2032 holder, the 7-segment
      display, the LCD, the two relays, four electrolytics, the barrel jack,
      the buzzer, the AT89S52 for its socket, and U22.  12 lines, 34 parts.
  8051_DevBoard_V2-digikey-full.csv
      the whole board, for building one without JLCPCB assembly.  Four lines
      (Y1, Y2, F12, F13) are LCSC-only parts; their DigiKey equivalents are
      given as manufacturer part numbers with an empty DigiKey column.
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
