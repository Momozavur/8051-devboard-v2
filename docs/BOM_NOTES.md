# BOM notes — Rev B

`build/bom.csv` is generated, never edited by hand:

```
kicad-cli sch export bom \
  --fields "Reference,Value,Footprint,MPN,Manufacturer,DigiKey,LCSC,PartDesc,Datasheet,Order" \
  --labels "Refs,Value,Footprint,MPN,Manufacturer,DigiKey PN,LCSC,Description,Datasheet,Order link" \
  --group-by "Value,MPN" -o build/bom.csv 8051_DevBoard_V2.kicad_sch
```

143 line items, 327 placed parts. Every line has an MPN and an order link,
and every line but the LCSC-only ones below (Y1, Y2, F12/F13, C4/C5/C20/C21,
C122) a DigiKey part number; those carry a `DigiKey alt <MPN> <DigiKey PN>`
note in `PartDesc` instead and the DigiKey lists use it. The fields live in
the part table at the bottom of `gen/common.py`, so a substitution is one
edit and a rebuild.

## DigiKey part numbers

The first DigiKey upload (2026-12-09) rejected or mis-resolved a batch of
numbers, so every DigiKey number in the table was re-checked against the
part's own DigiKey product page (web lookup; no parts database tool was
available). `gen/dkfix.py` holds the full old-to-new list and is what
rewrote the schematics. The things to know:

* Resistors: DigiKey writes the value with three significant digits
  (`311-10.0KCRCT-ND`, `311-1.00KCRCT-ND`, `311-150CRCT-ND`, `311-0.0CRCT-ND`);
  `_dk_rcode()` in `gen/common.py` now produces that form.
* C107, C110 (100 uF 50 V, 10 mm can, 5 mm pitch): Rubycon 50YXJ100M10X12.5 is
  not stocked at DigiKey. Now Vishay MAL214651101E3 (4498PHBK-ND), same can
  and pitch, 125 C rated.
* C120, C145 (470 uF 25 V, 8x11.5): 25YXJ470M8X11.5 is not stocked. Now
  Rubycon 25PX470MEFC8X11.5 (1189-25PX470MEFC8X11.5-ND), same can and pitch.
* 2x20 headers: DigiKey lists the gold-flash PRPC020DAAN-RC strip
  (S2011EC-20-ND), not PREC020DAAN-RC. Same part otherwise.
* C4/C5/C20/C21 33 pF and C122 100 pF: the exact LCSC part codes are not at
  DigiKey; the lists carry CC0805FRNPO9BN330 (311-4175-1-ND, 1 % instead of
  5 %) and CL21C101JCANNNC (1276-1261-1-ND, 100 V instead of 50 V).
* F12, F13 (2 A 33 V 1812 PPTC): Littelfuse 1812L200 is obsolete and nobody
  stocks a 2 A 33 V 1812 at DigiKey. The DigiKey list carries the 1.1 A
  1812L110/33MR (F3486CT-ND) as the nearest fit; a DigiKey-only build gets
  the more conservative trip point on the motor and servo rails. JLCPCB fits
  the LUTE 2 A part.
* U11 TPS54340DDAR (296-35072-1-ND) is marked NRND at TI; the drop-in
  TPS54340BDDAR is 296-TPS54340BDDARCT-ND.
* L1 XAL6060-103MEC (2457-XAL6060-103MEC-ND) is a DigiKey Marketplace line
  (ships from Coilcraft, separate shipment).
* RV1/RV2 3296W-1-103LF (3296W-103LF-ND) showed a 14-week lead time on one
  regional DigiKey site; check stock before ordering.
* U22 was LSM6DSOTR (497-18181-1-ND) until DigiKey put it on backorder with
  one piece due 2027-02-05. It is LSM6DSLTR (497-16705-1-ND) now. Stock on
  this family moves, so confirm it live and swap to one of the alternates in
  the supply-risk table if the listed one is out.

