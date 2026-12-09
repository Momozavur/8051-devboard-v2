# 8051 Development Board V2 — rev B

Modular 8051 mechatronics trainer for assembly programming.
AT89S52 @ 11.0592 MHz, USB-C PD power, USB-C programming and serial console,
and a shunt-jumper interconnect instead of patch wire.

Rev A was a through-hole patch-wire trainer with eight blocks. Rev B is SMD
where SMD makes sense, adds the mechatronics half of the board (DAC, sensors,
RTC, relays, motor driver, servos, IR, IMU, external sensor ports) and connects
everything with ordinary PC-style 2-pin shorting jumpers.

As built: **15 sheets, 335 components, 351 nets, 300 x 265 mm, 4 layers.**

## Files

| File | Contents |
|---|---|
| `8051_DevBoard_V2.kicad_pro` | project (open this) |
| `8051_DevBoard_V2.kicad_sch` | root sheet / sheet index |
| `power.kicad_sch` | USB-C PD inlet, CYPD3177 sink, barrel jack, reverse protection |
| `rails.kicad_sch` | TPS54340 5 V / 3 A buck, AP2112K 3.3 V, rail breakouts, test points |
| `usbprog.kicad_sch` | ATmega32U4 bridge, ISP path, console path, J7 inlet |
| `mcu.kicad_sch` | AT89S52, crystal, reset, EA jumper, four 1x8 port headers |
| `bus.kicad_sch` | five 2x8 + 1x8 port bus selectors |
| `patch.kicad_sch` | JP50..JP56 signal patch matrix |
| `display.kicad_sch` | 16x2 HD44780 LCD, 4-digit multiplexed 7-segment |
| `userio.kicad_sch` | 8 LEDs, 8-way DIP switch, buzzer, INT0/INT1 buttons |
| `keypad.kicad_sch` | 4x4 tactile matrix |
| `analog.kicad_sch` | MCP3208 12-bit SPI ADC, pots |
| `dac.kicad_sch` | MCP4922 dual DAC, MCP6002 buffers, NTC, phototransistor |
| `sensors.kicad_sch` | I2C level shift, LM75B, DS3231M + CR2032, LSM6DSO |
| `actuators.kicad_sch` | TBD62083 sink array, 2 relays, DRV8833, 4 servo ports |
| `extio.kicad_sch` | TSOP38238 IR, 2 encoder ports, HC-SR04 port, sensor port |
| `8051_DevBoard_V2.kicad_pcb` | **board: placement + silkscreen, no traces yet** |
| `build/bom.csv` | BOM with MPNs and DigiKey part numbers |
| `build/drc.json` | DRC report |
| `docs/ARCHITECTURE.md` | how the board is organised and why |
| `docs/BOM_NOTES.md` | supply risk, second sources, intentional ERC warnings |
| `fp-lib-table`, `libs/` | project footprint library: the LCD module footprint, see below |

## Board

300 x 265 mm, 4 layers, 337 footprints plus three fiducials, 351 nets, six M3
mounting holes.
Twelve silkscreened module frames, each with its own title and one-line note
printed in a gap in the frame line:

| Module | Frame (mm) | Contents |
|---|---|---|
| POWER INPUT AND RAILS | 2,2 – 118,64 | USB-C PD + barrel jack on the left edge, CYPD3177, TPS54340, AP2112K, rail headers, test points |
| USB-C PROGRAMMER | 122,2 – 200,64 | ATmega32U4, USB-C on the top edge, both ISP headers, status LEDs |
| LCD AND 7-SEGMENT | 204,2 – 298,130 | NHD-0216K1Z module (80 x 36 mm, four M2.5 holes), CA56 display, sink driver, digit FETs, contrast trimmer, board title block |
| AT89S52 CORE | 2,68 – 104,130 | DIP-40 socket, crystal, reset, EA jumper, four 1x8 port headers |
| PORT BUS SELECTORS | 108,68 – 200,130 | five 3x8 shunt fields in a 3 + 2 grid, every pin named on the silk |
| SIGNAL PATCH MATRIX | 2,134 – 128,196 | JP50..JP56 justified across the bay in two rows, every pin named on the silk |
| 4x4 MATRIX KEYPAD | 132,134 – 204,196 | 16 keys with their faces silkscreened |
| LEDS, SWITCHES, BUZZER | 208,134 – 298,196 | LED bank, DIP switch, buzzer, INT buttons |
| ADC, DAC, ANALOG SENSORS | 2,200 – 78,262 | MCP3208, MCP4922, MCP6002, 3296W trimmer, NTC, phototransistor |
| I2C SENSORS | 82,200 – 152,262 | level shifter, LM75B, DS3231M + CR2032, LSM6DSO |
| EXTERNAL I/O | 156,200 – 214,262 | IR receiver on the bottom edge, encoder, rangefinder and sensor ports |
| RELAYS, MOTORS, SERVOS | 218,200 – 298,262 | TBD62083, 2 relays + terminal blocks on the right edge, DRV8833, 4 servo ports and 2 motor terminals on the bottom edge |

