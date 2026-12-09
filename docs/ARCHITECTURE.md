# 8051 Dev Board V2 — Rev B architecture

Rev A: patch-wire trainer, through-hole, 8 blocks.
Rev B: SMD, shunt-jumper bus interconnect, mechatronics blocks, 15 sheets.

As built: 335 components, 351 nets, A3 sheets, KiCad 10.

## 1. Interconnect: port buses + 2-pin shunts

Peripherals are connected with ordinary PC-style 2-pin shorting jumpers, not
patch wire. Nothing on the peripheral sheets owns a port pin; every signal
ends in a global label that reappears next to a jumper on sheet 6 or 7.

**Wide blocks (8-bit) — sheet 6, `bus`**

A 2x8 header plus a 1x8 header, one 0.1 in step below it:

    row 1  . . . . . . . .   P0 bus          (2x8 odd  pins)
    row 2  . . . . . . . .   block signals   (2x8 even pins)
    row 3  . . . . . . . .   P2 bus          (1x8)

Three useful positions per bit:

| shunt | effect |
|---|---|
| across the 2x8 | block bit -> P0 |
| 2x8 bottom row to the 1x8 | block bit -> P2 |
| none | bit free, reachable with a patch wire |

On the layout the three rows sit on one continuous 0.1 in grid, so the pair
reads as a single 3x8 field even though it is two stock parts.

| Block | 2x8 | 1x8 |
|---|---|---|
| LED bank | JP40 | JP41 |
| DIP switch | JP42 | JP43 |
| 7-segment data | JP44 | JP45 |
| LCD data | JP46 | JP47 |
| 4x4 keypad | JP48 | JP49 |

**Narrow blocks — sheet 7, `patch`**

Two shapes of 2xN header:

* *pairwise* — row A pin k is a port pin, row B pin k is a peripheral signal;
  a shunt across the pair connects them.
* *selector* — every row A pin in a group is the same node (an interrupt or a
  timer input), row B offers N candidate sources. One shunt picks the source;
  two shunts wire-OR two open-drain sources, which is legal and occasionally
  what you want.

| Header | Kind | Contents |
|---|---|---|
| JP50 | pairwise | P1 bus services: ADC_CS, DAC_CS, I2C, buzzer, SPI |
| JP51 | pairwise | display control: digit selects, LCD RS/RW/E, EXT_DIO |
| JP52 | pairwise | auxiliary sink drive: AUX1..6_IN, MOT_SLEEP, US_TRIG |
| JP53 | pairwise | actuator drive: SRV1..4, MOT_AIN/BIN, RLY1/2_DRV |
| JP54 | selector | INT0 / INT1 source, 8 candidates each |
| JP55 | selector | T0 / T1 counter source, 4 candidates each |
| JP56 | pairwise | ADC channel source: NTC, photo, DAC_A/B, EXT_AIN, VIN_SENSE |

The four 1x8 port headers from Rev A stay, for patch wire and scope probes.

## 2. Port pin map

P1 is reserved for bus services so the 8-bit blocks never fight it. Every
row below is a *default*, not copper: it is the jumper you are expected to
fit, and any of them can be left out.

| Pin | Function | Where |
|---|---|---|
| P0.0-P0.7 | wide bus A | JP40/42/44/46/48 top row, and JP52 |
| P1.0 | ADC_CS | MCP3208 |
| P1.1 | DAC_CS | MCP4922 |
| P1.2 | I2C_SDA | 5 V side of the level shifter |
| P1.3 | I2C_SCL | 5 V side of the level shifter |
| P1.4 | BUZZ | |
| P1.5 | SPI_MOSI | shared with ISP, isolated by JP3 |
| P1.6 | SPI_MISO | shared with ISP |
| P1.7 | SPI_SCK | shared with ISP |
| P2.0-P2.7 | wide bus B | JP4x bottom row, JP51, JP53 |
| P3.0 | RXD | USB console |
| P3.1 | TXD | USB console |
| P3.2 | INT0 | JP54 group A |
| P3.3 | INT1 | JP54 group B |
| P3.4 | T0 | JP55 group A |
| P3.5 | T1 | JP55 group B |
| P3.6 | out | RLY1_DRV |
| P3.7 | out | RLY2_DRV |

Demand is far beyond 32 I/O. That is intentional: shunts mean only the blocks
for today's lab are connected, and contention is visible on the board.

## 3. Power

    USB-C (J4) --> CYPD3177 PD sink --> VBUS_PD 9 V @ 2 A --+
                                                            +--> TPS54340 buck --> +5VP  3 A
    Barrel jack (J8) 9-15 V --> reverse-protect diode ------+

    USB-C (J7, data) --> F1 1.1 A PPTC --> USB_5V --> +5V logic
    +5V --> AP2112K-3.3 (U12) --> +3V3   (sensors only)

* Two USB-C sockets, deliberately. **J4** is power only (PD sink, no data);
  **J7** is program/console (data + 5 V logic). A laptop can hold the console
  open while a charger runs the motors.