`gen/fab.sh` writes the two BOMs a build actually uses into `build/fab/assembly/`:
the full one above, and a JLCPCB one (Comment, Designator, Footprint, LCSC
Part #). On the JLCPCB one, 90 of the 143 lines have no LCSC code - the
through-hole parts, which this board hand-fits by design, plus the IMU U22 -
and the 53 remaining surface-mount lines are for the pick-and-place. The DIP-40 socket for U1
is named in U1's `Socket` field, not as a BOM line of its own, so add it to
the order by hand.

## JLCPCB Basic vs Extended

JLCPCB charges a loading fee for every Extended-library line, and the first
quote (2026-12-09) had 49 of the 54 assembled lines Extended. Every line was
checked against JLCPCB's parts search (`gen/jlcquery.py status <bom>` prints
library type, stock and price per line; `gen/jlcquery.py search "<kw>" base`
looks for a Basic part). Where a Basic part has the same value, package and
pinout the LCSC code was moved to it; the MPN/DigiKey fields still name the
original part, and `PartDesc` ends with "LCSC fits <part> (JLCPCB Basic)".
`gen/jlcfix.py` holds the list. Now 25 lines are Basic.

| Lines | DigiKey-side part | JLCPCB fits (Basic) | Check |
|---|---|---|---|
| 0805 resistors, 13 values | Yageo RC0805FR-07 1 % | UNI-ROYAL 0805W8F 1 % 125 mW | same value and tolerance |
| R110 | 49.9 k | 51 k (Basic; 49.9 k is not) | CYPD3177 FLIP pull-up, "about 50 k" per datasheet |
| C 100 nF x24 | Samsung CL21B104KBCNNNC | Yageo CC0805KRX7R9BB104 | 50 V X7R 10 % |
| C 10 nF x5 | Samsung CL21B103KBCNNNC | Samsung CL21B103KBANNNC | same part, A-suffix listing |
| C143 2.2 uF | Samsung CL21A225KAFNNNE 25 V | Samsung CL21A225KBQNNNE 50 V | higher voltage, same X5R 0805 |
| RN1-RN4 | Bourns CAY16-103J4LF 1 % | UNI-ROYAL 4D03WGJ0103T5E 5 % | pull-ups, tolerance irrelevant |
| Q2-Q6 PNP | BC807-40 | Changjiang SS8550 | SOT-23 B-E-C, 25 V 1.5 A, hFE 200-350 |
| Q7 NPN | BC817-40 | Changjiang SS8050 | SOT-23 B-E-C |
| Q20, Q21 | BSS138 | Changjiang 2N7002 | SOT-23 G-S-D, Vgs(th) max 2.5 V, 3.3 V gate drive |

Left Extended on purpose: R120/R121 (UVLO 294 k / 57.6 k), R122 (RT 240 k),
R123 (52.3 k feedback) - JLCPCB has no Basic 0805 in those values and the
buck design depends on them; C4/C5/C20/C21 33 pF (Basic only in 0603);
C121 8.2 nF (Basic only in 0603); C101/C111-C113 10 uF 50 V 1210 (the Basic
10 uF 50 V is a 1206 X5R that loses too much to DC bias); Q1 DMP3098L (the
Basic AO3401A is rated +/-12 V gate-source, the input can be 24 V); the
fuses, TVS, Schottky, inductor, LDO, NTC, crystals and every IC.

Two parts are not about the fee:

* J4, J7: JLCPCB has rejected three listings for these two connectors as
  unavailable for assembly - C3020560 (GCT USB4105-GF-A, oversold: its
  pre-sale count is negative), C2894897 (HCTL) and C319148 (XKB). Nothing in
  their parts API predicts it: library type, stock, pre-sale count, minimum
  patch quantity and the preferred flag are all the same on listings they
  place and listings they reject, and in the upload that rejected a connector
  showing 30,616 in stock they placed Extended parts showing 2,689. Their
  search stock is not assembly stock.

  So the choice is made on the two things that can be checked from here, the
  recommended land and the depth of the listing. J4/J7 now use SHOU HAN
  TYPE-C 16PIN 2MD(073) (C2765186, ~1,090,000 in stock). Its datasheet land
  is pad-for-pad the GCT footprint already on the board: 12 pads spanning
  4.17 to 5.32 mm from the rear shell slot, eight 0.30 mm wide and four
  0.60 mm, 2.10 x 1.70 mm front shell slots, 1.80 x 1.40 mm rear slots and
  0.65 mm posts at 3.68 mm. SHOU HAN TYPE-C16PIN (C393939, ~411,000) publishes
  the identical drawing and is the first fallback; Kinghelm KH-TYPE-C-16P
  (C709357, ~232,000) is next but its land was not checked. The board is
  unchanged either way and GCT stays the DigiKey-side part. The schematic
  Value of J4/J7 is "USB-C 16P" rather than a part number so the BOM line
  cannot be matched back to a rejected listing.
* U22 is a JLCPCB "Standard only" part in every LGA IMU they stock - LSM6DSL,
  DSO, DSM, DSR, DSOX, DS3TR-C, ISM330DLC, BMI160, BMI270, ICM-42670,
  ICM-20600, QMI8658, MPU-6500 and LSM6DSV16X were all checked. One
  Standard-only line forces the whole order to Standard assembly, so U22
  carries no LCSC field: it is off the JLCPCB BOM and placement file and sits
  in the DigiKey hand-fit list. Fit it by hand with hot air, or order Standard
  assembly and add the line `U22, C126672`. A future revision could use an IMU
  in a leaded package instead; there is no drop-in for the LGA-14 land.

## LCSC

Every assembled line carries an `LCSC` field, so the board can be ordered as
a JLCPCB assembly job without a hand-matching pass. All 53 of them were
checked against a live LCSC stock listing on 2026-12-08 and against JLCPCB's
own parts search on 2026-12-09, which is also where the Basic/Extended and
Standard-only flags come from: the order code resolves to the part
named in `PartDesc`, from that manufacturer, with stock on hand.

Where the part that was already in the design had no LCSC stock, it was
replaced rather than left to be substituted at the factory:

| Ref | Was | Is | LCSC | Why |
|---|---|---|---|---|
| R122 | 243 k | **240 k** | C137564 | 243 k: 13 in stock. fsw moves 400 -> 405 kHz. |
| R123 / R124 | 53.6 k / 10.2 k | **52.3 k / 10 k** | C273887 / C84376 | 10 and 3 in stock. Vout 5.004 -> 4.984 V. |
| R125 | 8.45 k | **8.2 k** | C114545 | Zero in stock. Loop crossover 20.8 -> 19.9 kHz. |
| C4, C5, C20, C21 | KEMET C0805C330J5GAC7210 | **Yageo CC0805JRNPO9BN330** | C107115 | Zero in stock; 918 k of the Yageo. Same 33 pF C0G 0805. C20/C21 were separately getting the 22 pF part number, off a value-to-part table that mapped `33pF` to the 22 pF entry; they are 33 pF in both places now. |
| C121 | Samsung CL21B822KBCNNNC | **Yageo CC0805JRX7R9BB822** | C309490 | Not listed at LCSC at all. |
| L1 | Coilcraft XAL7030-103MEC | **Coilcraft XAL6060-103MEC** | C5329540 | Zero in stock. Smaller, 27 mohm instead of 34, Isat 7.6 A - see docs/BUCK_DESIGN.md. |
| U5, U30 | Toshiba TBD62083AFG,EL | **TBD62083AFWG,EL** | C165895 | Zero in stock. Same die, same pinout, the 300-mil SOIC body our footprint already was. |
| F1, F10, F11 | Littelfuse 1812L110/16MR | **1812L110/33MR** | C142747 | The 16 V part is not at LCSC; the 33 V one is, 28 k of it. |
| F12, F13 | Littelfuse 1812L200/16MR | **LUTE 1812L200/33GR** | C18198343 | LCSC lists no Littelfuse 2 A 1812L in any voltage. Same trip table, same body. DigiKey side: no 2 A 33 V 1812 exists there; see DigiKey part numbers above. |
| TH1 | NTCS0805E3103FMT | **NTCS0805E3103FHT** | C3195213 | 21 in stock against 7 316. Same 10 k / B25/85 3984 K curve, tighter B tolerance. |
| Y1 | ECS-110.5-20-5PX-TR | **YXC X49SM110592MSD2SC** | C2245 | No 11.0592 MHz part from ECS, Abracon or CTS is stocked at LCSC above single digits. |
| Y2 | ECS-160-20-5PX-TR | **YXC X49SM16MSD2SC** | C12676 | Four in stock. Same family as Y1, so one reflow profile. |