Everything a cable plugs into is on a board edge and faces outwards: the two
USB-C sockets, the barrel jack, the IR receiver, the four servo ports, the two
motor terminal blocks and the two relay terminal blocks.

### Silkscreen

A caption that reads `AIN0-7` tells you the header carries eight analogue
inputs; it does not tell you which hole is AIN3. So **every connector a wire
goes into names each of its pins**, driven by one table (`HDR_PINS` in
`gen/mkpcb.py`) and the real pad positions:

| Side | Used by | Where the names go |
|---|---|---|
| `T` / `B` | pins running across the board | standing up above / hanging below the header |
| `L` / `R` | pins running down the board | flat, beside the pin |
| `LR` | the two 2x3 ISP headers | odd pins to the left, even pins to the right |
| `ROWR` | JP3, JP4 shorting blocks | one name per row, to the right |

Each connector's title is centred on the connector, just beyond its names,
so the band reads as one object. Two-pin shorting jumpers get the name of the decision instead
(`LED PWR`, `R/W = GND`, `BACKLIGHT`): both holes are the same decision, so a
name per pin would say nothing. Headers whose every pin is one net — the four
rail breakouts `J9`-`J12` — keep a single caption.

That band is reserved *before* anything flows into the module, because
placement runs long before the silkscreen is drawn, and the designator of a
connector that names its pins is pushed to the far side of its body. Several
parts moved to make room: the two crystals' load caps now flank their crystal
instead of sitting below it, `J6` moved beside the port headers, and `J39`
moved up off the servo row.

The board title is a boxed title block in the largest clear rectangle on the
board — 66 x 36 mm in the display bay, below the LCD breakouts. The board
itself is bigger than A4, so the page is **A2**: on A4 KiCad drew its own
sheet frame and title block straight across the EXTERNAL I/O module.

The Yale Engineering mark sits in the sixth slot of the bus grid — five bus
blocks fit in it, not six, which leaves the largest clear rectangle inside
any module frame. It is 25.5 mm wide, drawn as three filled silkscreen
polygons (the Y and the two halves of the slash, which the hairline splits),
48 points in all.

`gen/silkcheck.py` checks the result by machine — every silk text against
every other one and against every courtyard — and must report 0.

### Hand edits

The generator is the source of truth for this board, so an edit made in
Pcbnew has to be written back into it or the next run wipes it. `HAND_MOVES`
in `gen/mkpcb.py` holds clusters dragged by hand, as the offset they were
dragged by rather than as absolute positions, so a cluster keeps its nudge
if its module is ever re-laid. The moves are applied last, after both the
pinned placements and the flow, and everything computed from a footprint
position — pin names, LED digits, designators — follows automatically.

### Stackup

| Layer | Carries |
|---|---|
| F.Cu | signal, plus ground pour in whatever the router leaves |
| In1.Cu | solid ground plane |
| In2.Cu | solid +5 V plane |
| B.Cu | signal, plus ground pour |

Four layers rather than two because 190 of the board's 1363 pads are ground
and another 93 are +5 V. On two layers that power tree would own most of the
free copper before a single signal was routed; on four it is two pours and a
via per pad, and the signal router starts with 676 connections instead of
1027. Both inner layers are declared as power layers, so the Specctra export
tells the autorouter not to put signal on them.

Every *through-hole* power pad reaches its plane by passing through it.
Every *surface-mount* one gets a dedicated via: `plane_vias()` in
`gen/mkpcb.py` walks all 179 of them, finds the nearest point that clears
every neighbouring pad and via by 0.2 mm, drops an 0.8/0.4 mm via there and
joins it to the pad with a 0.5 mm stub. 161 of them land first time; the
remaining 18 are pads on a part that already has another via on the same net
a millimetre away, and the router picks those up.