* No PD charger and no jack: the trigger stays at 5 V, the buck does not run,
  and the board lives on USB_5V at 500 mA. Logic and programming work; the
  actuator rail stays dead. Intentional.
* R113 is a 0 R link between the CYPD3177 VDC_OUT and VBUS_PD. It is the
  documented cut point if pass FETs are ever fitted, and it also keeps the
  symbol's `Output` pin off the same net as the PWR_FLAG.
* CC1/CC2 are divided into spare MCP3208 channels, so the advertised source
  current can be read in software.
* Each actuator branch has its own PPTC off +5VP: F11 1.1 A relays,
  F12 2.0 A motors, F13 2.0 A servos.

Budget: logic ~400 mA, leaving ~2.6 A. Two servos plus one motor is fine;
four stalled servos plus two stalled motors is not. The per-branch PPTCs are
what actually enforce it; the silkscreen carries the relay contact rating,
which is the one a student can get wrong dangerously.

## 4. Sheets

| # | Sheet | Contents |
|---|---|---|
| 1 | root | sheet index |
| 2 | power | J4 PD inlet, CYPD3177, barrel jack, mounting holes |
| 3 | rails | TPS54340 buck, +5VP, AP2112K +3V3 |
| 4 | usbprog | ATmega32U4 bridge, ISP path, console path, J7 inlet, J14 ISP |
| 5 | mcu | AT89S52, crystal, reset, EA jumper, port headers |
| 6 | bus | five 2x8 + 1x8 port selectors |
| 7 | patch | JP50..JP56 signal patch matrix |
| 8 | display | LCD, 4-digit 7-segment, digit drivers |
| 9 | userio | LED bank, DIP switch, buzzer, INT buttons |
| 10 | keypad | 4x4 matrix |
| 11 | analog | MCP3208 ADC, pots |
| 12 | dac | MCP4922, MCP6002 buffers, NTC, phototransistor |
| 13 | sensors | I2C level shift, LM75B, DS3231M + CR2032, LSM6DSO |
| 14 | actuators | TBD62083AFG + 2 relays, DRV8833, 4 servo ports |
| 15 | extio | TSOP38238 IR, 2 encoder ports, HC-SR04 port, sensor port |

New in Rev B:

| Block | Part | Rail | Interconnect |
|---|---|---|---|
| Dual 12-bit DAC | MCP4922-E/SL SOIC-14 | +5V | SPI + JP50 |
| DAC output buffers | MCP6002 + 100R | +5V | - |
| Temp, analog | NTCS0805E3103FMT + divider | +5V | JP56 AIN1 |
| Temp, digital | LM75BD,118 SO-8 | +3V3 | I2C, O.S. -> JP54 |
| Light, analog | PT334-6C + 10k | +5V | JP56 AIN2 |
| RTC + backup | DS3231MZ+TRL SO-8 + CR2032 | +3V3 | I2C, 32KHZ -> JP55 |
| IMU | LSM6DSOTR LGA-14 | +3V3 | I2C, INT1/2 -> JP54 |
| I2C level shift | 2x BSS138 + 4x 4.7k | 5V/3V3 | - |
| Relays x2 | Omron G5LE-14 DC5 | RLY_V | JP53 |
| Sink array | TBD62083AFG SOP-18 | RLY_V | JP52, JP53 |
| Motor driver | DRV8833PWPR HTSSOP-16 | MOT_V | JP53 |
| Servo ports x4 | 3-pin + 470 uF + 330R each | SRV_V | JP53 |
| IR receiver | TSOP38238 THT, board edge | +5V | JP54 / JP55 |
| Encoder ports x2 | 4-pin + 10k + 10 nF + 1k | +5V | JP54 / JP55 |
| Rangefinder port | 4-pin HC-SR04 + 330R | +5V | JP52 trig, JP54 echo |
| Sensor port | 6-pin, both rails + 3x 330R | 5V/3V3 | JP51, JP56 |

Relays: mains-rated contacts, isolation slot milled under each, full creepage,
5.08 mm terminals — but rated, labelled and documented <=30 V DC / 24 V AC.

## 5. SMD policy

0805 passives, SOIC/TSSOP/SOT-23 where there is a choice.

Through-hole, deliberately:

| Part | Why |
|---|---|
| AT89S52 (DIP-40 socket) | student-replaceable after a short |
| All connectors, screw terminals, headers | mechanical load |
| Tactile switches, DIP switch, pots | actuated by hand |
| Buzzer, relays, coin cell holder | structural / current |
| 8 indicator LEDs, power + status LEDs | must be visible |
| 7-segment display, LCD module | display |
| TSOP38238 IR receiver | must face out of the board edge |
| PT334-6C phototransistor | must point at the light |
| C140 motor bulk, C145 servo bulk | radial electrolytics |

Everything else is SMD. SMD ICs cannot be socket-swapped, so every pin that
reaches an external connector gets a series resistor.

## 6. Drawing conventions

These are enforced by scripts, not by eye:

* `gen/schcheck.py` — in-process geometry: diagonal wires, dangling ends,
  wire ends landing mid-span without a junction, pins mid-span. Must be 0.