Y1, Y2, F12/F13, the 33 pF and 100 pF ceramics are LCSC-only (no dual
source). Their `PartDesc` names the DigiKey equivalent and its DigiKey number
and their `Order` link points at it, so a DigiKey-only build still works - it
just does not use the same MPN.

Two substitutions were brand corrections rather than stock ones. `SMAJ5.0A`
and `AP2112K-3.3TRG1` both have well-stocked clone listings at LCSC under the
same part number; the codes in the BOM are the genuine Littelfuse (C83329)
and Diodes Incorporated (C51118) ones.

Three parts are real but thin at LCSC. All three are deep at DigiKey, so for
anything other than a large assembly run order them there:

| Ref | Part | LCSC stock |
|---|---|---|
| U4 | ATMEGA32U4-AU | 104 |
| U10 | CYPD3177-24LQXQ | 463 |
| U23 | MCP4922-E/SL | 341 |

MH1-6 (mounting holes) and TP1-4 (test points) are `exclude_from_bom` and are
the only components in the netlist that do not appear on the BOM. That is the
intended difference: 337 netlist components - 10 = 327.

## Parts that are surface-mount only because a through-hole one was wrong

| Ref | Was | Is | Why |
|---|---|---|---|
| Y1 | CTS ATS111, HC-49/US through hole | X49SM110592MSD2SC, HC-49S SMD | Same 20 pF load, same industry-standard HC-49/US land, 4.3 mm tall instead of 13. C4/C5 stay 33 pF. |
| Y2 | ECS-160-20-4X, HC-49/USX through hole | X49SM16MSD2SC, HC-49S SMD | As above. |
| C4, C5, C20, C21 | KEMET C315C330J1G5TA, 33 pF radial | Yageo CC0805JRNPO9BN330 | These were already drawn on an 0805 land, so the radial MPN was simply wrong. |
| RN1, RN3 (was RN1) | Bourns 4609X-101-103LF, bussed SIP-9 | 2 x Bourns CAY16-103J4LF | No bussed resistor array is stocked in volume in an SMD package. Four isolated 10k elements per package, two packages per byte, and the common +5V end is a track instead of a pin. |
| RN2, RN4 (was RN2) | as above | as above | as above |

The two crystals are the one place on this board where the layout is the
design. Both now sit directly on their oscillator pins - 9.3/9.6 mm to U1
pins 18 and 19, 6 mm from there to C4/C5; 6.6 mm to U4 pins 16 and 17 - where
Y1 used to be 55 mm away from the AT89S52 with its load capacitors somewhere
else again.

## Part numbers that did not match their land pattern

Found while checking the SMD lines against LCSC and fixed in the same pass.
Each of these would have produced a board that could not be built from its
own BOM.