Those stubs do not survive the Specctra round trip — KiCad's session import
replaces every track on the board — so `gen/fixup.py cut` puts back the ones
there is still room for and drills out the rest, which by then are vias with
nothing on either end. On the routed board the ground plane carries
72 586 mm² of copper and the +5 V plane 72 337 mm², with another 49 430 mm²
of ground pour on F.Cu and 51 403 mm² on B.Cu.

The outer pours are what connects most ground pads, so KiCad's rule of two
thermal spokes per pad is relaxed to one in the project's design settings:
ground current travels on the In1 plane, which every ground pad reaches
through its own via, and a handful of crowded pads can only get one spoke
out into the outer pour.

The two relay corners (258–299.4 x 199–221 and 258–299.4 x 224.3–245) are
rule areas on all four layers: no copper pour, because the contact nets are
in the `Relay` class at 1.0 mm clearance and a plane poured to 0.3 mm of a
contact pin would break that on four layers at once. Tracks and vias may
still pass, so the coil drive gets in.

### Net classes

In the `.kicad_pro`, assigned by net-name pattern, so routing picks up the
right width automatically:

| Class | Track | Clearance | Via | Nets |
|---|---|---|---|---|
| Relay | 1.50 mm | 1.00 mm | 1.2 / 0.6 mm | `Net-(J31-*`, `Net-(J32-*` (relay contacts) |
| Actuator | 1.20 mm | 0.15 mm | 1.2 / 0.6 mm | `+5VP` `RLY_V` `MOT_V` `SRV_V` `VBUS_PD` `VIN_PWR` |
| Power | 0.80 mm | 0.15 mm | 1.0 / 0.5 mm | `+5V` `GND` `USB_5V` `+3V3` |
| USB | 0.40 mm | 0.15 mm | 0.7 / 0.35 mm | `USB_D+` `USB_D-` (0.4 / 0.2 diff pair) |
| Default | 0.30 mm | 0.15 mm | 0.7 / 0.35 mm | everything else |

1.2 mm carries 2 A on 1 oz copper with a ~10 C rise, which is the per-branch
PPTC rating; 0.8 mm covers the logic rail with margin. The relay class is about
isolation, not current: 1 mm clearance plus a pair of routed slots under each
relay between the coil pins and the contact pins.

Clearances are 0.15 mm because a netclass clearance also applies *between two
pads of the same part*: the LSM6DSO LGA has 0.15 mm between its own lands and
the USB-C receptacle 0.2 mm between its own pads. Minimum drill is 0.3 mm — the
0.2 mm thermal vias in KiCad's TPS54340 and DRV8833 PowerPAD footprints are
opened to 0.3 mm (0.6 mm pad, 0.15 mm annular ring) by the generator, because
0.2 mm drills are a surcharge at most fabs and the thermal path is unchanged.

**DRC: 0 violations** other than five intentional courtyard overlaps — each
bus block's 2x8 and 1x8 headers butt at exactly 0.1 in so the three rows read
as one 3x8 field. The 499 unconnected items are the point: nothing is routed
yet.

### Shunts

40 shunt positions on the bus fields (any bit to P0 or to P2) and 65 on the
patch matrix. A sensible kit is ~40 of 0.1 in shorting jumpers (Sullins
QPC02SXGN-RC, DigiKey S9337-ND). They are not schematic symbols, so they are
not on the BOM.

## Regenerating

The schematic is generated, not hand-drawn, so edits are reproducible:

```
cd gen
python3 build.py                       # rewrite every .kicad_sch and the .kicad_pro
./render.sh <sheetname> [zoom]         # build + render one sheet
python3 schcheck.py                    # in-process geometry check, must be 0
python3 collide.py                     # text on a part, a lead, a flag or a box line
python3 tbcheck.py                     # nothing drawn in the title-block corner
python3 netcheck.py ../8051_DevBoard_V2.kicad_sch
python3 runcheck.py ../build/v2.pdf    # text on wires, text on text, margins
python3 fieldaudit.py                  # every part has MPN/datasheet/order link
python3 fpaudit.py                     # every footprint resolves, 3D model present
```

The silkscreen logo is traced from artwork once and then lives as polygon
data, so a normal build needs neither the image nor numpy:

```
build/venv/bin/python gen/mklogo.py art.png gen/logo_yale.py "Yale Engineering mark"
```

and, on the board:

```
<kicad-python> gen/silkcheck.py        # silk on silk, silk on a courtyard, must be 0
<kicad-python> gen/pcbreport.py        # stackup, pour area, track length, vias
```

Note that `silkcheck.py` measures text against part bodies, which is what goes
wrong by hand; KiCad's own silk clearance check also catches silk *graphics*
crossing each other, so run DRC too before believing the silkscreen is clean.

Once the board is routed, a silkscreen change must not go through `mkpcb.py`,
because rebuilding throws the routing away. `gen/silkpatch.py` replays the
generator's silkscreen edits - the logo's size, the servo pin names, the frame
gaps the relay terminals need - onto the routed board instead. It touches no
copper, no footprint and no pad, and each step checks for the old state first,
so running it twice changes nothing:

```
<kicad-python> gen/silkpatch.py [old-logo-width-mm]
```

Everything it does is also in `mkpcb.py`, so a from-scratch rebuild produces
the same silkscreen without it.

The board is generated too, but by KiCad's own bundled Python so it can use the
`pcbnew` API rather than writing S-expressions by hand:

```
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen/mkpcb.py
```

Re-running it rebuilds the board from scratch, so **hand edits in Pcbnew will
be overwritten** — change the generator instead.

Routing is the second stage and does *not* get thrown away by it, because it
is a separate script that reads the board back in:

```
FREEROUTING=/path/to/freerouting-cli \
  <kicad-python> gen/route.py [passes] [optimiser-passes]
```

`gen/route.py` copies the board into `backups/`, exports a Specctra `.dsn`,
hands it to [Freerouting](https://github.com/freerouting/freerouting) (not
part of KiCad — install it separately, and the script turns its telemetry
off before handing it the board), reads the `.ses` back, pours ground on
F.Cu and B.Cu, drops a 14 mm grid of ground stitching vias, refills every
zone and writes the canonical board file. `build/route/` keeps the `.dsn`
and `.ses` so a run can be inspected or repeated, and `gen/route.py finish`
completes the pipeline from an existing `.ses` if the router run was
interrupted. Re-running `mkpcb.py` discards the traces; re-running
`route.py` after that puts them back.

The two relay rule areas are stripped out of the `.dsn` on the two signal
layers before Freerouting sees them: KiCad writes any rule area as a plain
keepout, which would also stop the router laying the relay coil drive,
and inside KiCad they only ever meant "no copper pour".

Fourteen autoroute passes took it from 760 unrouted connections to 13, with
no violations of its own. The last thirteen, and the mess the Specctra round
trip leaves behind, are the third stage:

```
<kicad-python> gen/fixup.py cut --thin     # once, straight after routing
kicad-cli pcb drc ... -o build/drc.json
<kicad-python> gen/fixup.py                # repeat until it closes nothing
```

`gen/fixup.py` reads `build/drc.json` and works on what DRC actually found,
so the two modes alternate with a DRC run between them. `cut` removes
copper — plane vias the session import stranded, duplicate holes, stubs that
missed their pad, and (with `--thin`, which is a one-shot) the ground the
autorouter routed on the outer layers, which the pour does better and which
fences fine-pitch parts in. The default mode adds copper: it gives a pad
that the pour cannot reach its own via, and routes whatever is left with
`gen/maze.py`, a two-layer grid router that works at 0.1 mm against the real
pad outlines. Signals go first, because a ground pin only ever needs a via
and will take whatever room is left, while a pin escaping a 0.5 mm pitch
package has exactly one corridor.

`gen/fixup.py rip <ref> <mm> [net ...]` throws the routing around one part
away so it can be done again in a different order — which is what it took to
get the IMU's ground pins and its I²C clock out of an LGA-14 whose interior
has room for exactly one via.

The result is **every one of the 760 connections routed**: 4607 track
segments, 33.8 m of copper (20.0 m on F.Cu, 13.8 m on B.Cu) and 714 vias,
with DRC reporting nothing but the five intentional bus-pair courtyard
overlaps and no schematic-parity errors.

The last connection to close was the DRV8833's motor supply. Its pin sits in
the middle of an HTSSOP-16 right-hand row, and the escapes of the two pins
either side of it - one of them a via nearly as wide as the 0.65 mm pitch -
had walled it in, leaving a 0.44 mm corridor where 0.6 mm was needed. `rip`
threw those two escapes away, `ROUTE_FIRST` gave the supply the corridor
first, and the pins that had been in its way then found their own way out.
Order is the whole trick: in a pin field, whichever net routes first wins,
so the one with nowhere else to go has to go first.

