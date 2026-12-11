# What was understood from the schematic

88 parts and 40 nets. Links (jumpers, option headers) count as closed. Parts marked do-not-populate in the schematic are shown as "(not fitted)".

## Ground domains

- Ground and chassis nets: CHASSIS (chassis), PGND (ground), SGND (ground).
- CHASSIS and PGND are bridged by: C3 10n 1kV (capacitor via YCAP), C23 1n 2kV (capacitor via SGCH, YPS), C24 10n 1kV (capacitor via SGCH, YPS), T1 750311591 (magnetic via SGCH), U4 LTV-817S (optocoupler via SGCH).
- CHASSIS and SGND are bridged by: SGCH SGND to chassis (link).
- PGND and SGND are bridged by: C3 10n 1kV (capacitor via SGCH, YCAP), C23 1n 2kV (capacitor via YPS), C24 10n 1kV (capacitor via YPS), T1 750311591 (magnetic), U4 LTV-817S (optocoupler).

## Switches

- Q1 IRF520NPBF: gate /GATE, drain /SW, source /CSRAW. Gate series: R5 4.7R via RG, R6 22R via RG, R7 100R via RG. Gate pulldown: R8 10k.

## Rectifiers

- D3 SS510C: anode /SEC, cathode VOUT. Snubber: R12 (not fitted) + C17 (not fitted).
- D7 SS510C: anode /SEC, cathode VOUT. Snubber: R12 (not fitted) + C17 (not fitted).

## ICs and supplies

- U1 UC3845B: pin 7 (VCC) on VCC, 2 capacitor(s) directly to ground: C8 10u 25V to PGND, C9 100n to PGND; 0 through links: none.
- U2 L78L12ACUTR: pin 3 (IN) on VBUS, 4 capacitor(s) directly to ground: C4 100u 50V to PGND, C5 4.7u 50V to PGND, C6 4.7u 50V to PGND, C7 100n to PGND; 2 through links: C1 1u 50V to PGND via DM, C2 10n 1kV to SGND via DM, SGCH, YCAP.
- U3 TL431AIDBZR: no supply pin recognised.

## Connectors and what leaves the board

"Parts on the net" are the first parts met from the pin: inductors and ferrites of any pin count, links on the net, and other two-pin parts that are not capacitors and whose other end is not a ground. It does not mean they form a series path.

- J1.1 VIN+ 24V: net /VIN_P. Parts on the net: F1 2A/30V PTC (fuse). Capacitors to ground or chassis: none. Diodes to ground or chassis: none.
- J2.1 VIN- 0V: net /VIN_N, joined to a ground or chassis net through CM2. Parts on the net: CM2 CM bypass - (link), L1 2.2mH WE-CMB (inductor). Capacitors to ground or chassis: none. Diodes to ground or chassis: none.
- J3.1 VOUT +12V: net VOUT. Parts on the net: D3 SS510C (diode), D7 SS510C (diode), R14 4.7k (resistor), R15 39k (resistor), R17 1k (resistor). Capacitors to ground or chassis: C18 470u 25V to SGND, C19 470u 25V to SGND, C20 22u 25V to SGND, C21 22u 25V to SGND. Diodes to ground or chassis: none.
- J4.1 VOUT 0V: net SGND is a ground or chassis net. Capacitors to other ground or chassis nets: C3 10n 1kV to PGND via SGCH, YCAP, C23 1n 2kV to PGND via YPS, C24 10n 1kV to PGND via YPS.
- J5.1 CHASSIS: net CHASSIS is a ground or chassis net. Capacitors to other ground or chassis nets: C3 10n 1kV to PGND via YCAP, C23 1n 2kV to PGND via SGCH, YPS, C24 10n 1kV to PGND via SGCH, YPS.

## Could not place

- Parts with no role: none.