* `gen/cosmetic.py` — renders the PDF and reports text over wires, text over
  text, rotated text and margin violations. Must be 0.
* `gen/collide.py` — the things the PDF cannot see. In the plot a symbol
  body, a pin lead, a label flag and the lettering are all the same stroke
  colour, so `cosmetic.py` cannot tell text-over-part from text-over-text.
  `collide.py` works from the schematic instead and reports a reference or
  value drawn on a part body or on a neighbour's pin lead, a label flag
  crossing another flag or a note, and lettering sitting on a module box
  line. Must be 0.

  It needs text geometry accurate to a few tenths of a millimetre, so none
  of it is guessed:

  * `gen/fontwidths.json` is a per-character advance table fitted by least
    squares to all 19313 text spans in the exported PDF (82 glyphs, mean
    residual 0.005 em). KiCad's stroke font is proportional — `W` is 1.14 em
    and `i` is 0.48 — so one average advance is 20% out either way.
  * A property's effective text angle is the symbol's rotation plus the
    angle written on the property. KiCad normalises that into [0, 180), and
    an effective 180 or 270 comes back as 0 or 90 *with both justifications
    reversed* — which is why a `left`-justified field on a 90-rotated part
    renders right-justified and lands on its own body, while the same field
    on a 270-rotated part does not.
  * A global label's flag starts at the anchor, the lettering starts
    1.13 x size further along, the flag runs 2.81 x size longer than the
    lettering and is 2.0 x size tall. Measured off the plot, not assumed.

  Two cases are deliberately not reported: a flag tip grazing the pin lead
  it names (under 1 mm), and two flags sharing an edge in a 2.54 mm label
  column, which is simply what a dense bus stack looks like.
* `gen/tbcheck.py` — nothing may be drawn in the A3 title-block corner
  (x >= 299.5 mm, y >= 252 mm). KiCad plots the worksheet *under* the
  schematic, so a filled box there hides the title block silently.
* All coordinates land on the 1.27 mm connection grid.
* `(justify center)` is not a KiCad token. Emitting it makes KiCad abandon
  the rest of the file with no error; `gen/ksch.py` filters it out.

## 7. Board layout

300 x 265 mm, 4 layers (F.Cu signal / In1.Cu ground / In2.Cu +5 V / B.Cu
signal), 337 footprints plus three board-only fiducials, six M3 holes. Fully routed: 4607 track segments,
33.8 m of copper and 714 vias, with both inner layers poured solid.
One silkscreened frame per schematic block, in a 3 x 4 grid of modules; the frame table is in
`README.md`. Three rules decide where anything goes:

1. **A module on the board is a sheet in the schematic.** Twelve frames, twelve
   groups. A student reading the schematic is looking at a rectangle on the
   board, and the patch headers of a block sit inside that rectangle.
2. **Anything a cable plugs into is on a board edge, facing out.** Both USB-C
   sockets, the barrel jack, the IR receiver, four servo ports, two motor
   terminals, two relay terminals. The Phoenix MKDS wire entry faces +y at
   rotation 0, so the terminals are at rotation 90 on the right edge and 0 on
   the bottom edge.
3. **Everything else goes next to what it is drawn next to.** The generator
   flows the remaining passives into free space inside the frame, trying slots
   nearest-first to the board position of the part's schematic neighbours.

The jumper fields are the one place where the layout drives the schematic
rather than the other way round: the 2x8 and the 1x8 of each bus block are
butted at exactly 0.1 in so the three rows share one continuous grid and a
shunt can bridge any pair. Their courtyards overlap on purpose, which is the
only DRC violation the board reports.

Relays: two routed slots under each can, between the coil pins and the contact
pins, with a bridge left for the COM track. The G5LE's COM pin is on the coil
side of the package, so a single slot cannot separate the two halves; the pair
lengthens the creepage path instead of pretending to break it. Contacts are on
a 1.5 mm / 1.0 mm clearance net class and labelled <= 30 V DC / 24 V AC.

Clearance is 0.15 mm board-wide because a net class clearance also applies
between two pads of the same part, and the LSM6DSO LGA lands are 0.15 mm apart.
Minimum drill is 0.3 mm: the 0.2 mm thermal vias inside KiCad's TPS54340 and
DRV8833 PowerPAD footprints are opened to 0.3 mm with a 0.6 mm pad.

Routing is a separate stage on purpose: placement, silkscreen, net classes
and 3D models first, so routing starts from a board that already passes DRC,
and so re-running the layout generator never has to be weighed against losing
the traces. `README.md` has the three-stage workflow.

Hand edits made in Pcbnew are written back into the generator as cluster
offsets (`HAND_MOVES`) rather than left in the board file, so the board stays
reproducible and a hand nudge is never silently lost to a rebuild.

Every connector a wire goes into names each of its own pins on the silk,
from one table driven by the real pad positions, and the band those names
occupy is reserved before any passive is flowed into the module. The board
title is a boxed block in the largest clear rectangle on the board, and the
page is A2 so that KiCad's own sheet title block falls outside a 300 x 265 mm
board instead of across it.