| Ref | Was | Is | What was wrong |
|---|---|---|---|
| C3, C22, C28 | Murata RDER71H105K2M1H03A | Samsung CL21B105KBFNNNE | A 5 mm radial through-hole 1 uF on an 0805 land. The 0805 part was already in the table under another key; the three callers now use it. |
| Q7 | 2N3904 | BC817-40,215 | The symbol is `Transistor_BJT:BC817` and the footprint SOT-23, but a second `part("NPN", ...)` later in the file silently overwrote the Nexperia entry with a TO-92 2N3904. The duplicate is gone. |
| RV1 | Bourns PTV09A-4225F-B103 | Bourns 3296W-1-103LF | A 9 mm panel pot on a 3/8 in square trimmer land. RV1 is LCD contrast - set once with a screwdriver - so it becomes the trimmer the footprint already was. |
| RV2 | Bourns PTV09A-4225F-B103 | Bourns 3296W-1-103LF | RV2 is now the same 3296W 25-turn trimmer as RV1, not a 9 mm panel knob: one part number, one footprint and one screwdriver for both adjusters, and 25 turns park the ADC demo input on a precise voltage far more easily than a single-turn knob. |
| C2, C19, C140 | 25YXJ100M5X11 on `CP_Radial_D6.3mm_P2.50mm`, and C140 forced to `CP_Radial_D8.0mm_P3.50mm` | same part on `CP_Radial_D5.0mm_P2.00mm` | The can is 5 mm on 2 mm leads. |
| C120, C145 | 25YXJ470M8X11.5 on `CP_Radial_D10.0mm_P5.00mm` | same part on `CP_Radial_D8.0mm_P3.50mm` | The can is 8 mm on 3.5 mm leads. C107/C110 keep the 10 mm land, which is right for their 50YXJ100M10X12.5. |

## Supply risk

Check these three before ordering a kit; everything else on the board is a
jellybean with multiple sources.

| Ref | Part | Risk | If it is gone |
|---|---|---|---|
| U10 | CYPD3177-24LQXQ | single source (Infineon), has been on allocation | The board still works from the barrel jack and from USB_5V. Depopulate U10, R103-R108, and fit R113; the PD inlet J4 becomes dead copper. |
| K1, K2 | Omron G5LE-14 DC5 | long lead times on the DC5 coil variant | Any G5LE-1 with a 5 V coil drops in. Do not substitute a 12 V coil: RLY_V is 5 V. |
| U22 | LSM6DSLTR | ST MEMS supply swings hard: the LSM6DSO this design started on went to backorder with one piece due 2027-02-05 | The whole LSM6D* family shares the land, the pinout and the symbol (ST AN5192), so order whichever is stocked and change one line in `gen/common.py`. DigiKey: LSM6DSM 497-16696-1-ND, LSM6DSOTR 497-18181-1-ND, LSM6DS3TR-C. Only the WHO_AM_I value changes. |

Second-source notes that are already in the design:

* U20 LM75BD,118 — the LM75B is made by NXP, TI and ON in the same SO-8; any
  of them answers at 0x48.
* U30 TBD62083AFWG — deliberately *not* a ULN2803. The ULN2803 needs about
  1 mA of base current and an 8051 port pin sourcing through its weak internal
  pull-up cannot supply that. The DMOS TBD62083 has the same pinout and draws
  nothing. If you substitute, keep the DMOS part.
* U11 TPS54340DDA — the DDA (SO PowerPAD-8) package. The TPS54340B is the same
  silicon with tighter specs and also fits.

## Intentional ERC warnings

`kicad-cli sch erc` reports two categories. Both are expected.

**569 x `lib_symbol_issues`** — an environment artifact, not a design problem.
The CLI does not resolve KiCad 10's consolidated `sym-lib-table`, so it cannot
compare the cached symbols against the libraries and flags every one of them.
The same report appears for the V1 project. Opening the schematic in the GUI
shows no symbol issues.

**3 x `pin_to_pin`: "Pins of type Bidirectional and Power output are
connected"** — all three are a bidirectional pin tied to GND, which carries a
PWR_FLAG (`Power output`). All three are correct design:

| Symbol | Pin | Why it is on GND |
|---|---|---|
| U22 LSM6DSL | 1, SDO/SA0 | address strap. Low = 0x6A. Lift it to +3V3 for 0x6B and a second IMU can live on J30. |
| U31 DRV8833 | 3, AISEN | "If current control is not needed, the xISEN pins should be connected directly to ground" - datasheet 8.3.3. |
| U31 DRV8833 | 6, BISEN | same |

They are left visible rather than hidden behind ERC exclusions: a reader
should see that those pins are grounded on purpose.

## Fabrication file origin

