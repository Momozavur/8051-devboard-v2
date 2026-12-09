# 5 V / 3 A actuator rail - TPS54340 design worksheet

Equations and their numbers are from **TI SLVSBK0D (TPS54340), Oct 2012, rev.
March 2017**, section 8.2.1.2, read 2026-12-08 from
<https://www.ti.com/lit/ds/symlink/tps54340.pdf>. Equation numbers below are
the datasheet's own.

## Operating point

| | |
|---|---|
| Vin | 9 V / 12 V / 15 V from the PD sink, or 7-24 V from the barrel jack |
| Vin(max) used for sizing | 24 V |
| Vout | 5.00 V |
| Iout(max) | 3.0 A |
| fsw | 405 kHz |
| Vref | 0.800 V |

## Switching frequency - RT (eq. 27)

    RT (k) = 101756 / fsw(kHz)^1.008 = 101756 / 400^1.008 = 242.6 k

**R_RT = 240 k, 1%** -> fsw = 405 kHz.  243 k is the exact E96 answer but
sits at double figures of stock everywhere; 240 k is an E24 value held in the
tens of thousands and moves the switching frequency by 1.2 %.  405 kHz keeps
the minimum on-time honest at the 24 V corner (D = 0.21 -> ton = 514 ns,
against a 135 ns limit) while costing less switching loss than the 600 kHz
the datasheet example uses.

## Output inductor (eq. 28-31)

    L(min) = (Vin_max - Vout)/(Iout x Kind) x Vout/(Vin_max x fsw)
           = (24-5)/(3.0 x 0.3) x 5/(24 x 405k) = 10.9 uH

**L1 = 10 uH** (Coilcraft XAL6060-103MEC). 10 uH rather than 12 uH gives
Kind = 0.33 and a quicker recovery from a motor inrush step; the cost is
40 mA more ripple.

    I_ripple @24V = 5 x (24-5) / (24 x 10u x 405k)        = 0.98 A
    I_ripple @15V = 5 x (15-5) / (15 x 10u x 405k)        = 0.82 A
    IL(rms)       = sqrt(3.0^2 + 0.98^2/12)               = 3.01 A
    IL(peak)      = 3.0 + 0.98/2                          = 3.49 A

XAL6060-103MEC: Isat 7.6 A, Irms 5.0 A, DCR 27 mohm.  The datasheet asks for
Isat at or above the switch current limit, nominally 5.5 A - satisfied.  The
6060 replaced the 7030 because LCSC stocks it and not the 7030-103; it is the
same family, a smaller footprint and 7 mohm less copper.

## Output capacitance (eq. 32-35)

    transient, 1.5 A step, dVout = 100 mV:
        Cout > 2 x 1.5 / (400k x 0.1)        = 75 uF
    ripple, Vo_ripple = 25 mV (0.5% of 5 V):
        Cout > 1/(8 x 400k) x (0.99/0.025)   = 12.4 uF
    ESR:
        Resr < 25 mV / 0.99 A                = 25 mohm

**C = 4 x 22 uF 25 V X5R 1210** (about 44 uF after dc-bias derating at 5 V)
**plus 470 uF 25 V electrolytic** on the actuator rail. The electrolytic
covers the 75 uF transient figure and the inrush of a servo or a stalling
motor; the ceramics cover ripple and ESR.

## Catch diode (eq. 37)

**D = B560C-13-F**, 5 A / 60 V SMC - the part the datasheet picks for this
design point. Worst-case conduction, at the 24 V corner:

    duty(off) = 1 - 5/24 = 0.79;  Id(avg) = 3.0 x 0.79 = 2.37 A
    P ~ 2.37 A x 0.6 V = 1.4 W

Needs a copper pour on the cathode. On the normal 9-15 V PD input the figure
drops to 0.6-1.0 W.

## Feedback divider (eq. 3)

    Vout = 0.8 x (1 + Rhi/Rlo);  Rlo = 10 k  ->  Rhi = 52.5 k

**Rhi = 52.3 k, Rlo = 10 k, both 1%** -> Vout = 4.984 V, 0.3 % low.  The
exact pair 53.6 k / 10.2 k was ten and three pieces in stock; 52.3 k / 10 k
are held in the thousands and millions.  A 0.3 % error on a rail whose load
is relays and motors is not worth a single-source resistor.

## UVLO on EN (eq. 40, 41), target 7.0 V start / 6.0 V stop

    R_UVLO1 = (7.0 - 6.0) / 3.4 uA                        = 294 k
    R_UVLO2 = 1.2 / ((7.0 - 1.2)/294k + 1.2 uA)           = 57.3 k

**R_UVLO1 = 294 k, R_UVLO2 = 57.6 k.** Deliberate: if the PD contract fails
and VBUS sits at 5 V, the buck never starts, so the actuator rail stays dead
instead of browning out halfway. A 7 V or better barrel-jack supply starts it.

## Compensation (eq. 44-51), Cout(derated) = 44 uF, Resr = 3 mohm

    fp(mod) = 3.0 / (2*pi*5*44u)                          = 2171 Hz
    fz(mod) = 1 / (2*pi*0.003*44u)                        = 1.21 MHz
    fco     = min( sqrt(2171 x 1.21M), sqrt(2171 x 202k) ) = 21.0 kHz
    Rcomp   = (2*pi*21.0k*44u/12) x (5.0/(0.8 x 350u))     = 8.63 k
    Czero   = 1 / (2*pi*8200*2171)                         = 8.9 nF
    Cpole   = max( 44u*0.003/8200, 1/(8200*405k*pi) )      = 96 pF

**Rcomp = 8.2 k, Czero = 8.2 nF, Cpole = 100 pF.**  8.45 k was out of stock
at LCSC; 8.2 k pulls the crossover back to 19.9 kHz, still a decade under
fsw/2, and puts the compensation zero at 2.37 kHz against fp(mod) 2.17 kHz -
just above the modulator pole, which is where it belongs.

## Input side

**3 x 10 uF 50 V X7R 1210 + 100 nF + 100 uF 50 V electrolytic.** 50 V parts,
not 25 V: the barrel jack is specified to 24 V and ceramic dc-bias derating
at 24 V on a 25 V part would be severe.

    Icin(rms) = Iout x sqrt(D(1-D)), worst case at D = 0.5  = 1.5 A

**Boot capacitor: 100 nF 25 V X7R** between BOOT and SW, as required.

## What is NOT designed here

Thermal. At 24 V in, 3 A out, conduction plus switching loss in the IC is
roughly 0.6 W; the SO PowerPAD-8 needs its thermal pad soldered down to a
poured plane with vias. The layout must honour that.