* `gen/mkpcb.py` — floorplan, per-module placement, silkscreen, net classes,
  inner planes, plane vias.
* `gen/route.py` — Specctra round trip through Freerouting, then outer pour
  and ground stitching.
* `gen/fixup.py` — post-route repair: strips what the round trip stranded,
  taps pads onto their plane, hand-routes the leftovers, trims dangling tails.
* `gen/maze.py` — the two-layer grid router `fixup.py` routes with.
* `gen/silkpatch.py` — replays `mkpcb.py`'s silkscreen changes onto a routed
  board, so a label fix does not cost a reroute.
* `gen/paritypatch.py` — completes each footprint's library id and carries
  every symbol field onto it, so DRC's schematic-parity check can match the
  board to the schematic. `mkpcb.py` now does the same from scratch.
* `gen/fidpatch.py` — adds (or re-seats) the three fiducials on a routed board,
  idempotent; the positions live in `mkpcb.FIDUCIALS`.
* `gen/fab.sh` — every fabrication and assembly output, in one deterministic
  run, into `build/fab/`.

* `gen/pcblib.py` — `pcbnew` wrapper: courtyard-centre and edge-flush placement,
  net assignment (including multi-pad thermal pads), drill clean-up, overlap and
  off-board checks.
* `gen/place_lib.py` — the placer. Parts that have to be somewhere specific are
  placed by hand; everything else is *flowed*: the module frame is scanned for
  free space, and the candidate slots are tried nearest-first to the point where
  the part's schematic neighbours ended up. That is why the decoupling lands
  beside its IC rather than in a row at the top of the module — a netlist cannot
  say which IC a 100 nF cap belongs to, but the schematic can, because that is
  where it is drawn.
* Silkscreen is drawn after placement, so every caption reserves its space as a
  keep-out first, and a final pass re-sites any reference designator that would
  land on a neighbour.

What the generator guarantees on every run, and prints:

```
placement clean: no overlaps, nothing off-board, all pads netted
```

## Fabrication outputs

```
gen/fab.sh
```

writes, under `build/fab/`:

| Directory | Contents |
|---|---|
| `gerbers/` | the four copper layers, both masks, both pastes, both legends, the profile, both assembly drawings, a `.gbrjob`, and Excellon PTH and NPTH drills (mm, absolute origin) with drill maps |
| `assembly/` | KiCad and JLCPCB-format position files; the full BOM and the JLCPCB BOM |
| `docs/` | the schematic as PDF, every layer as a multipage PDF, and the board as STEP |

and, under `build/mfg/`, the two order packages:

| Directory | Contents |
|---|---|
| `jlcpcb/` | the gerber + drill zip for the PCB order; a JLCPCB BOM (Comment / Designator / Footprint / LCSC Part #) and placement file (Designator / Mid X / Mid Y / Layer / Rotation, mm from the board's bottom-left corner) covering every part with an LCSC number - all 54 surface-mount lines, 204 parts, top side; `ORDER.txt` with the board parameters to type into the order form |
| `digikey/` | `…-digikey-handfit.csv`: everything JLCPCB does not fit - the 123 through-hole parts and U1's socket, 24 lines, quantities for one board; `…-digikey-full.csv`: the whole board for building one without JLCPCB assembly (the four LCSC-only lines carry their DigiKey equivalent as the manufacturer part number); the schematic PDF; `ORDER.txt` |

`gen/mfgpack.py` builds both from kicad-cli's per-reference BOM export and
the position export, so nothing in them is typed by hand: a part number
changes in the schematic (`gen/common.py` and friends) and the lists follow.
Breakaway header strips (Sullins PRPC040 / PREC020) are counted by pin
positions needed, not one strip per header. Shorting jumpers are not
schematic parts and are called out in the DigiKey `ORDER.txt` instead.

What the order form has to say, because the files do not: 4 layers, 1.6 mm,
1 oz outer copper, green mask; any finish. The smallest drill is 0.3 mm, the
smallest track and clearance 0.2 / 0.15 mm, and the four routed isolation
slots under the relays are 2 mm wide - all comfortably inside any 4-layer
service's standard capability. Solder mask expansion is left at zero so the
fab applies its own; the 0.5 mm-pitch parts (U10, U22) leave 0.15 mm between
pads, which is under most fabs' minimum mask dam, so expect those two to be
windowed rather than dammed. That is normal for a QFN and an LGA.

Three fiducials (FID1-3, 1 mm copper in a 2 mm mask window) sit at board
(12, 6.5), (12.5, 259) and (294, 252.5) mm - an asymmetric triangle, each at
least 6 mm in from the edge and 2.5 mm from anything else, with the plane held
1 mm off the dot. They are board-only footprints: no symbol, not in the BOM,
not in the position file. The top-right corner is under the LCD, which is why
the third one is bottom-right.

The DRC run that gates a release is the strict one, with zones refilled and
schematic parity on:

```
kicad-cli pcb drc --severity-error --severity-warning --refill-zones --schematic-parity ...
```

Its expected output is in `docs/BOM_NOTES.md`: the five bus-pair courtyard
overlaps, the twelve footprints the generator deliberately edits, and four
notes about LCD1's no-connect backlight pins. Nothing else.

## Parts data

Every placed symbol carries `MPN`, `Manufacturer`, `DigiKey`, `PartDesc`,
`Datasheet` and `Order` (a DigiKey keyword-search URL, which resolves to the
product page without hard-coding a product id). Every surface-mount part also
carries `LCSC`. Those seven fields are copied into the board as hidden
footprint fields as well, so the part number and the order link travel with
the layout and the fab outputs. The only exceptions are `TP1`-`TP4` and
`MH1`-`MH6`, which are bare copper features, not orderable parts.

All 54 surface-mount lines were checked against a live LCSC stock listing on
2026-12-08 — order code, manufacturer part number, manufacturer and stock all
agree. Ten parts were substituted to get there; `docs/BOM_NOTES.md` lists each
one, what it cost electrically, and the three ICs that are thin at LCSC and
should be bought from DigiKey instead.

See `docs/BOM_NOTES.md` for supply risk and second sources.

## Known items

* The routing around `U22` (LSM6DSO, LGA-14 on 0.5 mm pitch) is tight by
  construction: the inside of the package has room for exactly one via, and
  two nets wanted it. The I²C clock has it; the two ground pins are bridged
  to each other and taken the long way round to pin 1. If that part ever
  moves, give it a millimetre more clearance on every side and the pocket
  routes itself.
* `U1` is a DIP-40 socket footprint; the socket is a separate BOM line.
* The `PORT 1` and `PORT 3` titles above J1 and J3 were dragged in the editor
  to sit level with `PORT 0` and `PORT 2`, then shifted 0.6 mm left so
  `PORT 1` clears the `P1.5 MOSI` label (`gen/silkcheck.py` reports 0).
  `gen/mkpcb.py` still draws them 4.3 mm higher; a rebuild puts them back.
* The relay isolation slots are two short routed slots per relay with a bridge
  left between them for the COM track. They lengthen the creepage path; they do
  not isolate the two sides, because the G5LE's COM pin sits on the coil side of
  the package. The contacts are rated and labelled <= 30 V DC / 24 V AC.
* `libs/8051_DevBoard_V2.pretty/NHD-0216K1Z` is the LCD. KiCad's stock
  `Display_Character:LCD-016N002L` symbol is right but its footprint is the
  122 x 44 mm variant of a 16x2 module, and a plain 1x16 header - which is what
  rev B used at first - tells the board nothing about the 80 x 36 x 13.5 mm
  block sitting on top of it. The project footprint is `Display:WC1602A`
  (dimensionally identical to the Newhaven part: 80.0 x 36.0, pin 1 8.0 mm from
  the left edge and 2.5 mm from the top, holes on 75 x 31) with the four
  mounting holes changed from 2.5 mm plated to 2.7 mm non-plated, so an M2.5
  screw passes and no unconnected copper sits under a metal standoff. It keeps
  the stock `Display.3dshapes/WC1602A.step` body.
* `libs/PTC_Radial_D13.0mm_W3.1mm_P5.08mm` is left over from rev A, which used a
  radial PPTC. Rev B uses 1812 SMD fuses (`F1`, `F10`-`F13`) and nothing
  references the custom footprint any more.
* KiCad 10 ships no STEP for `Fuse:Fuse_1812_4532Metric`; the generator
  substitutes the 1812 resistor body so the 3D view and the interference check
  are complete.
* The 1812 PPTC fuses borrow `R_1812_4532Metric.step` for their 3D body,
  which is the right size and the wrong colour.