The gerbers, the drill files and the JLCPCB placement file are all exported
against the board's bottom-left corner (the aux/drill origin, set at page
30, 295 mm): `--use-drill-file-origin` on the gerber export, `--drill-origin
plot` on the drill export, and `--use-drill-file-origin` on the position
export. They have to agree. The first Economic quote was uploaded with
absolute gerbers and an aux-origin placement file, and JLCPCB's preview drew
every part 30 mm right and 295 mm above the board outline.

## JLCPCB placement rotation

JLCPCB reads the rotation in the placement file against its own library
drawing of each part, and that zero point is set part by part (their rule is
"zero orientation matches the orientation in the tape"), so it is not the
same as KiCad's and cannot be fixed per package. The community correction
tables do not even agree with each other (SOT-23 is -90 in one, 180 in the
other; QFN-24 is 270 or 90 in both, but the CYPD3177's own drawing matches
KiCad as is).

`gen/jlcrot.py` therefore pulls JLCPCB's library drawing (the EasyEDA
footprint) for every LCSC number on the board, matches its pads by number
against the KiCad footprint, finds the quarter turn that maps one onto the
other, and writes `gen/jlc_rotations.csv` with the rotation offset and
JLCPCB's centre point for each part. `gen/mfgpack.py` applies both when it
writes the placement file and prints a `!!` line for any LCSC number without
an entry. What it found:

| Parts | Correction |
|---|---|
| SOIC-8/14/16/18W, SOIC-8 with pad, HTSSOP-16, TQFP-44, SOT-23-5, 4x0603 resistor arrays | rotation + 270 |
| SOT-23 (Q1-Q7, Q20, Q21) | rotation + 180 |
| USB-C J4/J7 (SHOU HAN C2765186) | rotation as is; centre moved 1.30 mm toward the pin row |
| QFN-24, diodes D102/D103, crystals, inductor, fuses, 0805/1206/1210 passives | as is |

The diodes were checked for polarity too: JLCPCB's pad 1 is the cathode on
the left, the same as KiCad's `D_SMA`/`D_SMC`. Re-run `gen/jlcrot.py` after
any part swap. JLCPCB's placement preview, which uses their live library, is
still the last check before confirming an order; their FAQ also says that
where the preview and the silkscreen disagree they follow the silkscreen.

## JLCPCB through-hole assembly

JLCPCB will solder through-hole parts as well, as a separate service: a
hand-soldering fee per order plus a fee per joint, on top of the
surface-mount assembly. `build/mfg/jlcpcb/tht/` holds a second BOM and
placement pair for that, and it is optional. Leaving it out changes nothing
about the rest of the order.

Which side a part is on is read from the board, not guessed from its fields:
`gen/fab.sh` exports a second position file with `--smd-only`, and anything
missing from it is through-hole. That is what keeps the two packages apart
now that through-hole parts carry LCSC codes too.

Every candidate was checked against JLCPCB's own land drawing before it went
in, with `gen/jlcfit.py`: it pairs their pads off against ours and reports
the worst gap. Under about 0.2 mm the parts are interchangeable. That check
is what rejected the barrel jack (their DC-005 has five pads to our three),
the relay (0.44 mm out) and the 100 uF 50 V can (no 10 mm body on 5.0 mm
leads at JLCPCB at all).

The headers are the one case where the code cannot live on the part: one
part entry (`HDR1X40`) covers every size, because the real order is a long
breakaway strip cut down. Their codes are keyed by footprint in
`common.HDR_LCSC` instead, and the BOM names those lines by size rather than
quoting the Sullins strip number, which is not what JLCPCB fits. U1's socket
is the other special case: it has no symbol, so its code rides on U1's
`Socket` field, and the U1 line in the through-hole BOM is the socket, with
the MCU pushed in by hand afterwards.

There are three ways to order, and the files for each are generated
together so they never disagree:

| Order | Upload | Then buy from DigiKey |
|---|---|---|
| surface-mount only (Economic) | `jlcpcb/` BOM + CPL | `digikey/…-handfit.csv`, 25 lines: every through-hole part, the socket, U22 |
| both sides | `jlcpcb/full/` BOM + CPL, 62 lines / 231 parts | `digikey/…-remainder.csv`, 16 lines / 97 parts |
| no assembly | nothing | `digikey/…-full.csv`, the whole board |

