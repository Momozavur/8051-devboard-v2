# USB-C PD sink configuration (CYPD3177-24LQXQ)

Every number here is quoted from **Infineon EZ-PD BCR datasheet 002-25383 Rev. *C,
2024-09-18**, Tables 1-4 and Figure 3, read 2026-12-08 from
<https://www.infineon.com/assets/row/public/documents/30/49/infineon-cypd3177-24lqxq-datasheet-en.pdf>.
Nothing is from memory. Re-check against the datasheet revision shipped with
the parts before fabrication.

## Table 2 - VBUS_MIN (pin 1) and VBUS_MAX (pin 2)

Resistor divider from the pin to VDDD (pin 23, the internal 3.3 V regulator
output) and to GND.

| Voltage requested | ratio of VDDD | pull-up (k) | pull-down (k) |
|---|---|---|---|
| 5 V  | 0/6   | open | 0 (short to GND) |
| 9 V  | 1/6   | 5.1  | 1    |
| 12 V | 2/6   | 5.1  | 2.4  |
| 15 V | 3/6   | 5.1  | 5.1  |
| 19 V | 4/6   | 5.1  | 10   |
| 20 V | >=5/6 | 0 (short to VDDD) | open |

## Table 3 - ISNK_COARSE (pin 5)

| Current | ratio | pull-up (k) | pull-down (k) |
|---|---|---|---|
| 0 A | 0/6 | open | 0 |
| 1 A | 1/6 | 5.1 | 1 |
| 2 A | 2/6 | 5.1 | 2.4 |
| 3 A | 3/6 | 5.1 | 5.1 |
| 4 A | 4/6 | 5.1 | 10 |
| 5 A | >=5/6 | 0 | open |

## Table 4 - ISNK_FINE (pin 6)

| Adder | ratio | pull-up (k) | pull-down (k) |
|---|---|---|---|
| +0 mA   | 0/6 | open | 0 |
| +250 mA | 1/6 | 5.1 | 1 |
| +500 mA | 2/6 | 5.1 | 2.4 |
| +750 mA | 3/6 | 5.1 | 5.1 |
| +900 mA | >=4/6 | 0 | open |

Requested current = ISNK_COARSE + ISNK_FINE.

## What this board asks for

| Setting | Value | pull-up | pull-down |
|---|---|---|---|
| VBUS_MIN | 9 V  | R101 5.1k | R102 1k   |
| VBUS_MAX | 15 V | R103 5.1k | R104 5.1k |
| ISNK_COARSE | 2 A | R105 5.1k | R106 2.4k |
| ISNK_FINE | +0 mA | open (DNP) | R108 0R to GND |

**Why 9-15 V at 2 A and not 20 V at 3 A.** The BCR takes the highest PDO inside
the window, so a 15 V charger gives 30 W and a 9 V-only charger still gives
18 W. Asking for 3 A would make most 20-30 W chargers fail the contract
outright and fall back to 5 V; 2 A is satisfied by essentially every PD
charger that offers 9 V at all (9 V / 2.22 A is the standard 20 W PDO).
30 W in, through the buck at ~90%, is about 5 A at 5 V - more than the
TPS54340's 3.5 A, so the buck, not the charger, sets the board's limit.

## Pin treatment in standalone (no I2C host) mode

Quoted from Table 1 and Figure 3:

| Pin | Name | This board |
|---|---|---|
| 3  | VBUS_FET_EN | PFET gate driver output. 1k series to the gate of the back-to-back PFET pair; 49.9k gate-to-source pull-up. |
| 4  | SAFE_PWR_EN | PFET gate driver, asserted only when negotiation fails and the part falls back to 5 V. **Left unconnected** - on failure this board simply does not power the actuator rail. |
| 7  | HPI_INT | unconnected |
| 8  | GPIO_1 | unconnected |
| 9  | FAULT | driven HIGH on fault. 1k series -> red LED -> GND, and a tap to shunt header JP_PDF. |
| 10 | FLIP | open-drain, needs a pull-up. Datasheet: pull-up <=4.7k sets the UFP VDO data-capability bit to 1; **50k sets it to 0**. This port is power-only, so 49.9k to 3.3 V. |
| 11 | VDC_OUT | "Connect this pin to the output of the PFETs controlled by VBUS_FET_EN" - required for output monitoring, not optional. |
| 12, 13 | HPI_SDA, HPI_SCL | brought to a 2-pin shunt header each, onto the 3V3 I2C bus. Off by default: the BCR is powered from VBUS_IN, so with the PD port unplugged its I/O pins are unpowered and would load the bus. |
| 16, 17 | D-, D+ | "Leave this pin unconnected" |
| 18 | VBUS_IN | USB-C VBUS. 10 uF + 100 nF, 10k bleed to GND. |
| 19, 22 | GND, VSS | ground; VSS goes to the Type-C shell ground |
| 20, 21 | DNU1, DNU2 | "Leave this pin unconnected" |
| 23 | VDDD | internal 3.3 V reg out. "Connect 1 uF and 2x 100-nF capacitors". Feeds the four config dividers and the FLIP pull-up only - not the board 3V3 rail. |
| 24 | VCCD | internal 1.8 V reg out. "Connect a 1-uF decoupling capacitor" |
| EPAD | - | ground |

The exposed-pad size is given only as a drawing in the datasheet, not as text.
The land pattern used is KiCad's generic
`QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm`, which is the JEDEC-typical pad for a
4x4 24-QFN. **Confirm against the Infineon package drawing before fab.**