The merged package decides nothing on its own: a part is in it exactly when
it is in the surface-mount or the through-hole package.

### Ordering more than one board

`BOARDS` at the top of `gen/fab.sh` writes a second set of all three DigiKey
lists, multiplied up, into `digikey/<n>-boards/`. It is set to 3. Most
quantities simply scale, but the breakaway header strips do not, because a
strip is cut across boards and not per board:

| Strip | 1 board | 3 boards |
|---|---|---|
| PRPC040SAAN-RC, 40 positions | 7 | 17 |
| PRPC020DAAN-RC, 20 positions | 7 | 18 |

Each is the total pin rows over all boards divided by the strip length, plus
one spare for cuts that go wrong: 627 rows over 40 is 16 strips plus a
spare. Scaling the per-board figure instead would have ordered 21 and
over-charged. The 3-position headers are not cut at all, so those do treble.

### JLCPCB has no assembly stock of 0.1 inch headers

Their order page reported zero stock for three different manufacturers'
header codes in a row, across three sizes, while the parts API reported tens
of thousands of each. That API figure is LCSC's shelf, not JLCPCB's assembly
stock, and no field in the API tracks the order page: every field returned
was compared between the rejected headers and parts the same page accepted,
and nothing separates them.

Three rejections across three manufacturers is the part category rather than
the part, so every pin header is bought from DigiKey as breakaway strip and
fitted by hand. `common.HDR_LCSC` keeps the codes and `gen/jlc_tht.csv` the
land checks, as a record and as a fallback; `common.HDR_ON_JLC` puts them
back into the JLCPCB package if that ever changes. Setting it does not touch
the design: re-run `gen/thtfix.py`, `gen/paritypatch.py` and `gen/fab.sh`.

Clearing a code has to blank the LCSC field rather than delete it, because
the schematic-parity check wants the field on both the symbol and the
footprint. `gen/thtfix.py` only ever clears headers: resistor and capacitor
values build their fields outside the part table, so a blanket "not in the
part table, so clear it" rule would wipe 175 good codes.

| In the through-hole package | Not in it |
|---|---|
| both screw terminal sizes, the 10 k trimmers, all sixteen 5 mm LEDs, the phototransistor, the IR receiver, the three 100 uF 25 V cans, U1's socket. 28 placements | every 0.1 in pin header (no assembly stock, above), the 20 tactile switches and the DIP switch (JLCPCB stocks no through-hole tactile or DIP switch), the CR2032 holder, the 7-segment display, the LCD module, the two relays, the 100 uF 50 V and 470 uF 25 V cans, the barrel jack, the buzzer |

Through-hole parts need the same rotation and centre correction as the
surface-mount ones, and it matters more here: KiCad puts a pin header's
origin on pin 1 while JLCPCB's library uses the body centre, so an
uncorrected 2x16 header would be placed 19 mm off. `gen/jlcrot.py` covers
them automatically.

## BZ1 does not fit its own footprint

The buzzer land on the board is `Buzzer_12x9.5RM7.6`, a 7.60 mm lead pitch.
The part specified for it, TDK PS1240P02BT, has a 5 mm terminal pitch: the
PS-series datasheet lists it under "Terminal pitch (mm)" as 5, and the
outline drawing gives `5±0.5` between the pins. The two do not match, so the
part will not drop into those holes by hand either, and no change of
supplier fixes it. It is left as found; bridge BZ1 with wire on this
revision, and either move the land to 5 mm or pick a 7.6 mm buzzer on the
next one. This is the reason BZ1 is absent from the through-hole package.

## Checks that must pass before a release

| Command | Expected |
|---|---|
| `python3 gen/schcheck.py` | `--- total 0` |
| `python3 gen/collide.py` | `--- collisions: 0` |
| `python3 gen/tbcheck.py` | `--- title-block intrusions: 0` |
| `build/venv/bin/python gen/cosmetic.py build/venv/bin/python` | `--- 0` |
| `python3 gen/netcheck.py 8051_DevBoard_V2.kicad_sch` | no single-node net that is not an explicit `unconnected-` |
| `kicad-cli sch erc` | only the two categories above |
| `python3 gen/fieldaudit.py` | only MH1-6 and TP1-4 without purchase fields |
| `python3 gen/fpaudit.py` | every footprint resolves; the one `MODEL FILE MISSING` is `Fuse_1812_4532Metric` (F1, F10-F13), for which KiCad ships no model |
| `<kicad-python> gen/mkpcb.py` | `placement clean: no overlaps, nothing off-board, all pads netted`, and `0 with nowhere to go` is not required but every failure must be a pad whose net is already stitched elsewhere on the same part |
| `<kicad-python> gen/silkcheck.py` | `--- silk overlaps: 0` |
| `kicad-cli pcb drc` on the unrouted board | only the five intentional bus-pair courtyard overlaps |
| `<kicad-python> gen/route.py` | no `clearance`, `shorting_items` or `track_dangling` added; unrouted count falls |
| `<kicad-python> gen/fixup.py cut` | idempotent: a second run in a row removes nothing and leaves `Found 0 unconnected items` |
| `<kicad-python> gen/fixup.py` | `0 left for the router`, and `kicad-cli pcb drc` then reports only the five intentional bus-pair courtyard overlaps |
| `<kicad-python> gen/silkpatch.py` | idempotent: a second run reports `0 servo pin names raised` and leaves DRC unchanged |
| `<kicad-python> gen/paritypatch.py` | idempotent: a second run reports `footprint ids completed: 0   fields added: 0` |
| `gen/fab.sh` (manufacturing packages stage) | `jlcpcb 53 BOM lines, 203 placements`, `jlcpcb tht 9 BOM lines, 28 placements (27 through-hole parts + 1 socket)`, `jlcpcb full 62 BOM lines, 231 placements; digikey remainder 16 lines (97 parts)`, `digikey hand-fit list 25 lines (124 through-hole parts + 1 socket)` (the 124 includes U22, surface-mount but hand-fitted), no `!!` lines |
| `<kicad-python> -I gen/jlcrot.py check` | `--- rotation problems: 0`: every LCSC number in the assembly has an entry in `gen/jlc_rotations.csv` that still matches JLCPCB's library drawing |
| `<kicad-python> -I gen/jlcfit.py` | `--- rows disagreeing with the Expect column: 0` over `gen/jlc_tht.csv`, which also keeps the rejected candidates on record |
| `python3 -I gen/thtfix.py` | idempotent: a second run reports `LCSC fields added: 0   changed: 0   cleared: 0` |
| `<kicad-python> gen/fidpatch.py` | idempotent: a second run reports `0 added, 0 moved, 3 already in place`; FID1-3 are board-only, so the BOM stays at 143 lines / 327 parts and the position file at 327 rows |
| `kicad-cli pcb drc --refill-zones --schematic-parity` | 5 x `courtyards_overlap` (the bus pairs); 12 x `lib_footprint_mismatch` (JP40-JP49, whose own silk the generator replaces with one box per pair, and U11/U31, whose thermal-via drills it opens to 0.3 mm); 4 x `net_conflict` on LCD1 (pins A1/A2/K1/K2 are no-connects on the symbol and have no pad - the backlight is pins 15/16); `0 unconnected items` |
| `<kicad-python> gen/pcbreport.py` | `unrouted  0 connection(s)` |
| `gen/fab.sh` | every file in the listing at the end is present and non-trivial; the JLCPCB position file has 327 rows, all `T` |

The board carries the same purchase fields as the schematic: `copy_fields()` in
`gen/mkpcb.py` writes MPN, Manufacturer, DigiKey, LCSC, PartDesc, Datasheet and
Order into each footprint as hidden F.Fab fields (1958 fields over 327 parts),
so a position file or a board-side BOM is self-contained.
